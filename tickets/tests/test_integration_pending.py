from django.contrib.auth import get_user_model
from django.test import TestCase

from tickets.models import Ticket


class PaginationTests(TestCase):
    def setUp(self):
        staff = get_user_model().objects.create_user(
            username="staff-page", password="ClaveSegura#2026", is_staff=True
        )
        self.client.force_login(staff)

    def _create_three(self):
        for index in range(3):
            Ticket.objects.create(
                title=f"Ticket {index}",
                requester=f"Usuario {index}",
                email=f"usuario{index}@empresa.cl",
            )

    def test_list_supports_limit(self):
        self._create_three()
        response = self.client.get("/api/tickets/", {"limit": 2})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["results"]), 2)
        self.assertEqual(body["count"], 3)

    def test_offset_returns_remaining_rows(self):
        self._create_three()
        response = self.client.get("/api/tickets/", {"limit": 2, "offset": 2})
        self.assertEqual(len(response.json()["results"]), 1)


class DeleteTicketTests(TestCase):
    def setUp(self):
        staff = get_user_model().objects.create_user(
            username="staff-delete", password="ClaveSegura#2026", is_staff=True
        )
        self.client.force_login(staff)

    def test_delete_removes_ticket(self):
        ticket = Ticket.objects.create(
            title="Borrar", requester="R", email="r@empresa.cl"
        )
        response = self.client.delete(f"/api/tickets/{ticket.pk}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Ticket.objects.filter(pk=ticket.pk).exists())

    def test_delete_missing_ticket_returns_404(self):
        response = self.client.delete("/api/tickets/9999/")
        self.assertEqual(response.status_code, 404)
