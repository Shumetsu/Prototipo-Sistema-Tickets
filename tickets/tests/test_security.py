import json

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    NumericPasswordValidator,
    validate_password,
)
from django.core.exceptions import ValidationError
from django.test import Client, TestCase

from tickets.models import Ticket

User = get_user_model()
PASSWORD = "ClaveSegura#2026"


def create_staff(username="staff"):
    return User.objects.create_user(
        username=username, password=PASSWORD, is_staff=True
    )


class AuthenticationControlsTests(TestCase):
    """Controles de autenticacion: login, sesiones y contrasenas."""

    def test_admin_area_requires_authentication(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_admin_login_page_is_available(self):
        response = self.client.get("/admin/login/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_password_is_stored_hashed(self):
        user = User.objects.create_user(username="ana", password=PASSWORD)
        self.assertNotEqual(user.password, PASSWORD)
        self.assertIn("$", user.password)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.check_password("otra-clave"))

    def test_common_and_numeric_passwords_are_rejected(self):
        with self.assertRaises(ValidationError):
            CommonPasswordValidator().validate("password")
        with self.assertRaises(ValidationError):
            NumericPasswordValidator().validate("12345678")

    def test_short_password_is_rejected(self):
        with self.assertRaises(ValidationError):
            MinimumLengthValidator(min_length=8).validate("Ab1!")

    def test_strong_password_is_accepted(self):
        validate_password("Vh7xkLm2Qp9z")

    def test_authenticate_rejects_invalid_credentials(self):
        User.objects.create_user(username="luis", password=PASSWORD)
        self.assertIsNone(authenticate(username="luis", password="incorrecta"))
        self.assertIsNone(authenticate(username="no-existe", password="incorrecta"))

    def test_login_sets_session_cookie_with_hardening_flags(self):
        create_staff(username="staff-login")
        response = self.client.post(
            "/admin/login/",
            {"username": "staff-login", "password": PASSWORD, "next": "/admin/"},
        )
        self.assertEqual(response.status_code, 302)
        session_cookie = response.cookies.get("sessionid")
        self.assertIsNotNone(session_cookie)
        self.assertTrue(session_cookie["httponly"])
        self.assertEqual(session_cookie["samesite"], "Lax")

    def test_logout_ends_the_session(self):
        create_staff(username="staff-logout")
        self.assertTrue(
            self.client.login(username="staff-logout", password=PASSWORD)
        )
        self.assertEqual(self.client.get("/admin/").status_code, 200)

        response = self.client.post("/admin/logout/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get("/admin/").status_code, 302)


class ApiAuthenticationTests(TestCase):
    """Controles de autenticacion de la API de tickets."""

    def _payload(self):
        return {"title": "T", "requester": "R", "email": "r@empresa.cl"}

    def test_api_list_requires_authentication(self):
        Ticket.objects.create(title="T", requester="R", email="r@empresa.cl")
        self.assertEqual(self.client.get("/api/tickets/").status_code, 401)

    def test_api_stats_requires_authentication(self):
        self.assertEqual(self.client.get("/api/tickets/stats/").status_code, 401)

    def test_api_create_requires_authentication(self):
        response = self.client.post(
            "/api/tickets/",
            data=json.dumps(self._payload()),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(Ticket.objects.count(), 0)

    def test_api_update_requires_authentication(self):
        ticket = Ticket.objects.create(
            title="T", requester="R", email="r@empresa.cl"
        )
        response = self.client.patch(
            f"/api/tickets/{ticket.pk}/",
            data=json.dumps({"status": Ticket.Status.EN_PROGRESO}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.ABIERTO)

    def test_api_delete_requires_authentication(self):
        ticket = Ticket.objects.create(
            title="T", requester="R", email="r@empresa.cl"
        )
        response = self.client.delete(f"/api/tickets/{ticket.pk}/")
        self.assertEqual(response.status_code, 401)
        self.assertTrue(Ticket.objects.filter(pk=ticket.pk).exists())

    def test_create_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            "/api/tickets/",
            data=json.dumps(self._payload()),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_update_requires_csrf_token(self):
        ticket = Ticket.objects.create(
            title="T", requester="R", email="r@empresa.cl"
        )
        client = Client(enforce_csrf_checks=True)
        response = client.patch(
            f"/api/tickets/{ticket.pk}/",
            data=json.dumps({"status": Ticket.Status.EN_PROGRESO}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_delete_requires_csrf_token(self):
        ticket = Ticket.objects.create(
            title="T", requester="R", email="r@empresa.cl"
        )
        client = Client(enforce_csrf_checks=True)
        response = client.delete(f"/api/tickets/{ticket.pk}/")
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Ticket.objects.filter(pk=ticket.pk).exists())


class AuthorizationControlsTests(TestCase):
    """Controles de autorizacion: acceso admin, roles y escalacion."""

    def test_non_staff_user_cannot_access_admin(self):
        User.objects.create_user(
            username="regular", password=PASSWORD, is_staff=False
        )
        self.assertTrue(self.client.login(username="regular", password=PASSWORD))
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_staff_user_can_access_admin(self):
        create_staff(username="staff-admin")
        self.assertTrue(
            self.client.login(username="staff-admin", password=PASSWORD)
        )
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_anonymous_cannot_open_ticket_admin(self):
        response = self.client.get("/admin/tickets/ticket/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_api_cannot_create_privileged_users_via_mass_assignment(self):
        self.client.force_login(create_staff())
        users_before = User.objects.count()

        payload = {
            "title": "Intento de escalacion",
            "requester": "Anonimo",
            "email": "anonimo@empresa.cl",
            "is_staff": True,
            "is_superuser": True,
            "password": PASSWORD,
            "user": "root",
        }
        response = self.client.post(
            "/api/tickets/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.count(), users_before)
        self.assertFalse(User.objects.filter(username="root").exists())
        self.assertEqual(Ticket.objects.count(), 1)

        body = response.json()
        for field in ("password", "is_staff", "is_superuser"):
            self.assertNotIn(field, body)

    def test_api_responses_do_not_leak_credentials(self):
        self.client.force_login(create_staff())
        Ticket.objects.create(title="Ticket", requester="R", email="r@empresa.cl")
        for url in ("/api/tickets/", "/api/tickets/stats/"):
            body = self.client.get(url).content.decode().lower()
            for secret in ("password", "secret", "token", "sessionid"):
                self.assertNotIn(secret, body)

    def test_regular_user_cannot_create_ticket(self):
        User.objects.create_user(
            username="regular-writer", password=PASSWORD, is_staff=False
        )
        self.assertTrue(
            self.client.login(username="regular-writer", password=PASSWORD)
        )
        response = self.client.post(
            "/api/tickets/",
            data=json.dumps(
                {"title": "T", "requester": "R", "email": "r@empresa.cl"}
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Ticket.objects.count(), 0)

    def test_regular_user_cannot_change_status(self):
        User.objects.create_user(
            username="regular-reader", password=PASSWORD, is_staff=False
        )
        self.assertTrue(
            self.client.login(username="regular-reader", password=PASSWORD)
        )
        ticket = Ticket.objects.create(
            title="T", requester="R", email="r@empresa.cl"
        )
        response = self.client.patch(
            f"/api/tickets/{ticket.pk}/",
            data=json.dumps({"status": Ticket.Status.EN_PROGRESO}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.ABIERTO)

    def test_regular_user_cannot_delete_ticket(self):
        User.objects.create_user(
            username="regular-deleter", password=PASSWORD, is_staff=False
        )
        self.assertTrue(
            self.client.login(username="regular-deleter", password=PASSWORD)
        )
        ticket = Ticket.objects.create(
            title="T", requester="R", email="r@empresa.cl"
        )
        response = self.client.delete(f"/api/tickets/{ticket.pk}/")
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Ticket.objects.filter(pk=ticket.pk).exists())


class SessionHardeningTests(TestCase):
    """Endurecimiento de cookies de sesion y CSRF."""

    def test_session_cookie_is_secure(self):
        self.assertTrue(settings.SESSION_COOKIE_SECURE)

    def test_csrf_cookie_is_secure(self):
        self.assertTrue(settings.CSRF_COOKIE_SECURE)
