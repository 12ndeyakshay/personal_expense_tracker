"""Checks that several models share."""
import datetime

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils import timezone

EARLIEST_DATE = datetime.date(2000, 1, 1)


def validate_transaction_date(value):
    """Reject future dates, and typing mistakes such as the year 0202."""
    if value > timezone.localdate():
        raise ValidationError("The date cannot be in the future.")
    if value < EARLIEST_DATE:
        raise ValidationError("The date cannot be before 1 January 2000.")


# Icons and colors end up inside HTML, so only accept harmless characters.
validate_icon = RegexValidator(
    r"^bi-[a-z0-9-]+\Z", "Enter a Bootstrap icon name, for example bi-basket."
)
validate_color = RegexValidator(
    r"^#[0-9a-fA-F]{6}\Z", "Enter a color such as #0f5c4d."
)
