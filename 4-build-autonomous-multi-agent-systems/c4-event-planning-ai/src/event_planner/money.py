"""Money formatting for Indian rupees (INR), with Indian digit grouping (₹5,00,000)."""

from __future__ import annotations


def inr(amount: float) -> str:
    """Formats a rupee amount as ₹ with lakh/crore grouping and no decimals."""
    sign = "-" if amount < 0 else ""
    digits = str(int(round(abs(amount))))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups + [tail])
    return f"{sign}₹{digits}"
