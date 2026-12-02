"""Old billing module. Shares a function name with billing.py, which is alive."""


def normalize_amount(amount):
    """Twin of billing.normalize_amount. Nobody imports this module."""
    return int(amount * 100) / 100
