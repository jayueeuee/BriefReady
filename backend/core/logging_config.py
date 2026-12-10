"""Logging configuration with secret redaction."""

import logging
import re


class SecretRedactingFilter(logging.Filter):
    """Redact tokens, passwords, and authorization headers from log records."""

    _PATTERNS = [
        (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
        (re.compile(r"(hf_)[A-Za-z0-9]{8,}"), r"\1[REDACTED]"),
        (re.compile(r"(password[\"']?\s*[:=]\s*[\"']?)[^\"',\s}]+", re.IGNORECASE), r"\1[REDACTED]"),
        (re.compile(r"(token[\"']?\s*[:=]\s*[\"']?)[^\"',\s}]+", re.IGNORECASE), r"\1[REDACTED]"),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern, replacement in self._PATTERNS:
                msg = pattern.sub(replacement, msg)
            record.msg = msg
        return True


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging formatting and secret redaction."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    redactor = SecretRedactingFilter()
    root_logger = logging.getLogger()
    for handler in root_logger.handlers:
        handler.addFilter(redactor)
