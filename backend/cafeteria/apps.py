from datetime import timedelta

from django.apps import AppConfig
from django.conf import settings
from django.contrib.auth.signals import user_logged_in
from django.utils import timezone


def expirar_desde_el_inicio(sender, request, user, **kwargs):
    # Fecha fija: usar la aplicación (por ejemplo, el carrito) no alarga la sesión.
    request.session.set_expiry(timezone.now() + timedelta(seconds=settings.SESSION_COOKIE_AGE))


class CafeteriaConfig(AppConfig):
    name = 'cafeteria'
    verbose_name = 'Cafetería Fiores'

    def ready(self):
        user_logged_in.connect(expirar_desde_el_inicio)
