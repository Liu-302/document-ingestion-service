"""PII (Personally Identifiable Information) redaction utilities."""
import re
from typing import Optional

# Common PII patterns
PII_PATTERNS = {
    # Social Security Number (SSN): XXX-XX-XXXX or XXXXXXXXX
    'ssn': re.compile(r'\b\d{3}-?\d{2}-?\d{4}\b'),
    
    # Credit Card: XXXX-XXXX-XXXX-XXXX or XXXXXXXXXXXXXXXX
    'credit_card': re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'),
    
    # Email address
    'email': re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
    
    # Phone number: (XXX) XXX-XXXX or XXX-XXX-XXXX or XXXXXXXXXX
    'phone': re.compile(r'\b(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}\b'),
    
    # US Passport: 9 digits
    'passport_us': re.compile(r'\b\d{9}\b'),
    
    # Bank Account (US): 9-17 digits (simplified pattern)
    'bank_account': re.compile(r'\b\d{9,17}\b'),
    
    # IP Address (IPv4)
    'ip_address': re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b'),
}


def redact_text(text: str, patterns: Optional[dict] = None, replacement: str = "[REDACTED]") -> tuple[str, dict]:
    """
    Redact PII from text using pattern matching.
    
    Args:
        text: Text to redact
        patterns: Dictionary of pattern names to regex patterns. If None, uses default PII_PATTERNS.
        replacement: String to replace matched PII with
        
    Returns:
        Tuple of (redacted_text, redaction_stats) where stats is a dict with:
        - total_redactions: Total number of redactions made
        - redactions_by_type: Dict mapping pattern name to count
    """
    if not text:
        return text, {"total_redactions": 0, "redactions_by_type": {}}
    
    patterns_to_use = patterns or PII_PATTERNS
    redacted_text = text
    redaction_stats = {
        "total_redactions": 0,
        "redactions_by_type": {}
    }
    
    for pattern_name, pattern in patterns_to_use.items():
        matches = list(pattern.finditer(redacted_text))
        if matches:
            count = len(matches)
            redaction_stats["redactions_by_type"][pattern_name] = count
            redaction_stats["total_redactions"] += count
            
            # Replace matches in reverse order to preserve positions
            for match in reversed(matches):
                redacted_text = (
                    redacted_text[:match.start()] +
                    replacement +
                    redacted_text[match.end():]
                )
    
    return redacted_text, redaction_stats


def redact_ssn(text: str, replacement: str = "[REDACTED_SSN]") -> str:
    """Redact SSN from text."""
    redacted, _ = redact_text(text, patterns={'ssn': PII_PATTERNS['ssn']}, replacement=replacement)
    return redacted


def redact_email(text: str, replacement: str = "[REDACTED_EMAIL]") -> str:
    """Redact email addresses from text."""
    redacted, _ = redact_text(text, patterns={'email': PII_PATTERNS['email']}, replacement=replacement)
    return redacted


def redact_phone(text: str, replacement: str = "[REDACTED_PHONE]") -> str:
    """Redact phone numbers from text."""
    redacted, _ = redact_text(text, patterns={'phone': PII_PATTERNS['phone']}, replacement=replacement)
    return redacted


def redact_credit_card(text: str, replacement: str = "[REDACTED_CC]") -> str:
    """Redact credit card numbers from text."""
    redacted, _ = redact_text(text, patterns={'credit_card': PII_PATTERNS['credit_card']}, replacement=replacement)
    return redacted
