from django.urls import path

from . import api, views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("api/tickets/", api.api_tickets, name="api-tickets"),
    path("api/tickets/stats/", api.api_stats, name="api-stats"),
    path("api/tickets/<int:ticket_id>/", api.api_ticket_detail, name="api-ticket-detail"),
]
