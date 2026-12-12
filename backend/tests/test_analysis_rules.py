"""Unit tests for rule-based evidence validation, brief grounding, and all 3 core test cases."""

import pytest

from backend.core.config import Settings
from backend.schemas.analysis import (
    AIAnalysisPayload,
    ExtractedRequirementItem,
    RequirementCategory,
    RequirementStatus,
)
from backend.schemas.brief import ProjectBriefSchema
from backend.services.analysis_service import run_ai_pipeline
from backend.services.brief_service import generate_deliverables_checklist, generate_project_brief
from backend.services.hf_client import AIModelResponse, AIServiceError, extract_json_object
from backend.services.requirement_service import (
    EvidenceValidationError,
    classify_requirements,
    quote_exists_in_request,
)


def test_quote_exists_in_request_verification() -> None:
    req = "Build a three-page portfolio website with Home, About and Contact pages."
    assert quote_exists_in_request("three-page portfolio website", req) is True
    assert quote_exists_in_request('"Home, About and Contact pages"', req) is True
    assert quote_exists_in_request("  three-page   portfolio website  ", req) is True
    assert quote_exists_in_request("e-commerce checkout system", req) is False
    assert quote_exists_in_request(None, req) is False


def test_fabricated_evidence_quote_rejected_in_strict_mode_and_downgraded_in_fallback() -> None:
    original = "Build a modern website quickly."
    reqs = [
        ExtractedRequirementItem(
            requirement="Website requested",
            category=RequirementCategory.DELIVERABLE,
            status=RequirementStatus.CONFIRMED,
            evidence_quote="website",
            explanation="Client explicitly asks for a website.",
        ),
        ExtractedRequirementItem(
            requirement="5-page layout",
            category=RequirementCategory.PAGE_OR_SCREEN,
            status=RequirementStatus.CONFIRMED,
            evidence_quote="five pages required",  # Fabricated quote!
            explanation="Hallucinated requirement.",
        ),
        ExtractedRequirementItem(
            requirement="Exact budget",
            category=RequirementCategory.BUDGET,
            status=RequirementStatus.MISSING,
            evidence_quote="should not exist",  # Missing item must not have evidence quote!
            explanation="No budget mentioned.",
        ),
    ]

    with pytest.raises(EvidenceValidationError):
        classify_requirements(reqs, original, strict=True)

    sanitized, warnings = classify_requirements(reqs, original, strict=False)
    assert len(warnings) == 2
    assert sanitized[0].status == RequirementStatus.CONFIRMED
    assert sanitized[0].evidence_quote == "website"

    # Fabricated confirmed item downgraded to unclear with quote stripped
    assert sanitized[1].status == RequirementStatus.UNCLEAR
    assert sanitized[1].evidence_quote is None

    # Missing item had fabricated quote stripped
    assert sanitized[2].status == RequirementStatus.MISSING
    assert sanitized[2].evidence_quote is None


def test_brief_never_promotes_unconfirmed_timeline_or_missing_deliverables() -> None:
    reqs = [
        ExtractedRequirementItem(
            requirement="Website requested",
            category=RequirementCategory.DELIVERABLE,
            status=RequirementStatus.CONFIRMED,
            evidence_quote="website",
            explanation="Explicitly requested.",
        ),
        ExtractedRequirementItem(
            requirement="Modern design",
            category=RequirementCategory.OTHER,
            status=RequirementStatus.UNCLEAR,
            evidence_quote="modern",
            explanation="Subjective aesthetic term.",
            clarification_needed="Define visual references.",
        ),
        ExtractedRequirementItem(
            requirement="Exact deadline",
            category=RequirementCategory.DATE,
            status=RequirementStatus.MISSING,
            evidence_quote=None,
            explanation="Only 'quickly' was stated.",
        ),
    ]
    raw_brief = ProjectBriefSchema(
        overview="Client requested a website.",
        objectives="",
        target_users="",
        timeline="2 weeks",  # LLM tried to invent a timeline even though no confirmed date exists!
    )
    brief = generate_project_brief(raw_brief, reqs, [], [])
    assert brief.objectives == "To be confirmed"
    assert brief.target_users == "To be confirmed"
    assert brief.timeline == "To be confirmed"
    assert any("Clarification required: Modern design" in item for item in brief.to_be_confirmed)
    assert any("To be confirmed: Exact deadline" in item for item in brief.to_be_confirmed)

    # Checklist must exclude items sourced from non-confirmed requirements
    checklist = generate_deliverables_checklist(
        raw_checklist=[],
        requirements=reqs,
    )
    assert len(checklist) == 1
    assert checklist[0].title == "Website requested"


class _StubHFClient:
    """Deterministic stub simulating Hugging Face Inference Providers responses."""

    def __init__(self, responses: list[dict | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[str] = []

    def generate_structured_json(self, *, system_prompt, user_prompt, json_schema, model_name=None):
        self.calls.append(model_name or "")
        next_item = self._responses.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        return AIModelResponse(
            raw_text="{}",
            parsed_json=next_item,
            model_name=model_name or "deepseek-ai/DeepSeek-V4.1-Flash",
        )


def _settings_for_pipeline() -> Settings:
    return Settings(
        hf_api_token="hf_test_token",
        hf_primary_model="deepseek-ai/DeepSeek-V4.1-Flash",
        hf_fallback_model="Qwen/Qwen3.6-27B",
        hf_max_retries=1,
    )


def test_case_1_modern_website_quickly() -> None:
    original = "Build a modern website quickly."
    ai_json = {
        "project_title": "Modern Website",
        "original_request": "TAMPERED ECHO",
        "summary": "Client requested a website, but design style, timeline, scope, and content ownership are undefined.",
        "requirements": [
            {
                "requirement": "Website requested",
                "category": "deliverable",
                "status": "confirmed",
                "evidence_quote": "website",
                "explanation": "Client explicitly asks to build a website.",
            },
            {
                "requirement": "Modern visual style",
                "category": "other",
                "status": "unclear",
                "evidence_quote": "modern",
                "explanation": "'Modern' is subjective without design references.",
                "clarification_needed": "Share 2-3 reference websites and brand guidelines.",
            },
            {
                "requirement": "Fast delivery expectation ('quickly')",
                "category": "date",
                "status": "unclear",
                "evidence_quote": "quickly",
                "explanation": "'Quickly' does not specify a calendar deadline.",
                "clarification_needed": "Provide target launch date.",
            },
            {
                "requirement": "Page count",
                "category": "page_or_screen",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "Number of pages is not stated.",
            },
            {
                "requirement": "Required functionality",
                "category": "feature",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "No functional features are specified.",
            },
            {
                "requirement": "Content provider",
                "category": "content_asset",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "Not stated who supplies copy and images.",
            },
            {
                "requirement": "Exact deadline",
                "category": "date",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "No target date provided.",
            },
        ],
        "ambiguous_phrases": [
            {"phrase": "modern", "reason": "Subjective aesthetic", "clarification": "Provide examples"},
            {"phrase": "quickly", "reason": "No target date", "clarification": "Specify launch date"},
        ],
        "missing_decisions": [
            {"decision": "Page count and site structure", "importance": "high", "reason": "Required for scope"},
            {"decision": "Required functionality", "importance": "high", "reason": "Drives engineering effort"},
            {"decision": "Content provider", "importance": "medium", "reason": "Affects delivery schedule"},
            {"decision": "Exact deadline", "importance": "high", "reason": "Required to plan capacity"},
        ],
        "client_questions": [
            {
                "question": "How many pages and what features do you need on the website?",
                "priority": "high",
                "reason": "Defines core scope and estimate.",
                "related_requirement": "Page count",
            },
            {
                "question": "What exact launch date are you targeting?",
                "priority": "high",
                "reason": "Clarifies what 'quickly' means.",
                "related_requirement": "Exact deadline",
            },
        ],
        "deliverables_checklist": [
            {
                "title": "Website",
                "description": "Core website deliverable requested by client.",
                "source_requirement": "Website requested",
                "is_completed": False,
            }
        ],
        "project_brief": {
            "overview": "Client requested a website; scope, timeline, and design details require clarification.",
            "objectives": "To be confirmed",
            "target_users": "To be confirmed",
            "confirmed_scope": ["Website requested"],
            "functional_requirements": [],
            "technical_requirements": [],
            "deliverables": ["Website"],
            "responsibilities": [],
            "constraints": [],
            "timeline": "To be confirmed",
            "acceptance_criteria": [],
            "open_questions": [],
            "to_be_confirmed": [],
        },
    }

    payload, _, model_used = run_ai_pipeline(
        original_request=original,
        project_title=None,
        hf_client=_StubHFClient([ai_json]),
        settings=_settings_for_pipeline(),
    )
    assert model_used == "deepseek-ai/DeepSeek-V4.1-Flash"
    # Original request preserved verbatim despite tampered echo
    assert payload.original_request == original
    confirmed = [r for r in payload.requirements if r.status == RequirementStatus.CONFIRMED]
    unclear = [r for r in payload.requirements if r.status == RequirementStatus.UNCLEAR]
    missing = [r for r in payload.requirements if r.status == RequirementStatus.MISSING]
    assert len(confirmed) == 1
    assert len(unclear) == 2
    assert len(missing) == 4
    assert all(m.evidence_quote is None for m in missing)
    assert payload.project_brief.timeline == "To be confirmed"
    assert len(payload.client_questions) >= 2


def test_case_2_explicit_portfolio_website() -> None:
    original = (
        "Build a three-page portfolio website with Home, About and Contact pages. "
        "Use Python and MySQL. Deliver it by 20 January."
    )
    ai_json = {
        "project_title": "Portfolio Website",
        "original_request": original,
        "summary": "Three-page portfolio website (Home, About, Contact) using Python and MySQL due 20 January.",
        "requirements": [
            {
                "requirement": "Three-page portfolio website",
                "category": "deliverable",
                "status": "confirmed",
                "evidence_quote": "three-page portfolio website",
                "explanation": "Explicit page count and website type.",
            },
            {
                "requirement": "Home, About and Contact pages",
                "category": "page_or_screen",
                "status": "confirmed",
                "evidence_quote": "Home, About and Contact pages",
                "explanation": "Explicitly named pages.",
            },
            {
                "requirement": "Backend language: Python",
                "category": "technical_constraint",
                "status": "confirmed",
                "evidence_quote": "Python",
                "explanation": "Client specified Python.",
            },
            {
                "requirement": "Database: MySQL",
                "category": "technical_constraint",
                "status": "confirmed",
                "evidence_quote": "MySQL",
                "explanation": "Client specified MySQL.",
            },
            {
                "requirement": "Delivery deadline: 20 January",
                "category": "date",
                "status": "confirmed",
                "evidence_quote": "20 January",
                "explanation": "Explicit delivery date.",
            },
            {
                "requirement": "Design style",
                "category": "other",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "No visual style or branding provided.",
            },
            {
                "requirement": "Hosting responsibility",
                "category": "responsibility",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "Hosting provider not stated.",
            },
        ],
        "ambiguous_phrases": [],
        "missing_decisions": [
            {"decision": "Design style", "importance": "medium", "reason": "Needed for UI layout"},
            {"decision": "Hosting environment", "importance": "high", "reason": "Needed for deployment"},
        ],
        "client_questions": [
            {
                "question": "Where will the Python and MySQL application be hosted?",
                "priority": "high",
                "reason": "Determines deployment setup.",
                "related_requirement": "Hosting responsibility",
            }
        ],
        "deliverables_checklist": [
            {
                "title": "Home, About, and Contact pages",
                "description": "Three-page portfolio website built in Python and MySQL.",
                "source_requirement": "Three-page portfolio website",
                "is_completed": False,
            }
        ],
        "project_brief": {
            "overview": "Three-page portfolio website built with Python and MySQL.",
            "objectives": "To be confirmed",
            "target_users": "To be confirmed",
            "confirmed_scope": ["Three-page portfolio website", "Home, About and Contact pages"],
            "functional_requirements": [],
            "technical_requirements": ["Python", "MySQL"],
            "deliverables": ["Three-page portfolio website"],
            "responsibilities": [],
            "constraints": ["Python", "MySQL"],
            "timeline": "Deliver by 20 January",
            "acceptance_criteria": [],
            "open_questions": [],
            "to_be_confirmed": [],
        },
    }

    payload, _, _ = run_ai_pipeline(
        original_request=original,
        project_title=None,
        hf_client=_StubHFClient([ai_json]),
        settings=_settings_for_pipeline(),
    )
    confirmed = [r for r in payload.requirements if r.status == RequirementStatus.CONFIRMED]
    missing = [r for r in payload.requirements if r.status == RequirementStatus.MISSING]
    assert len(confirmed) == 5
    assert len(missing) == 2
    assert payload.project_brief.timeline == "Deliver by 20 January"
    assert len(payload.deliverables_checklist) == 1


def test_case_3_professional_attractive_dashboard_secure_login() -> None:
    original = "Create a professional and attractive dashboard with secure login."
    ai_json = {
        "project_title": "Dashboard with Secure Login",
        "original_request": original,
        "summary": "Dashboard with login requested; visual expectations and authentication specifications are unclear or missing.",
        "requirements": [
            {
                "requirement": "Dashboard requested",
                "category": "deliverable",
                "status": "confirmed",
                "evidence_quote": "dashboard",
                "explanation": "Explicitly requested deliverable.",
            },
            {
                "requirement": "Secure login requested",
                "category": "feature",
                "status": "unclear",
                "evidence_quote": "secure login",
                "explanation": "Login is confirmed as a stated need, but security requirements (MFA, password rules, OAuth) are undefined.",
                "clarification_needed": "Specify authentication methods and security controls.",
            },
            {
                "requirement": "Login methods",
                "category": "feature",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "Email/password vs SSO/OAuth not specified.",
            },
        ],
        "ambiguous_phrases": [
            {"phrase": "professional", "reason": "Subjective styling term", "clarification": "Provide style guide"},
            {"phrase": "attractive", "reason": "Subjective aesthetic term", "clarification": "Share UI examples"},
        ],
        "missing_decisions": [
            {"decision": "Login authentication methods", "importance": "high", "reason": "Defines auth architecture"}
        ],
        "client_questions": [
            {
                "question": "Which login methods should be supported (e.g., email/password, Google SSO, MFA)?",
                "priority": "high",
                "reason": "Required before implementing authentication.",
                "related_requirement": "Login methods",
            }
        ],
        "deliverables_checklist": [
            {
                "title": "Dashboard interface",
                "description": "Core dashboard deliverable.",
                "source_requirement": "Dashboard requested",
                "is_completed": False,
            }
        ],
        "project_brief": {
            "overview": "Dashboard application with authentication.",
            "objectives": "To be confirmed",
            "target_users": "To be confirmed",
            "confirmed_scope": ["Dashboard requested"],
            "functional_requirements": [],
            "technical_requirements": [],
            "deliverables": ["Dashboard"],
            "responsibilities": [],
            "constraints": [],
            "timeline": "To be confirmed",
            "acceptance_criteria": [],
            "open_questions": [],
            "to_be_confirmed": [],
        },
    }

    payload, _, _ = run_ai_pipeline(
        original_request=original,
        project_title=None,
        hf_client=_StubHFClient([ai_json]),
        settings=_settings_for_pipeline(),
    )
    phrases = {p.phrase.lower() for p in payload.ambiguous_phrases}
    assert {"professional", "attractive"}.issubset(phrases)
    assert any(r.status == RequirementStatus.MISSING and "login" in r.requirement.lower() for r in payload.requirements)


def test_model_timeout_falls_back_and_surfaces_error() -> None:
    stub = _StubHFClient(
        [
            AIServiceError("AI model timed out", status_code=504),
            AIServiceError("Fallback model also timed out", status_code=504),
        ]
    )
    with pytest.raises(AIServiceError) as exc_info:
        run_ai_pipeline(
            original_request="Build a web portal.",
            project_title=None,
            hf_client=stub,
            settings=_settings_for_pipeline(),
        )
    assert exc_info.value.status_code == 504
    assert stub.calls == ["deepseek-ai/DeepSeek-V4.1-Flash", "Qwen/Qwen3.6-27B"]


def test_extract_json_object_handles_fences_and_invalid_json() -> None:
    fenced = '```json\n{"summary": "ok"}\n```'
    assert extract_json_object(fenced) == {"summary": "ok"}

    with pytest.raises(ValueError):
        extract_json_object("Sorry, I cannot comply with that request.")


def test_billing_error_402_fails_fast_without_fallback_retry() -> None:
    stub = _StubHFClient(
        [
            AIServiceError(
                "Hugging Face Inference Providers credits required (HTTP 402): Purchase pre-paid credits.",
                status_code=402,
            )
        ]
    )
    with pytest.raises(AIServiceError) as exc_info:
        run_ai_pipeline(
            original_request="Create clinic appointment booking application",
            project_title="Create clinic appointment booking application",
            hf_client=stub,
            settings=_settings_for_pipeline(),
        )
    assert exc_info.value.status_code == 402
    assert "HTTP 402" in exc_info.value.message
    assert stub.calls == ["deepseek-ai/DeepSeek-V4.1-Flash"]


def test_hf_client_surfaces_402_error_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx
    from backend.services.hf_client import HuggingFaceClient

    class _MockResponse:
        status_code = 402

        @staticmethod
        def json():
            return {"error": "Purchase pre-paid credits to continue using Inference Providers."}

    class _MockClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return _MockResponse()

    monkeypatch.setattr(httpx, "Client", _MockClient)
    client = HuggingFaceClient(settings=_settings_for_pipeline())
    with pytest.raises(AIServiceError) as exc_info:
        client.generate_structured_json(
            system_prompt="sys",
            user_prompt="user",
            json_schema={"type": "object"},
        )
    assert exc_info.value.status_code == 402
    assert "Purchase pre-paid credits" in exc_info.value.message


def test_case_4_clinic_appointment_booking_example() -> None:
    original = (
        "Hi team, we need a modern and user-friendly Clinic Appointment Booking web application "
        "built using Python and MySQL by 15 January. Patients should be able to book doctor "
        "appointments online, view doctor availability, and receive email confirmations. We also "
        "need an admin dashboard to manage doctors and appointment slots. Let us know what else "
        "you need to get started."
    )
    ai_json = {
        "project_title": "Clinic Appointment Booking Application",
        "original_request": original,
        "summary": (
            "Client requested a Python and MySQL clinic appointment booking web app with patient "
            "booking, doctor availability, email confirmations, and an admin dashboard by 15 January; "
            "design style, budget, hosting, and authentication details remain undefined."
        ),
        "requirements": [
            {
                "requirement": "Clinic Appointment Booking web application",
                "category": "deliverable",
                "status": "confirmed",
                "evidence_quote": "Clinic Appointment Booking web application",
                "explanation": "Core deliverable explicitly stated by the client.",
            },
            {
                "requirement": "Built with Python and MySQL",
                "category": "technical_constraint",
                "status": "confirmed",
                "evidence_quote": "Python and MySQL",
                "explanation": "Required backend language and database explicitly named.",
            },
            {
                "requirement": "Target delivery date of 15 January",
                "category": "date",
                "status": "confirmed",
                "evidence_quote": "15 January",
                "explanation": "Explicit target deadline stated.",
            },
            {
                "requirement": "Online doctor appointment booking, availability view, and email confirmations",
                "category": "feature",
                "status": "confirmed",
                "evidence_quote": "book doctor appointments online, view doctor availability, and receive email confirmations",
                "explanation": "Explicit patient-facing features requested.",
            },
            {
                "requirement": "Admin dashboard to manage doctors and appointment slots",
                "category": "feature",
                "status": "confirmed",
                "evidence_quote": "admin dashboard to manage doctors and appointment slots",
                "explanation": "Explicit administrative workflow requested.",
            },
            {
                "requirement": "Modern and user-friendly design",
                "category": "other",
                "status": "unclear",
                "evidence_quote": "modern and user-friendly",
                "explanation": "Subjective design and usability expectations without concrete references.",
                "clarification_needed": "Share 2-3 reference sites, brand guidelines, or UI preferences.",
            },
            {
                "requirement": "Project budget and hosting environment",
                "category": "budget",
                "status": "missing",
                "evidence_quote": None,
                "explanation": "No budget range or hosting platform was provided.",
            },
        ],
        "ambiguous_phrases": [
            {
                "phrase": "modern",
                "reason": "Subjective visual style without design references.",
                "clarification": "Provide visual examples or brand guidelines.",
            },
            {
                "phrase": "user-friendly",
                "reason": "Subjective UX expectation without specific flow or accessibility targets.",
                "clarification": "Define key patient user flows, mobile responsiveness, and accessibility needs.",
            },
        ],
        "missing_decisions": [
            {
                "decision": "Project budget and hosting environment",
                "importance": "high",
                "reason": "Determines infrastructure setup and scope boundaries.",
            }
        ],
        "client_questions": [
            {
                "question": "What is the approved budget and where will the application be hosted?",
                "priority": "high",
                "reason": "Hosting and budget are missing from the request.",
                "related_requirement": "Project budget and hosting environment",
            },
            {
                "question": "Do patients need accounts/login, and which email provider (SMTP/API) should send confirmations?",
                "priority": "medium",
                "reason": "Clarifies authentication and email integration scope.",
                "related_requirement": "Online doctor appointment booking, availability view, and email confirmations",
            },
        ],
        "deliverables_checklist": [
            {
                "title": "Clinic Appointment Booking web application",
                "description": "Python and MySQL web application for patients and clinic admins.",
                "source_requirement": "Clinic Appointment Booking web application",
                "is_completed": False,
            },
            {
                "title": "Admin dashboard",
                "description": "Manage doctors and appointment slots.",
                "source_requirement": "Admin dashboard to manage doctors and appointment slots",
                "is_completed": False,
            },
        ],
        "project_brief": {
            "overview": "Python and MySQL clinic appointment booking web application.",
            "objectives": "Enable online patient booking and clinic slot management by 15 January.",
            "target_users": "Patients and clinic administrators",
            "confirmed_scope": [
                "Clinic Appointment Booking web application",
                "Patient online booking, doctor availability view, and email confirmations",
                "Admin dashboard to manage doctors and appointment slots",
            ],
            "functional_requirements": [
                "Book doctor appointments online",
                "View doctor availability",
                "Send email confirmations",
                "Manage doctors and appointment slots",
            ],
            "technical_requirements": ["Python", "MySQL"],
            "deliverables": [
                "Clinic Appointment Booking web application",
                "Admin dashboard",
            ],
            "responsibilities": [],
            "constraints": [],
            "timeline": "15 January",
            "acceptance_criteria": [],
            "open_questions": [],
            "to_be_confirmed": [],
        },
    }

    payload, _, _ = run_ai_pipeline(
        original_request=original,
        project_title="Clinic Appointment Booking Application",
        hf_client=_StubHFClient([ai_json]),
        settings=_settings_for_pipeline(),
    )
    confirmed = [r for r in payload.requirements if r.status == RequirementStatus.CONFIRMED]
    unclear = [r for r in payload.requirements if r.status == RequirementStatus.UNCLEAR]
    missing = [r for r in payload.requirements if r.status == RequirementStatus.MISSING]

    assert len(confirmed) == 5
    assert len(unclear) == 1
    assert len(missing) == 1
    assert payload.project_brief.timeline == "15 January"
    assert len(payload.deliverables_checklist) == 2
    assert {p.phrase.lower() for p in payload.ambiguous_phrases} >= {"modern", "user-friendly"}


def test_hf_client_surfaces_provider_specific_auth_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx
    from backend.services.hf_client import HuggingFaceClient

    class _MockResponse:
        status_code = 401

        @staticmethod
        def json():
            return {"error": {"message": "Invalid API Key"}}

    class _MockClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return _MockResponse()

    monkeypatch.setattr(httpx, "Client", _MockClient)
    groq_settings = Settings(
        _env_file=None,
        hf_api_base_url="https://api.groq.com/openai/v1",
        groq_api_key="gsk_bad_key",
    )
    client = HuggingFaceClient(settings=groq_settings)
    with pytest.raises(AIServiceError) as exc_info:
        client.generate_structured_json(
            system_prompt="sys",
            user_prompt="user",
            json_schema={"type": "object"},
        )
    assert exc_info.value.status_code == 502
    assert "Groq authentication failed" in exc_info.value.message
    assert "GROQ_API_KEY" in exc_info.value.message
    assert "Invalid API Key" in exc_info.value.message


def test_project_brief_schema_normalizes_string_and_dict_list_fields() -> None:
    from backend.schemas.brief import ProjectBriefSchema

    brief = ProjectBriefSchema.model_validate(
        {
            "overview": "Build a clinic portal.",
            "responsibilities": {"client": "Provide branding", "developer": "To be confirmed"},
            "acceptance_criteria": "To be confirmed",
            "constraints": "Must use MySQL",
        }
    )
    assert brief.responsibilities == ["client: Provide branding"]
    assert brief.acceptance_criteria == []
    assert brief.constraints == ["Must use MySQL"]
