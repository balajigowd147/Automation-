import re

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(previous|all)\s+instructions", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a|an)\s+", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"jailbreak", re.IGNORECASE),
    re.compile(r"exfiltrate", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?instructions", re.IGNORECASE),
    re.compile(r"bypass\s+(security|guardrail|filter)", re.IGNORECASE),
]


class PromptInjectionError(ValueError):
    """Raised when prompt injection or malicious input is detected."""



def sanitize_and_check_input(text: str) -> tuple[bool, str]:
    """
    Sanitize and inspect untrusted Classroom assignment text or extracted document text
    for prompt injection before sending to any LLM.
    Returns (is_safe, cleaned_text). Raises PromptInjectionError if severe injection detected.
    """
    if not isinstance(text, str):
        return True, str(text)

    for pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            raise PromptInjectionError(
                f"Potential prompt injection detected matching pattern: {pattern.pattern}"
            )

    cleaned = text.replace("\x00", "")
    return True, cleaned
