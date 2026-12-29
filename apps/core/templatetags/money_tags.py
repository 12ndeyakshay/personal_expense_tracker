"""Shows amounts the Indian way: 125000 becomes ₹1,25,000.00."""
from decimal import Decimal

from django import template

register = template.Library()


@register.filter
def money(value):
    """Usage: {% load money_tags %} {{ expense.amount|money }}"""
    # A sum over no records is None, which should read as zero.
    amount = Decimal(value or 0).quantize(Decimal("0.01"))
    rupees, paise = f"{abs(amount)}".split(".")

    # The last three digits form one group, and the rest are grouped in twos.
    groups = [rupees[-3:]]
    rest = rupees[:-3]
    while rest:
        groups.insert(0, rest[-2:])
        rest = rest[:-2]

    sign = "-" if amount < 0 else ""
    return f"{sign}₹{','.join(groups)}.{paise}"
