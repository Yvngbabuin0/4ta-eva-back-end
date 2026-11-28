from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

PRECIO_MINIMO = 100
PRECIO_MAXIMO = 20000

validar_codigo = RegexValidator(
    r'^CAF-[0-9]{3}\Z',
    'El código debe tener el formato CAF-000 (tres dígitos).',
)


class Categoria(models.Model):
    nombre = models.CharField(max_length=50, unique=True)
    descripcion = models.TextField('descripción', blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'categoría'
        verbose_name_plural = 'categorías'

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, related_name='productos', verbose_name='categoría')
    codigo = models.CharField('código', max_length=10, unique=True, validators=[validar_codigo])
    nombre = models.CharField(max_length=100)
    precio = models.PositiveIntegerField(validators=[
        MinValueValidator(PRECIO_MINIMO, 'El precio mínimo es $100.'),
        MaxValueValidator(PRECIO_MAXIMO, 'El precio máximo es $20.000.'),
    ])
    stock = models.PositiveIntegerField()
    disponible = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'


class Pedido(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente'
        EN_PREPARACION = 'EN_PREPARACION', 'En preparación'
        LISTO = 'LISTO', 'Listo'
        ENTREGADO = 'ENTREGADO', 'Entregado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    # Cada estado solo puede avanzar al siguiente de esta tabla.
    SIGUIENTE = {
        Estado.PENDIENTE: Estado.EN_PREPARACION,
        Estado.EN_PREPARACION: Estado.LISTO,
        Estado.LISTO: Estado.ENTREGADO,
    }

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='pedidos')
    fecha = models.DateTimeField(auto_now_add=True)
    hora_retiro = models.TimeField('hora de retiro')
    estado = models.CharField(max_length=15, choices=Estado.choices, default=Estado.PENDIENTE)
    total = models.PositiveIntegerField(default=0)
    observacion = models.TextField('observación', blank=True)

    class Meta:
        ordering = ['-fecha']

    def __str__(self):
        return f'Pedido #{self.pk} · {self.cliente} · {self.get_estado_display()}'

    @property
    def siguiente_estado(self):
        return self.SIGUIENTE.get(self.estado)

    @property
    def siguiente_estado_nombre(self):
        return self.siguiente_estado.label if self.siguiente_estado else ''

    def recalcular_total(self):
        self.total = sum(d.subtotal for d in self.detalles.all())
        self.save(update_fields=['total'])


class DetallePedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='detalles')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name='detalles')
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    precio_unitario = models.PositiveIntegerField('precio unitario')
    subtotal = models.PositiveIntegerField(editable=False)

    class Meta:
        verbose_name = 'detalle de pedido'
        verbose_name_plural = 'detalles de pedido'
        constraints = [
            models.UniqueConstraint(fields=['pedido', 'producto'], name='producto_unico_por_pedido'),
        ]

    def __str__(self):
        return f'{self.cantidad} × {self.producto.nombre} (pedido #{self.pedido_id})'

    def save(self, *args, **kwargs):
        self.subtotal = self.cantidad * self.precio_unitario
        super().save(*args, **kwargs)
