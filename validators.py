"""
validators.py — shared server-side input validation.

Every route that accepts input calls these instead of trusting the client.
Client-side JS validation (in the .js files) is only for instant UX
feedback — it can be bypassed by anyone opening dev tools, so nothing here
can rely on it having run.
"""
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")


def is_nonempty(value):
    return value is not None and str(value).strip() != ""


def is_valid_email(value):
    return is_nonempty(value) and bool(EMAIL_RE.match(value.strip()))


def is_valid_phone(value):
    return is_nonempty(value) and bool(PHONE_RE.match(value.strip()))


def as_positive_int(value):
    """Returns int(value) if it's a valid non-negative integer, else None."""
    try:
        n = int(value)
        return n if n >= 0 else None
    except (TypeError, ValueError):
        return None


def as_date(value):
    """Parses an ISO date string (YYYY-MM-DD) to a date object, or None."""
    from datetime import datetime
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None