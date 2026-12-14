import json

from django.contrib.auth import get_user_model
from django.test import TestCase

from tickets.models import Ticket


class TicketApiIntegrationTests(TestCase):
    url_list = "/api/tickets/"

    def setUp(self):
        staff = get_user_model().objects.create_user(
            username="staff", password="ClaveSegura#2026", is_staff=True
        )
        self.client.force_login(staff)

    def _post(self, payload, **kwargs):
        return self.client.post(
            self.url_list,
            data=json.dumps(payload),
            content_type="application/json",
            **kwargs,
        )

    def _patch(self, ticket_id, payload):
        return self.client.patch(
            f"/api/tickets/{ticket_id}/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_create_ticket_persists_in_database(self):
        response = self._post(
            {
                "title": "No puedo acceder a mi cuenta",
                "requester": "Camila Rojas",
                "email": "camila.rojas@empresa.cl",
                "team": "Acceso y cuentas",
                "priority": Ticket.Priority.ALTA,
                "description": "El sistema rechaza la contraseña.",
            }
        )
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["status"], Ticket.Status.ABIERTO)
        self.assertEqual(Ticket.objects.count(), 1)
        saved = Ticket.objects.get(pk=body["id"])
        self.assertEqual(saved.title, "No puedo acceder a mi cuenta")
        self.assertEqual(saved.priority, Ticket.Priority.ALTA)

    def test_create_ticket_rejects_invalid_payloads(self):
        invalid_email = self._post(
            {"title": "T", "requester": "R", "email": "no-es-correo"}
        )
        self.assertEqual(invalid_email.status_code, 400)
        self.assertIn("error", invalid_email.json())

        missing = self._post({"title": "Solo titulo"})
        self.assertEqual(missing.status_code, 400)

        malformed = self.client.post(
            self.url_list, data="{no-json", content_type="application/json"
        )
        self.assertEqual(malformed.status_code, 400)

        not_object = self.client.post(
            self.url_list,
            data=json.dumps(["lista"]),
            content_type="application/json",
        )
        self.assertEqual(not_object.status_code, 400)
        self.assertEqual(Ticket.objects.count(), 0)

    def test_list_tickets_reads_from_database_with_filters(self):
        Ticket.objects.create(
            title="Monitor parpadea", requester="Fernanda",
            email="fernanda@empresa.cl", team="Hardware",
            priority=Ticket.Priority.ALTA, status=Ticket.Status.EN_PROGRESO,
        )
        Ticket.objects.create(
            title="VPN inestable", requester="Javier",
            email="javier@empresa.cl", team="Redes",
            priority=Ticket.Priority.URGENTE, status=Ticket.Status.ABIERTO,
        )

        response = self.client.get(self.url_list)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 2)

        by_status = self.client.get(
            self.url_list, {"status": Ticket.Status.ABIERTO}
        )
        self.assertEqual(by_status.json()["count"], 1)
        self.assertEqual(by_status.json()["results"][0]["title"], "VPN inestable")

        by_team = self.client.get(self.url_list, {"team": "hardware"})
        self.assertEqual(by_team.json()["count"], 1)

        by_search = self.client.get(self.url_list, {"q": "parpadea"})
        self.assertEqual(by_search.json()["count"], 1)

        invalid = self.client.get(self.url_list, {"status": "Pendiente"})
        self.assertEqual(invalid.status_code, 400)

    def test_detail_endpoint_and_404(self):
        ticket = Ticket.objects.create(
            title="Configurar correo", requester="Valentina",
            email="valentina@empresa.cl",
        )
        found = self.client.get(f"/api/tickets/{ticket.pk}/")
        self.assertEqual(found.status_code, 200)
        self.assertEqual(found.json()["id"], ticket.pk)

        missing = self.client.get("/api/tickets/9999/")
        self.assertEqual(missing.status_code, 404)

    def test_patch_updates_status_and_priority_in_database(self):
        ticket = Ticket.objects.create(
            title="VPN inestable", requester="Javier",
            email="javier@empresa.cl",
        )
        response = self._patch(
            ticket.pk,
            {"status": Ticket.Status.EN_PROGRESO, "priority": Ticket.Priority.ALTA},
        )
        self.assertEqual(response.status_code, 200)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.EN_PROGRESO)
        self.assertEqual(ticket.priority, Ticket.Priority.ALTA)

    def test_patch_rejects_invalid_transition_and_keeps_state(self):
        ticket = Ticket.objects.create(
            title="VPN inestable", requester="Javier",
            email="javier@empresa.cl",
        )
        response = self._patch(ticket.pk, {"status": Ticket.Status.RESUELTO})
        self.assertEqual(response.status_code, 400)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, Ticket.Status.ABIERTO)

    def test_patch_missing_ticket_returns_404(self):
        response = self._patch(9999, {"status": Ticket.Status.EN_PROGRESO})
        self.assertEqual(response.status_code, 404)

    def test_stats_endpoint_aggregates_database_rows(self):
        Ticket.objects.create(
            title="A", requester="R1", email="r1@empresa.cl",
            status=Ticket.Status.ABIERTO, priority=Ticket.Priority.ALTA,
        )
        Ticket.objects.create(
            title="B", requester="R2", email="r2@empresa.cl",
            status=Ticket.Status.RESUELTO, priority=Ticket.Priority.BAJA,
        )
        response = self.client.get("/api/tickets/stats/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 2)
        self.assertEqual(response.json()["by_status"][Ticket.Status.ABIERTO], 1)

    def test_method_not_allowed(self):
        self.assertEqual(self.client.delete(self.url_list).status_code, 405)
        self.assertEqual(self.client.post("/api/tickets/stats/").status_code, 405)
        self.assertEqual(
            self.client.put("/api/tickets/stats/").status_code, 405
        )
