from django.db import models


class Ticket(models.Model):
    class Priority(models.TextChoices):
        BAJA = "Baja", "Baja"
        MEDIA = "Media", "Media"
        ALTA = "Alta", "Alta"
        URGENTE = "Urgente", "Urgente"

    class Status(models.TextChoices):
        ABIERTO = "Abierto", "Abierto"
        EN_PROGRESO = "En progreso", "En progreso"
        RESUELTO = "Resuelto", "Resuelto"
        CERRADO = "Cerrado", "Cerrado"

    title = models.CharField(max_length=200)
    requester = models.CharField(max_length=120)
    email = models.EmailField()
    team = models.CharField(max_length=120, blank=True)
    priority = models.CharField(
        max_length=20, choices=Priority.choices, default=Priority.MEDIA
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ABIERTO
    )
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.title} ({self.status})"
