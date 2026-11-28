from django import template

register = template.Library()


@register.filter
def clp(valor):
    """Pesos chilenos con separador de miles: 1500 -> $1.500"""
    return f'${int(valor):,}'.replace(',', '.')
