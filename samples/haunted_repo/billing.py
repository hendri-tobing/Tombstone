"""Live billing helpers."""


def normalize_amount(amount: float) -> float:
    """Round to cents. Used by haunted_app."""
    return round(amount, 2)
