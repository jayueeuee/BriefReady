-- ==============================================================================
-- BriefReady MySQL 8.0 Schema
-- Matches SQLAlchemy ORM models & Alembic migration 0001_initial
-- ==============================================================================

CREATE TABLE IF NOT EXISTS users (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NULL,
    google_id VARCHAR(255) NULL,
    auth_provider VARCHAR(32) NOT NULL DEFAULT 'local',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY ix_users_email (email),
    UNIQUE KEY ix_users_google_id (google_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS analyses (
    id INT NOT NULL AUTO_INCREMENT,
    user_id INT NOT NULL,
    project_title VARCHAR(255) NULL,
    original_request LONGTEXT NOT NULL,
    summary TEXT NOT NULL,
    raw_ai_response LONGTEXT NULL,
    ambiguous_phrases_json JSON NULL,
    missing_decisions_json JSON NULL,
    model_name VARCHAR(255) NOT NULL,
    analysis_status VARCHAR(32) NOT NULL DEFAULT 'completed',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY ix_analyses_user_id (user_id),
    KEY ix_analyses_analysis_status (analysis_status),
    KEY ix_analyses_created_at (created_at),
    CONSTRAINT fk_analyses_user_id_users
        FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS requirements (
    id INT NOT NULL AUTO_INCREMENT,
    analysis_id INT NOT NULL,
    requirement_text TEXT NOT NULL,
    category VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    evidence_quote TEXT NULL,
    explanation TEXT NOT NULL,
    clarification_needed TEXT NULL,
    sort_order INT NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    KEY ix_requirements_analysis_id (analysis_id),
    KEY ix_requirements_status (status),
    CONSTRAINT fk_requirements_analysis_id_analyses
        FOREIGN KEY (analysis_id) REFERENCES analyses (id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS client_questions (
    id INT NOT NULL AUTO_INCREMENT,
    analysis_id INT NOT NULL,
    question TEXT NOT NULL,
    priority VARCHAR(16) NOT NULL,
    reason TEXT NOT NULL,
    related_requirement TEXT NULL,
    sort_order INT NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    KEY ix_client_questions_analysis_id (analysis_id),
    KEY ix_client_questions_priority (priority),
    CONSTRAINT fk_client_questions_analysis_id_analyses
        FOREIGN KEY (analysis_id) REFERENCES analyses (id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS deliverables (
    id INT NOT NULL AUTO_INCREMENT,
    analysis_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    source_requirement TEXT NOT NULL,
    is_completed TINYINT(1) NOT NULL DEFAULT 0,
    sort_order INT NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    KEY ix_deliverables_analysis_id (analysis_id),
    CONSTRAINT fk_deliverables_analysis_id_analyses
        FOREIGN KEY (analysis_id) REFERENCES analyses (id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS project_briefs (
    id INT NOT NULL AUTO_INCREMENT,
    analysis_id INT NOT NULL,
    brief_json JSON NOT NULL,
    edited_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_project_briefs_analysis_id (analysis_id),
    KEY ix_project_briefs_analysis_id (analysis_id),
    CONSTRAINT fk_project_briefs_analysis_id_analyses
        FOREIGN KEY (analysis_id) REFERENCES analyses (id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
