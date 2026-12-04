"""Control de acceso por rol. El inicio de sesión lo exige el middleware."""
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied


def es_barista(usuario):
    """El barista no es staff: se reconoce por el grupo «barista»."""
    return (usuario.is_authenticated and not usuario.is_staff
            and usuario.groups.filter(name='barista').exists())


def es_personal(usuario):
    """Encargado o barista: ambos atienden los pedidos del día."""
    return usuario.is_staff or es_barista(usuario)


def _exigir(condicion):
    def comprobar(usuario):
        if not condicion(usuario):
            raise PermissionDenied
        return True
    return user_passes_test(comprobar)


solo_cliente = _exigir(lambda u: not es_personal(u))
solo_encargado = _exigir(lambda u: u.is_staff)
solo_personal = _exigir(es_personal)


class SoloEncargadoMixin(UserPassesTestMixin):
    raise_exception = True

    def test_func(self):
        return self.request.user.is_staff
