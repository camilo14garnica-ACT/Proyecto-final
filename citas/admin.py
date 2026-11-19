#-------------------------------------------------------------
#ADMIN DE CITAS
# Aqui le decimos a Django como mostrar cada modelo en /admin/
# Que columnas, que filtros, que buscador y que acciones
#-------------------------------------------------------------

#admin: herramientas del panel. messages: para mostrar avisos verdes/amarillos
from django.contrib import admin, messages

#traemos nuestros modelos desde models.py 
from .models import CategoriaServicio, Servicio, HorarioVeterinario, DiaNoDisponible, Cita

#@admin.register(Modelo): = #muestra este modelo en el admin con esta configuracion
@admin.register(CategoriaServicio)
class CategoriaServicioAdmin(admin.ModelAdmin):
    list_display =  ('nombre', 'estado')
    list_filter = ('estado',)
    search_fields = ('nombre',)

@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    # duracion_minutos no es un campo, es la @property del modelo
    #el admin tambien puede mostrarla como columna
    list_display = ('nombre', 'categoria', 'precio', 'duracion_minutos', 'estado')
    list_filter = ('categoria', 'estado')
    search_fields = ('nombre',)
    
@admin.register(HorarioVeterinario)
class HorarioVeterinarioAdmin(admin.ModelAdmin):
    list_display = ('veterinario', 'dia_semana', 'hora_inicio', 'hora_fin', 'activo')
    list_filter = ('veterinario', 'dia_semana', 'activo')
    # El admin ejecuta solo el método clean() del modelo,
    # así que aquí ya funciona la regla "inicio antes que fin" y "bloques de 30 min".
    
@admin.register(DiaNoDisponible)
class DiaNoDisponibleAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'veterinario', 'motivo')
    list_filter = ('veterinario',)
    # Barra de navegacion por año > mes > dia encima de la tabla
    date_hierarchy = 'fecha'
    
@admin.register(Cita)
class CitaAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'hora_inicio', 'hora_fin', 'mascota', 'servicio', 'veterinario', 'estado')
    list_filter = ('estado', 'veterinario', 'fecha')
    # Doble guien bajo (__) para buscar entradas a otras tablas:
    # "nombre de la mascota" y "usuario del dueño de la mascota"
    search_fields = ('mascotas__nombre', 'mascotas__clientes__username', 'mascota__Cliente__first_name')
    date_hierarchy = 'fecha'
    
    # Campos que se ven pero NO se pueden editar a mano,
    # porque los llena el sistema o los metodos confirmar()/rechazar()
    readonly_fields = ('hora_fin', 'creada_por', 'confirmada_por', 'fecha_confirmacion', 'fecha_creacion', 'fecha_actualizacion')
    
    # Trae mascotas, servicio y veterinario en una sola CONSULTA
    #en vez de una consulta por cada fila (la tabla carga mas rapido)
    list_select_related = ('mascota', 'servicio', 'veterinario')
    
    #acciones del menu despegable "accion" que sale encima de la tabla
    actions = ['confirmar_citas']

@admin.action(description='confirmar las citas seleccionadas')
def confirmar_cita(self, request, queryset):
    # queryset = las citas que el usuario marcó con el checkbox.
    # Solo confirmamos las que están PENDIENTES; las demás se ignoran.
    pendientes = queryset.filter(estado=Cita.EstadoCita.PENDIENTE)
    omitidas = queryset.count() - pendientes.count()
    
    total = 0
    for cita in pendientes:
        #Usamos el metodo del modelo: asi se guarda quien confirmo y cuando
        cita.confirmar(request.user)
        total += 1
        
        # Avisos que aparecen arriba de la tabla
        self.messaje_user(request, f'{total} citas confirmadas'), messages.SUCCESS
        if omitidas:
            self.message_user(request, f'{omitidas} citas no estaban pendientes y no se cambiaron',
                              messages.Warning)
            

def save_model(self, request, obj, form, change):
    #Save_model se ejecuta al darle guardar en el admin
    #change = false: significa que la cita es NUEVA (no una edicion)
    #si es nueva, guardamos quien la creo (el usuario que esta en el admin)
    if not change:
        obj.creada_por = request.user
    super().save_model(request, obj, form, change)
    
                    
    
    
    