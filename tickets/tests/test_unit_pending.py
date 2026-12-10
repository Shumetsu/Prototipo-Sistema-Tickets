from django.test import TestCase

from tickets import services


class EmailNormalizationTests(TestCase):
    def test_email_is_stored_lowercase(self):
        ticket = services.create_ticket(
            {
                "title": "Acceso",
                "requester": "Camila",
                "email": "Camila.Rojas@Empresa.CL",
            }
        )
        self.assertEqual(ticket.email, "camila.rojas@empresa.cl")


class DuplicateTicketTests(TestCase):
    def test_duplicate_request_is_rejected(self):
        data = {
            "title": "VPN cae",
            "requester": "Javier",
            "email": "javier@empresa.cl",
        }
        services.create_ticket(dict(data))
        with self.assertRaises(ValueError):
            services.create_ticket(dict(data))
