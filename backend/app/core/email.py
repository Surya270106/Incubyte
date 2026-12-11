def normalize_email(email: str) -> str:
    """Trim surrounding whitespace and case-fold the entire address."""
    return email.strip().casefold()
