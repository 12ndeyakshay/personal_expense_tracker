import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse


class UserModelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="asha", email="asha@example.com", password="a-Test-pass-123"
        )

    def test_password_is_stored_hashed(self):
        self.assertNotEqual(self.user.password, "a-Test-pass-123")
        self.assertTrue(self.user.check_password("a-Test-pass-123"))

    def test_email_must_be_unique(self):
        with self.assertRaises(IntegrityError):
            get_user_model().objects.create_user(
                username="other", email="asha@example.com", password="a-Test-pass-123"
            )


class UserAdminTests(TestCase):
    def test_add_user_page_asks_for_email(self):
        admin_user = get_user_model().objects.create_superuser(
            username="boss", email="boss@example.com", password="a-Test-pass-123"
        )
        self.client.force_login(admin_user)
        response = self.client.get(reverse("admin:accounts_user_add"))
        self.assertContains(response, 'name="email"')


PASSWORD = "a-Test-pass-123"
NEW_PASSWORD = "another-Test-456"


class AccountTestCase(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "asha", "asha@example.com", PASSWORD
        )

    def assert_logged_in(self, expected=True):
        self.assertEqual("_auth_user_id" in self.client.session, expected)


class RegistrationTests(AccountTestCase):
    def register(self, **changes):
        data = {
            "username": "ravi",
            "email": "Ravi@Example.com",
            "password1": PASSWORD,
            "password2": PASSWORD,
        }
        return self.client.post(reverse("accounts:register"), data | changes)

    def test_registration_creates_user_and_logs_in(self):
        self.assertRedirects(self.register(), reverse("dashboard:home"))
        user = get_user_model().objects.get(username="ravi")
        self.assertEqual(user.email, "ravi@example.com")
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))

    def test_duplicates_are_rejected_in_any_letter_case(self):
        self.assertContains(
            self.register(email="ASHA@example.com"),
            "An account with this email already exists.",
        )
        self.assertContains(self.register(username="ASHA"), "already exists")
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_logged_in_users_skip_the_registration_page(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:register"))
        self.assertRedirects(response, reverse("dashboard:home"))

    def test_weak_and_mismatched_passwords_are_rejected(self):
        self.register(password1="12345678", password2="12345678")
        self.register(password2="different-Pass-9")
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_visitors_cannot_make_themselves_administrators(self):
        self.register(is_staff="on", is_superuser="on")
        user = get_user_model().objects.get(username="ravi")
        self.assertFalse(user.is_staff or user.is_superuser)


class LoginLogoutTests(AccountTestCase):
    def log_in(self, password=PASSWORD, **extra):
        return self.client.post(
            reverse("accounts:login"),
            {"username": "asha", "password": password, **extra},
        )

    def test_login_with_correct_password(self):
        self.assertRedirects(self.log_in(), reverse("dashboard:home"))

    def test_login_with_wrong_password(self):
        self.assertContains(self.log_in("wrong"), "Please enter a correct username")
        self.assert_logged_in(False)

    def test_login_never_redirects_to_another_website(self):
        response = self.log_in(next="https://evil.example.com/")
        self.assertRedirects(response, reverse("dashboard:home"))

    def test_logout_needs_a_post_request(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assert_logged_in()
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))
        self.assert_logged_in(False)

    def test_private_pages_send_visitors_to_login(self):
        for name in ["dashboard:home", "accounts:profile", "accounts:password_change"]:
            with self.subTest(page=name):
                url = reverse(name)
                self.assertRedirects(
                    self.client.get(url), f"{reverse('accounts:login')}?next={url}"
                )

    def test_public_pages_open_without_login(self):
        for name in ["login", "register", "password_reset", "password_reset_done",
                     "password_reset_complete"]:
            with self.subTest(page=name):
                response = self.client.get(reverse(f"accounts:{name}"))
                self.assertEqual(response.status_code, 200)


class ProfileTests(AccountTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_profile_changes_only_allowed_fields(self):
        response = self.client.post(
            reverse("accounts:profile"),
            {"first_name": "Asha", "email": "new@example.com", "is_staff": "on"},
        )
        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.email), ("Asha", "new@example.com"))
        self.assertFalse(self.user.is_staff)

    def test_another_users_email_is_rejected(self):
        get_user_model().objects.create_user("ravi", "ravi@example.com")
        response = self.client.post(
            reverse("accounts:profile"), {"email": "RAVI@example.com"}
        )
        self.assertContains(response, "An account with this email already exists.")


class PasswordTests(AccountTestCase):
    def test_password_change_keeps_the_user_logged_in(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": PASSWORD,
                "new_password1": NEW_PASSWORD,
                "new_password2": NEW_PASSWORD,
            },
        )
        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

    def test_password_change_needs_the_old_password(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": "wrong",
                "new_password1": NEW_PASSWORD,
                "new_password2": NEW_PASSWORD,
            },
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_password_reset_from_email_to_new_password(self):
        self.client.post(reverse("accounts:password_reset"), {"email": self.user.email})
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        link = re.search(r"http://testserver(\S+)", mail.outbox[0].body)[1]

        form_page = self.client.get(link, follow=True)
        response = self.client.post(
            form_page.redirect_chain[-1][0],
            {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        )
        self.assertRedirects(response, reverse("accounts:password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

        # The same link must not work twice.
        self.client.logout()
        self.assertContains(self.client.get(link), "already used")

    def test_unknown_email_gets_the_same_answer_but_no_mail(self):
        response = self.client.post(
            reverse("accounts:password_reset"), {"email": "nobody@example.com"}
        )
        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(mail.outbox, [])
