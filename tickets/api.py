import json
from json import JSONDecodeError

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from . import services
from .models import Ticket


def _error(message, status):
    return JsonResponse({"error": message}, status=status)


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


@csrf_exempt
@require_http_methods(["GET", "POST"])
def api_tickets(request):
    if request.method == "GET":
        try:
            status = _validate_filter(
                request.GET.get("status"), Ticket.Status, "status"
            )
            priority = _validate_filter(
                request.GET.get("priority"), Ticket.Priority, "priority"
            )
        except ValueError as exc:
            return _error(str(exc), 400)
        tickets = services.list_tickets(
            status=status,
            priority=priority,
            team=request.GET.get("team"),
            q=request.GET.get("q"),
        )
        data = [services.ticket_to_dict(ticket) for ticket in tickets]
        return JsonResponse({"count": len(data), "results": data})

    try:
        ticket = services.create_ticket(_parse_json(request))
    except ValueError as exc:
        return _error(str(exc), 400)
    return JsonResponse(services.ticket_to_dict(ticket), status=201)


@csrf_exempt
@require_http_methods(["GET", "PATCH", "PUT"])
def api_ticket_detail(request, ticket_id):
    try:
        ticket = services.get_ticket(ticket_id)
    except Ticket.DoesNotExist:
        return _error("Ticket no encontrado.", 404)

    if request.method == "GET":
        return JsonResponse(services.ticket_to_dict(ticket))

    try:
        payload = _parse_json(request)
        if "status" in payload:
            ticket = services.change_status(ticket_id, payload["status"])
        if "priority" in payload:
            ticket = services.change_priority(ticket_id, payload["priority"])
    except ValueError as exc:
        return _error(str(exc), 400)
    return JsonResponse(services.ticket_to_dict(ticket))


@require_http_methods(["GET"])
def api_stats(request):
    return JsonResponse(services.ticket_stats())
