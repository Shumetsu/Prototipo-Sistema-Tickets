from django.test import TestCase

from tickets import services
from tickets.models import Ticket


class TicketModelTests(TestCase):
    def test_defaults_and_str(self):
        ticket = Ticket.objects.create(
            title="No puedo acceder",
            requester="Camila Rojas",
            email="camila@empresa.cl",
        )
        self.assertEqual(ticket.status, Ticket.Status.ABIERTO)
        self.assertEqual(ticket.priority, Ticket.Priority.MEDIA)
        self.assertEqual(ticket.team, "")
        self.assertEqual(ticket.description, "")
        self.assertIn("No puedo acceder", str(ticket))
        self.assertIn(Ticket.Status.ABIERTO, str(ticket))

    def test_ordering_is_newest_first(self):
        primero = Ticket.objects.create(
            title="Primero", requester="Ana", email="ana@empresa.cl"
        )
        segundo = Ticket.objects.create(
            title="Segundo", requester="Luis", email="luis@empresa.cl"
        )
        self.assertEqual(list(Ticket.objects.all()), [segundo, primero])


class CreateTicketTests(TestCase):
    def test_create_trims_and_uses_defaults(self):
        ticket = services.create_ticket(
            {
                "title": "  Monitor parpadea  ",
                "requester": "  Fernanda Silva ",
                "email": " fernanda@empresa.cl ",
                "team": "  Hardware ",
                "description": "  Pantalla intermitente ",
            }
        )
        self.assertEqual(ticket.title, "Monitor parpadea")
        self.assertEqual(ticket.requester, "Fernanda Silva")
        self.assertEqual(ticket.email, "fernanda@empresa.cl")
        self.assertEqual(ticket.team, "Hardware")
        self.assertEqual(ticket.description, "Pantalla intermitente")
        self.assertEqual(ticket.status, Ticket.Status.ABIERTO)
        self.assertEqual(ticket.priority, Ticket.Priority.MEDIA)

    def test_create_accepts_explicit_catalogs(self):
        ticket = services.create_ticket(
            {
                "title": "VPN cae",
                "requester": "Javier",
                "email": "javier@empresa.cl",
                "priority": Ticket.Priority.URGENTE,
                "status": Ticket.Status.EN_PROGRESO,
            }
        )
        self.assertEqual(ticket.priority, Ticket.Priority.URGENTE)
        self.assertEqual(ticket.status, Ticket.Status.EN_PROGRESO)

    def test_required_fields_are_enforced(self):
        for field in ("title", "requester", "email"):
            data = {"title": "T", "requester": "R", "email": "a@b.cl"}
            data.pop(field)
            with self.assertRaises(ValueError):
                services.create_ticket(data)

    def test_blank_and_non_text_values_are_rejected(self):
        with self.assertRaises(ValueError):
            services.create_ticket(
                {"title": "   ", "requester": "R", "email": "a@b.cl"}
            )
        with self.assertRaises(ValueError):
            services.create_ticket(
                {"title": 123, "requester": "R", "email": "a@b.cl"}
            )

    def test_invalid_email_is_rejected(self):
        with self.assertRaises(ValueError):
            services.create_ticket(
                {"title": "T", "requester": "R", "email": "correo-invalido"}
            )

    def test_invalid_catalogs_are_rejected(self):
        with self.assertRaises(ValueError):
            services.create_ticket(
                {
                    "title": "T",
                    "requester": "R",
                    "email": "a@b.cl",
                    "priority": "Extrema",
                }
            )
        with self.assertRaises(ValueError):
            services.create_ticket(
                {
                    "title": "T",
                    "requester": "R",
                    "email": "a@b.cl",
                    "status": "Pendiente",
                }
            )


class LookupAndListTests(TestCase):
    def setUp(self):
        self.hardware = Ticket.objects.create(
            title="Monitor parpadea",
            requester="Fernanda",
            email="fernanda@empresa.cl",
            team="Hardware",
            priority=Ticket.Priority.ALTA,
            status=Ticket.Status.EN_PROGRESO,
            description="Pantalla intermitente",
        )
        self.redes = Ticket.objects.create(
            title="VPN inestable",
            requester="Javier",
            email="javier@empresa.cl",
            team="Redes",
            priority=Ticket.Priority.URGENTE,
            status=Ticket.Status.ABIERTO,
            description="Se corta cada 10 minutos",
        )

    def test_get_ticket(self):
        self.assertEqual(services.get_ticket(self.hardware.pk), self.hardware)
        with self.assertRaises(Ticket.DoesNotExist):
            services.get_ticket(99999)

    def test_list_without_filters_returns_all(self):
        self.assertEqual(services.list_tickets().count(), 2)

    def test_list_filters(self):
        self.assertEqual(
            list(services.list_tickets(status=Ticket.Status.ABIERTO)),
            [self.redes],
        )
        self.assertEqual(
            list(services.list_tickets(priority=Ticket.Priority.ALTA)),
            [self.hardware],
        )
        self.assertEqual(
            list(services.list_tickets(team="hardware")), [self.hardware]
        )

    def test_list_search_matches_title_requester_and_description(self):
        self.assertEqual(list(services.list_tickets(q="VPN")), [self.redes])
        self.assertEqual(list(services.list_tickets(q="Fernanda")), [self.hardware])
        self.assertEqual(
            list(services.list_tickets(q="intermitente")), [self.hardware]
        )
        self.assertEqual(services.list_tickets(q="inexistente").count(), 0)


class StatusAndPriorityTests(TestCase):
    def setUp(self):
        self.ticket = Ticket.objects.create(
            title="Error reporte",
            requester="Matias",
            email="matias@empresa.cl",
        )

    def test_valid_transitions(self):
        self.ticket = services.change_status(
            self.ticket.pk, Ticket.Status.EN_PROGRESO
        )
        self.assertEqual(self.ticket.status, Ticket.Status.EN_PROGRESO)
        self.ticket = services.change_status(self.ticket.pk, Ticket.Status.RESUELTO)
        self.assertEqual(self.ticket.status, Ticket.Status.RESUELTO)
        self.ticket = services.change_status(self.ticket.pk, Ticket.Status.CERRADO)
        self.assertEqual(self.ticket.status, Ticket.Status.CERRADO)

    def test_same_status_is_idempotent(self):
        result = services.change_status(self.ticket.pk, Ticket.Status.ABIERTO)
        self.assertEqual(result.status, Ticket.Status.ABIERTO)

    def test_invalid_transition_is_rejected(self):
        with self.assertRaises(ValueError):
            services.change_status(self.ticket.pk, Ticket.Status.RESUELTO)

    def test_invalid_status_value_is_rejected(self):
        with self.assertRaises(ValueError):
            services.change_status(self.ticket.pk, "Pendiente")

    def test_change_priority(self):
        result = services.change_priority(
            self.ticket.pk, Ticket.Priority.URGENTE
        )
        self.assertEqual(result.priority, Ticket.Priority.URGENTE)
        with self.assertRaises(ValueError):
            services.change_priority(self.ticket.pk, "Extrema")


class StatsAndSerializationTests(TestCase):
    def test_stats_empty(self):
        stats = services.ticket_stats()
        self.assertEqual(stats["total"], 0)
        self.assertEqual(set(stats["by_status"]), set(Ticket.Status.values))
        self.assertEqual(set(stats["by_priority"]), set(Ticket.Priority.values))
        self.assertTrue(all(value == 0 for value in stats["by_status"].values()))

    def test_stats_with_data(self):
        Ticket.objects.create(
            title="A", requester="R1", email="r1@empresa.cl",
            status=Ticket.Status.ABIERTO, priority=Ticket.Priority.ALTA,
        )
        Ticket.objects.create(
            title="B", requester="R2", email="r2@empresa.cl",
            status=Ticket.Status.RESUELTO, priority=Ticket.Priority.BAJA,
        )
        Ticket.objects.create(
            title="C", requester="R3", email="r3@empresa.cl",
            status=Ticket.Status.ABIERTO, priority=Ticket.Priority.ALTA,
        )
        stats = services.ticket_stats()
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["by_status"][Ticket.Status.ABIERTO], 2)
        self.assertEqual(stats["by_status"][Ticket.Status.RESUELTO], 1)
        self.assertEqual(stats["by_priority"][Ticket.Priority.ALTA], 2)
        self.assertEqual(stats["by_priority"][Ticket.Priority.BAJA], 1)

    def test_ticket_to_dict(self):
        ticket = Ticket.objects.create(
            title="Configurar correo",
            requester="Valentina",
            email="valentina@empresa.cl",
        )
        data = services.ticket_to_dict(ticket)
        self.assertEqual(data["id"], ticket.pk)
        self.assertEqual(data["title"], "Configurar correo")
        self.assertEqual(data["status"], Ticket.Status.ABIERTO)
        self.assertIn("T", data["created_at"])
        self.assertIn("T", data["updated_at"])
