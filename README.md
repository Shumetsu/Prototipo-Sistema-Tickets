# Prototipo de sistema de tickets

Panel de soporte demostrativo hecho con Django. Incluye tickets de ejemplo, búsqueda, filtros, creación simulada de solicitudes y cambio de estado en la interfaz.

El panel de inicio usa datos de muestra, pero el proyecto incorpora una capa real de dominio sobre SQLite (`Ticket`) y una API JSON para ejecutar las pruebas funcionales del Paso 9.1.

## Ejecutar localmente

1. Instala Python 3.10 o posterior.
2. En esta carpeta, crea y activa un entorno virtual si lo deseas.
3. Instala dependencias: `python -m pip install -r requirements.txt`
4. Aplica migraciones: `python manage.py migrate`
5. Inicia el servidor: `python manage.py runserver`
6. Abre `http://127.0.0.1:8000/`.

Es una maqueta para presentar y probar el flujo visual; no está preparada para uso en producción.

## API de tickets

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/tickets/` | Lista tickets. Filtros: `status`, `priority`, `team`, `q`. |
| POST | `/api/tickets/` | Crea un ticket en SQLite. |
| GET | `/api/tickets/<id>/` | Obtiene un ticket. |
| PATCH/PUT | `/api/tickets/<id>/` | Actualiza `status` (transiciones válidas) y/o `priority`. |
| GET | `/api/tickets/stats/` | Totales por estado y prioridad. |

Estados: `Abierto` → `En progreso` → `Resuelto` → `Cerrado` (con retrocesos permitidos según `tickets/services.py`).

Todas las rutas de la API requieren una sesión autenticada. Las operaciones de escritura (`POST`, `PATCH`, `PUT`) requieren un usuario con `is_staff=True`. La API conserva la protección CSRF de Django, por lo que los clientes con sesión deben enviar el token CSRF.

Para desarrollo local sobre HTTP, las cookies seguras se pueden desactivar con `DJANGO_SECURE_COOKIES=0`. En producción deben permanecer activas y el servicio debe publicarse mediante HTTPS.

## Pruebas funcionales (Paso 9.1)

Cada tipo de prueba se ejecuta en su propio workflow de GitHub Actions:

| Workflow | Archivo | Cobertura |
| --- | --- | --- |
| Unitarias (> 80%) | `.github/workflows/unit-tests.yml` | `tickets/models.py` + `tickets/services.py` |
| Integración (APIs, BD) | `.github/workflows/integration-tests.yml` | Endpoints JSON contra SQLite |
| Sistema (E2E, rendimiento) | `.github/workflows/system-tests.yml` | Ciclo de vida completo + latencia |
| Seguridad (autenticación y autorización) | `.github/workflows/security-tests.yml` | Acceso, roles, CSRF y cookies |

Ejecución local:

```bash
pip install -r requirements.txt
coverage run --source=tickets.models,tickets.services manage.py test tickets.tests.test_unit
coverage report --fail-under=80 -m
python manage.py test tickets.tests.test_integration -v 2
python manage.py test tickets.tests.test_system -v 2
python manage.py test tickets.tests.test_security -v 2
```
