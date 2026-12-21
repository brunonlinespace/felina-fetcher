"""Stable page identities and legacy Sbooqy review preferences (no Qt imports)."""

REVIEW_KEYS = ("results", "errors", "activity")


def review_order(value):
    keys = [part.strip().lower() for part in str(value or "").split(",") if part.strip()]
    return keys if len(keys) == len(REVIEW_KEYS) and set(keys) == set(REVIEW_KEYS) else list(REVIEW_KEYS)


def review_key(value):
    key = str(value or "").strip().lower()
    if key in REVIEW_KEYS:
        return key
    try:
        return REVIEW_KEYS[max(0, min(int(value), len(REVIEW_KEYS) - 1))]
    except (TypeError, ValueError):
        return REVIEW_KEYS[0]
