from django import forms

from .models import Categoria, Producto
from .services import ErrorPedido, validar_hora_retiro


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


class ConfirmarPedidoForm(forms.Form):
    hora_retiro = forms.TimeField(
        label='Hora de retiro', widget=forms.TimeInput(attrs={'type': 'time'}),
        help_text='Entre 08:00 y 18:00, con al menos 20 minutos de anticipación.')
    observacion = forms.CharField(
        label='Observación (opcional)', required=False, max_length=500,
        widget=forms.Textarea(attrs={'rows': 2}))

    def clean_hora_retiro(self):
        hora = self.cleaned_data['hora_retiro']
        try:
            validar_hora_retiro(hora)
        except ErrorPedido as error:
            raise forms.ValidationError(str(error))
        return hora
