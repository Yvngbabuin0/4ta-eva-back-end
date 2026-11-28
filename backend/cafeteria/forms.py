from django import forms

from .models import Categoria, Producto


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ['nombre', 'descripcion', 'activa']
        widgets = {'descripcion': forms.Textarea(attrs={'rows': 3})}


class ProductoForm(forms.ModelForm):
    # Los validadores de código, precio y stock vienen del modelo.
    class Meta:
        model = Producto
        fields = ['categoria', 'codigo', 'nombre', 'precio', 'stock', 'disponible']
        help_texts = {'codigo': 'Formato CAF-000', 'precio': 'Entre $100 y $20.000'}
