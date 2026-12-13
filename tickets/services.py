
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Count, Q

from .models import Ticket


ALLOWED_TRANSITIONS = {
    Ticket.Status.ABIERTO: {
        Ticket.Status.EN_PROGRESO,
        Ticket.Status.CERRADO,
    },
    Ticket.Status.EN_PROGRESO: {
        Ticket.Status.RESUELTO,
        Ticket.Status.ABIERTO,
    },
    Ticket.Status.RESUELTO: {
        Ticket.Status.CERRADO,
        Ticket.Status.EN_PROGRESO,
    },
    Ticket.Status.CERRADO: set(),
}


def _required_text(data, field):
    value = data.get(field)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"El campo '{field}' es obligatorio.")

    return value.strip()


def _validate_email(value):
    email = value.strip().lower()

    try:
        validate_email(email)
    except ValidationError:
        raise ValueError("El correo electrónico no es válido.")

    return email


def _validate_choice(value, choices, field):
    if value not in choices.values:
        valid = ", ".join(choices.values)
        raise ValueError(f"'{field}' inválido. Valores permitidos: {valid}.")

    return value


def create_ticket(data):
    """Crea un ticket validando los campos obligatorios y los catálogos."""

    title = _required_text(data, "title")

    max_length = Ticket._meta.get_field("title").max_length

    if len(title) > max_length:
        raise ValueError(
            f"El título no puede superar los {max_length} caracteres."
        )

    requester = _required_text(data, "requester")
    email = _validate_email(_required_text(data, "email"))

    priority = _validate_choice(
        data.get("priority") or Ticket.Priority.MEDIA,
        Ticket.Priority,
        "priority",
    )

    status = _validate_choice(
        data.get("status") or Ticket.Status.ABIERTO,
        Ticket.Status,
        "status",
    )

    duplicate = Ticket.objects.filter(
        title__iexact=title,
        requester__iexact=requester,
        email__iexact=email,
    ).exists()

    if duplicate:
        raise ValueError("Esta solicitud ya se encuentra registrada.")

    return Ticket.objects.create(
        title=title,
        requester=requester,
        email=email,
        team=(data.get("team") or "").strip(),
        priority=priority,
        status=status,
        description=(data.get("description") or "").strip(),
    )


def get_ticket(ticket_id):
    """Devuelve un ticket o lanza Ticket.DoesNotExist."""
    return Ticket.objects.get(pk=ticket_id)


def list_tickets(status=None, priority=None, team=None, q=None):
    """Lista tickets aplicando filtros opcionales."""

    queryset = Ticket.objects.all()

    if status:
        queryset = queryset.filter(status=status)

    if priority:
        queryset = queryset.filter(priority=priority)

    if team:
        queryset = queryset.filter(team__iexact=team)

    if q:
        queryset = queryset.filter(
            Q(title__icontains=q)
            | Q(requester__icontains=q)
            | Q(description__icontains=q)
        )

    return queryset


def change_status(ticket_id, new_status):
    """Aplica una transición de estado válida sobre el ticket."""

    _validate_choice(new_status, Ticket.Status, "status")
    ticket = get_ticket(ticket_id)

    if ticket.status == new_status:
        return ticket

    if new_status not in ALLOWED_TRANSITIONS[ticket.status]:
        raise ValueError(
            f"Transición no permitida: '{ticket.status}' -> '{new_status}'."
        )

    ticket.status = new_status
    ticket.save(update_fields=["status", "updated_at"])

    return ticket


def change_priority(ticket_id, new_priority):
    """Actualiza la prioridad del ticket."""

    _validate_choice(new_priority, Ticket.Priority, "priority")
    ticket = get_ticket(ticket_id)

    ticket.priority = new_priority
    ticket.save(update_fields=["priority", "updated_at"])

    return ticket


def ticket_stats():
    """Métricas agregadas por estado y prioridad."""

    by_status = {value: 0 for value in Ticket.Status.values}
    by_priority = {value: 0 for value in Ticket.Priority.values}

    for row in Ticket.objects.values("status").annotate(total=Count("id")):
        by_status[row["status"]] = row["total"]

    for row in Ticket.objects.values("priority").annotate(total=Count("id")):
        by_priority[row["priority"]] = row["total"]

    return {
        "total": Ticket.objects.count(),
        "by_status": by_status,
        "by_priority": by_priority,
    }


def ticket_to_dict(ticket):
    return {
        "id": ticket.id,
        "title": ticket.title,
        "requester": ticket.requester,
        "email": ticket.email,
        "team": ticket.team,
        "priority": ticket.priority,
        "status": ticket.status,
        "description": ticket.description,
        "created_at": ticket.created_at.isoformat(),
        "updated_at": ticket.updated_at.isoformat(),
    }
