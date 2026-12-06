from django.contrib import admin

from .models import Ticket


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "requester", "team", "priority", "status", "created_at")
    list_filter = ("status", "priority", "team")
    search_fields = ("title", "requester", "email", "description")
