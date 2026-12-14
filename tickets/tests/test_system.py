import json
import time

from django.contrib.auth import get_user_model
from django.test import TestCase

from tickets.models import Ticket


class EndToEndFlowTests(TestCase):
    """Prueba de sistema: recorrido completo del ciclo de vida de un ticket."""

    def setUp(self):
        staff = get_user_model().objects.create_user(
            username="staff-e2e", password="ClaveSegura#2026", is_staff=True
        )
        self.client.force_login(staff)

    def _post(self, payload):
        return self.client.post(
            "/api/tickets/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def _patch(self, ticket_id, payload):
        return self.client.patch(
            f"/api/tickets/{ticket_id}/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_full_ticket_lifecycle(self):
        created = self._post(
            {
                "title": "Error al generar reporte de ventas",
                "requester": "Matias Perez",
                "email": "matias.perez@empresa.cl",
                "team": "Aplicaciones",
                "priority": Ticket.Priority.URGENTE,
                "description": "El reporte de octubre queda vacío.",
            }
        )
        self.assertEqual(created.status_code, 201)
        ticket_id = created.json()["id"]

        listing = self.client.get("/api/tickets/", {"q": "reporte"})
        self.assertEqual(listing.json()["count"], 1)

        detail = self.client.get(f"/api/tickets/{ticket_id}/")
        self.assertEqual(detail.json()["status"], Ticket.Status.ABIERTO)

        for estado in (
            Ticket.Status.EN_PROGRESO,
            Ticket.Status.RESUELTO,
            Ticket.Status.CERRADO,
        ):
            response = self._patch(ticket_id, {"status": estado})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["status"], estado)

        stats = self.client.get("/api/tickets/stats/").json()
        self.assertEqual(stats["total"], 1)
        self.assertEqual(stats["by_status"][Ticket.Status.CERRADO], 1)

        invalid = self._patch(ticket_id, {"status": Ticket.Status.ABIERTO})
        self.assertEqual(invalid.status_code, 400)

        ticket = Ticket.objects.get(pk=ticket_id)
        self.assertEqual(ticket.status, Ticket.Status.CERRADO)

    def test_multiple_tickets_are_independent(self):
        ids = []
        for index in range(3):
            response = self._post(
                {
                    "title": f"Ticket {index}",
                    "requester": f"Usuario {index}",
                    "email": f"usuario{index}@empresa.cl",
                }
            )
            self.assertEqual(response.status_code, 201)
            ids.append(response.json()["id"])

        self._patch(ids[0], {"status": Ticket.Status.EN_PROGRESO})

        self.assertEqual(
            self.client.get(f"/api/tickets/{ids[0]}/").json()["status"],
            Ticket.Status.EN_PROGRESO,
        )
        self.assertEqual(
            self.client.get(f"/api/tickets/{ids[1]}/").json()["status"],
            Ticket.Status.ABIERTO,
        )


class PerformanceTests(TestCase):
    """Prueba de rendimiento sobre la API con SQLite."""

    @classmethod
    def setUpTestData(cls):
        tickets = [
            Ticket(
                title=f"Ticket de carga {index}",
                requester=f"Usuario {index}",
                email=f"usuario{index}@empresa.cl",
                team="Soporte",
                priority=Ticket.Priority.MEDIA,
                status=Ticket.Status.ABIERTO,
                description="Carga para pruebas de rendimiento.",
            )
            for index in range(300)
        ]
        Ticket.objects.bulk_create(tickets)

    def setUp(self):
        staff = get_user_model().objects.create_user(
            username="staff-perf", password="ClaveSegura#2026", is_staff=True
        )
        self.client.force_login(staff)

    def test_list_endpoint_is_fast_and_avoids_n_plus_one(self):
        start = time.perf_counter()
        with self.assertNumQueries(3):
            response = self.client.get("/api/tickets/")
        elapsed = time.perf_counter() - start

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 300)
        self.assertLess(elapsed, 1.0, f"Listado demasiado lento: {elapsed:.3f}s")

    def test_stats_endpoint_response_time(self):
        start = time.perf_counter()
        with self.assertNumQueries(5):
            response = self.client.get("/api/tickets/stats/")
        elapsed = time.perf_counter() - start

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 300)
        self.assertLess(elapsed, 1.0, f"Estadísticas demasiado lentas: {elapsed:.3f}s")

    def test_average_latency_under_threshold(self):
        samples = 30
        start = time.perf_counter()
        for _ in range(samples):
            response = self.client.get("/api/tickets/", {"status": Ticket.Status.ABIERTO})
            self.assertEqual(response.status_code, 200)
        average = (time.perf_counter() - start) / samples
        self.assertLess(average, 0.25, f"Latencia promedio alta: {average:.3f}s")
