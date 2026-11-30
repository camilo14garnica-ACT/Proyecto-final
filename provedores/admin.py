from django.contrib import admin
from .models import Proveedor


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'tipo_documento', 'numero_documento', 'telefono', 'ciudad', 'categoria', 'estado', 'fecha_registro')
    list_filter = ('estado', 'tipo_documento', 'ciudad')
    search_fields = ('nombre', 'numero_documento', 'ciudad', 'categoria')
    readonly_fields = ('fecha_registro', 'fecha_actualizacion')
    list_per_page = 20
