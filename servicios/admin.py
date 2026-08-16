from django.contrib import admin

from .models import Busqueda, ServicioAPI


@admin.register(Busqueda)
class BusquedaAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'usuario', 'tipo', 'valor', 'n_ok', 'total')
    list_filter = ('tipo', 'usuario')
    search_fields = ('valor',)
    readonly_fields = ('fecha',)


@admin.register(ServicioAPI)
class ServicioAPIAdmin(admin.ModelAdmin):
    list_display = (
        'nombre', 'categoria', 'metodo_http', 'metodo_auth', 'activo', 'actualizado'
    )
    list_filter = ('categoria', 'metodo_http', 'metodo_auth', 'activo')
    search_fields = ('nombre', 'descripcion')
    readonly_fields = ('tipos_input', 'creado', 'actualizado')
