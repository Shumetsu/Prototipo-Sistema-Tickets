import json

from django.test import TestCase


class EditFieldsFlowTests(TestCase):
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
