from django.contrib import admin

from .models import Categoria, DetallePedido, Pedido, Producto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'activa']
    search_fields = ['nombre']
    list_filter = ['activa']


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ['codigo', 'nombre', 'categoria', 'precio', 'stock', 'disponible']
    search_fields = ['codigo', 'nombre']
    list_filter = ['categoria', 'disponible']


class DetallePedidoInline(admin.TabularInline):
    model = DetallePedido
    extra = 0
    min_num = 1  # un pedido tiene al menos un detalle
    readonly_fields = ['subtotal']

    def get_formset(self, request, obj=None, **kwargs):
        kwargs['validate_min'] = True
        return super().get_formset(request, obj, **kwargs)


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ['id', 'cliente', 'fecha', 'hora_retiro', 'estado', 'total']
    search_fields = ['=id', 'cliente__username', 'cliente__first_name']
    list_filter = ['estado', 'fecha']
    # El estado y el total los controla la aplicación (orden de estados y reposición de stock).
    readonly_fields = ['estado', 'total', 'fecha']
    inlines = [DetallePedidoInline]

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        form.instance.recalcular_total()


@admin.register(DetallePedido)
class DetallePedidoAdmin(admin.ModelAdmin):
    """Consulta de detalles; se crean y quitan desde su pedido."""
    list_display = ['pedido', 'producto', 'cantidad', 'precio_unitario', 'subtotal']
    search_fields = ['producto__nombre', 'producto__codigo', 'pedido__cliente__username']
    list_filter = ['pedido__estado', 'producto__categoria']
    readonly_fields = ['pedido', 'producto', 'subtotal']

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        # El borrado en cascada desde el pedido sigue permitido.
        if request.resolver_match and request.resolver_match.url_name.startswith('cafeteria_pedido_'):
            return super().has_delete_permission(request, obj)
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        obj.pedido.recalcular_total()
