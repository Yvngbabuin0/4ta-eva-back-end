"""Control de acceso por rol. El inicio de sesión lo exige el middleware."""
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied


def _exigir(es_encargado):
    def comprobar(usuario):
        if usuario.is_staff != es_encargado:
            raise PermissionDenied
        return True
    return user_passes_test(comprobar)


solo_cliente = _exigir(es_encargado=False)
solo_encargado = _exigir(es_encargado=True)


class SoloEncargadoMixin(UserPassesTestMixin):
    raise_exception = True

    def test_func(self):
        return self.request.user.is_staff
