import json

from django.contrib.auth import get_user_model
from django.test import TestCase


class EditFieldsFlowTests(TestCase):
    def setUp(self):
        staff = get_user_model().objects.create_user(
            username="staff-edit", password="ClaveSegura#2026", is_staff=True
        )
        self.client.force_login(staff)

    def test_patch_updates_team_and_description(self):
        created = self.client.post(
            "/api/tickets/",
            data=json.dumps(
                {
                    "title": "Asignar equipo",
                    "requester": "Ana",
                    "email": "ana@empresa.cl",
                }
            ),
            content_type="application/json",
        )
        ticket_id = created.json()["id"]

        response = self.client.patch(
            f"/api/tickets/{ticket_id}/",
            data=json.dumps(
                {"team": "Redes", "description": "Se revisa el switch."}
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["team"], "Redes")
        self.assertEqual(response.json()["description"], "Se revisa el switch.")


class LengthValidationFlowTests(TestCase):
    def setUp(self):
        staff = get_user_model().objects.create_user(
            username="staff-length", password="ClaveSegura#2026", is_staff=True
        )
        self.client.force_login(staff)

    def test_create_rejects_overlong_title(self):
        response = self.client.post(
            "/api/tickets/",
            data=json.dumps(
                {
                    "title": "x" * 250,
                    "requester": "Ana",
                    "email": "ana@empresa.cl",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
