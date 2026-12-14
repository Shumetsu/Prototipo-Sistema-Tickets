
import json
from json import JSONDecodeError

from django.db.models import Count, Window
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods

from . import services
from .models import Ticket


def _error(message, status):
    return JsonResponse({"error": message}, status=status)


def _authentication_required(request):
    if not request.user.is_authenticated:
        return _error("Autenticación requerida.", 401)
    return None


def _staff_required(request):
    denied = _authentication_required(request)
    if denied:
        return denied
    if not request.user.is_staff:
        return _error("No tiene permisos para esta operación.", 403)
    return None


def _parse_json(request):
    try:
        payload = json.loads(request.body or b"{}")
    except (JSONDecodeError, UnicodeDecodeError):
        raise ValueError("Cuerpo JSON inválido.")

    if not isinstance(payload, dict):
        raise ValueError("El cuerpo JSON debe ser un objeto.")

    return payload


def _validate_filter(value, choices, field):
    if value and value not in choices.values:
        valid = ", ".join(choices.values)
        raise ValueError(f"'{field}' inválido. Valores permitidos: {valid}.")

    return value


def _parse_pagination(request):
    raw_limit = request.GET.get("limit")
    raw_offset = request.GET.get("offset", "0")

    try:
        limit = int(raw_limit) if raw_limit is not None else None
        offset = int(raw_offset)
    except (TypeError, ValueError):
        raise ValueError(
            "Los parámetros limit y offset deben ser números enteros."
        )

    if limit is not None and limit < 1:
        raise ValueError("El parámetro limit debe ser mayor que cero.")

    if offset < 0:
        raise ValueError("El parámetro offset no puede ser negativo.")

    return limit, offset


@require_http_methods(["GET", "POST"])
def api_tickets(request):
    denied = _authentication_required(request)
    if denied:
        return denied

    if request.method == "GET":
        try:
            status = _validate_filter(
                request.GET.get("status"), Ticket.Status, "status"
            )
            priority = _validate_filter(
                request.GET.get("priority"), Ticket.Priority, "priority"
            )

            limit, offset = _parse_pagination(request)

        except ValueError as exc:
            return _error(str(exc), 400)

        tickets = services.list_tickets(
            status=status,
            priority=priority,
            team=request.GET.get("team"),
            q=request.GET.get("q"),
        )

        # Obtener el total de registros en la misma consulta.
        tickets = tickets.annotate(
            _total_count=Window(expression=Count("pk"))
        )

        # Aplicar paginación.
        if limit is not None:
            tickets = tickets[offset:offset + limit]
        elif offset:
            tickets = tickets[offset:]

        ticket_rows = list(tickets)

        # Obtener el total sin realizar otra consulta cuando existen resultados.
        if ticket_rows:
            total_count = ticket_rows[0]._total_count
        else:
            # Si no hay resultados, se consulta el total de registros.
            total_count = services.list_tickets(
                status=status,
                priority=priority,
                team=request.GET.get("team"),
                q=request.GET.get("q"),
            ).count()

        data = [
            services.ticket_to_dict(ticket)
            for ticket in ticket_rows
        ]

        return JsonResponse({
            "count": total_count,
            "results": data,
        })

    denied = _staff_required(request)
    if denied:
        return denied

    try:
        ticket = services.create_ticket(_parse_json(request))
    except ValueError as exc:
        return _error(str(exc), 400)

    return JsonResponse(
        services.ticket_to_dict(ticket),
        status=201
    )


@require_http_methods(["GET", "PATCH", "PUT", "DELETE"])
def api_ticket_detail(request, ticket_id):
    denied = _authentication_required(request)
    if denied:
        return denied

    if request.method != "GET":
        denied = _staff_required(request)
        if denied:
            return denied

    try:
        ticket = services.get_ticket(ticket_id)
    except Ticket.DoesNotExist:
        return _error("Ticket no encontrado.", 404)

    if request.method == "GET":
        return JsonResponse(services.ticket_to_dict(ticket))

    if request.method == "DELETE":
        ticket.delete()
        return HttpResponse(status=204)

    try:
        payload = _parse_json(request)

        if "status" in payload:
            ticket = services.change_status(
                ticket_id, payload["status"]
            )

        if "priority" in payload:
            ticket = services.change_priority(
                ticket_id, payload["priority"]
            )

        # Actualizar área y descripción.
        update_fields = []

        if "team" in payload:
            if not isinstance(payload["team"], str):
                raise ValueError("El campo 'team' debe ser texto.")

            ticket.team = payload["team"].strip()
            update_fields.append("team")

        if "description" in payload:
            if not isinstance(payload["description"], str):
                raise ValueError("El campo 'description' debe ser texto.")

            ticket.description = payload["description"].strip()
            update_fields.append("description")

        if update_fields:
            update_fields.append("updated_at")
            ticket.save(update_fields=update_fields)

    except ValueError as exc:
        return _error(str(exc), 400)

    return JsonResponse(services.ticket_to_dict(ticket))


@require_http_methods(["GET"])
def api_stats(request):
    denied = _authentication_required(request)
    if denied:
        return denied
    return JsonResponse(services.ticket_stats())
