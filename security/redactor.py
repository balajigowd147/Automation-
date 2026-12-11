import re

# Regex patterns for sensitive data and PII
PATTERNS = [
    (
        re.compile(r"sk-[a-zA-Z0-9_\-]{20,}", re.IGNORECASE),
        "[REDACTED_API_KEY]",
    ),
    (
        re.compile(r"AIza[0-9A-Za-z-_]{35}", re.IGNORECASE),
        "[REDACTED_GOOGLE_API_KEY]",
    ),
    (
        re.compile(r"\b\d{8,10}:[a-zA-Z0-9_-]{35}\b"),
        "[REDACTED_TELEGRAM_TOKEN]",
    ),
    (
        re.compile(r"bearer\s+[a-zA-Z0-9_\-\.]{20,}", re.IGNORECASE),
        "bearer [REDACTED_BEARER_TOKEN]",
    ),
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        re.compile(
            r"(password|secret|api_key|token)\s*[:=]\s*['\"]?[a-zA-Z0-9_\-\.!@#$%^&*]{6,}['\"]?",
            re.IGNORECASE,
        ),
        r"\1=[REDACTED]",
    ),
]


def redact(text: str) -> str:
    """
    Scrub tokens, API keys, emails, and sensitive PII from logs and notifications.
    """
    if not isinstance(text, str):
        return str(text)

    redacted_text = text
    for pattern, replacement in PATTERNS:
        redacted_text = pattern.sub(replacement, redacted_text)

    return redacted_text
