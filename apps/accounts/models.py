from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Django's built-in user, with one change: every email must be unique.

    AbstractUser already provides username, password hashing, permissions and so
    on. Unique emails make sure a password reset reaches exactly one account.
    """

    email = models.EmailField("email address", unique=True)

    # Marks accounts made by `generate_fake_data`. Its --clear option deletes only
    # these, so a real person's account is safe whatever its username is.
    # editable=False keeps the field out of every form, including the admin.
    is_demo = models.BooleanField(default=False, editable=False)
