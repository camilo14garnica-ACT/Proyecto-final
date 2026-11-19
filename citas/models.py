#---------------IMPORTACIONES DE GERRAMIENTAS QUE VAMOS A NECESITAR-----------------------
# models: la base de todo; de aquí salen los campos (CharField, DateField, etc.)
from django.db import models
#datetime:para unir fecha + hora. timedelta: para sumar o restar tiempo (ej. +30 minutos)
from datetime import datetime, timedelta
# settings: nos deja usar el modelo Usuario sin importarlo directamente
from django.conf import settings
# MinValueValidator: impide que un número sea menor a cierto valor
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
# Q: para escribir condiciones (ej. "estado distinto de CANCELADA")
from django.db.models import Q
# timezone: para saber la fecha y hora actual con la zona horaria correcta
from django.utils import timezone



#Reglas del negocio en un solo lugar (si cambian, se cambian aqui)

MINUTOS_POR_BLOQUE = 30
HORAS_MINIMAS_PARA_CANCELAS = 24

#-----------------------------------------------------------------
# OPCIONES FIJAS (choices)
# Son listas cerradas: el usuario solo puede escoger una de estas.
# En la pantalla salen como un desplegable (select).
# Formato: NOMBRE = 'lo que se guarda', 'lo que se muestra'
#-----------------------------------------------------------------

class Estado(models.TextChoices):
    ACTIVO ='ACTIVO', 'Activo'
    INACTIVO ='INACTIVO', 'Inactivo'
    
class DiaSemana(models.IntegerChoices):
    LUNES = 0, 'Lunes'
    MARTES = 1, 'Martes'
    MIERCOLES = 2, 'Miercoles'
    JUEVES = 3, 'Jueves'
    VIERNES = 4, 'Viernes'
    SABADO = 5, 'Sabado'
    DOMINGO = 6, 'Domingo'
    

#----------------------------- SERVICIOS -----------------------------
#Agrupa los servicios.
class CategoriaServicio(models.Model):
    #texto corto; unique=True impide dos categorias con el mismo nombre
    nombre = models.CharField ( 'Nombre', max_length=50, unique=True)
    #Texto largo; Blanck:True significa que es opcional
    descripcion = models.TextField('Descripcion', blank=True)
    #Usa la lista estado de arriba; si no se escoge nada, queda ACTIVO
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ACTIVO)
    
    
    class Meta:
        #Como se llama la tabla en el admin (en singular y prural)
        verbose_name = 'Categoria de servicios'
        verbose_name_plural = 'Categoria de servicios'
        #Orden por defecto al consuktar: alfabetico por nombre
        ordering = ['nombre']
        
    def __str__(self):
        # Lo que se muestra cuando Django imrpime una categoria 
        return self.nombre
    
    
class Servicio(models.Model):
    #Foreingkey ="pertenece a" cada servivcio pertenece a UNA categoria.
    #PROTECT: no deja borrar una categoria que todavia tenga servicios
    # related_name: desde una categoria podemos escribir categoria.serivicios.all()
    categoria = models.ForeignKey(
        CategoriaServicio, on_delete=models.PROTECT, related_name='servicios'
    )
    nombre = models.CharField('Nombre', max_length=100)
    descripcion = models.TextField('Descripcion', blank=True)
    #Numero para dinero. decimal_plcaes=0 por que en pesos no usamos centavos.
    #El validador impide precios negativos
    precio = models.DecimalField(
        'Precio(COP)', max_digits=10, decimal_places=0,
        validators=[MinValueValidator(0)]
    )
    #Cuanto espacios de 30 min ocupa un servicio. Ej: 1 = 30 min, 2 = 1 hora.
    #Minimo 1 minuto por un servicio no puede durar 0 minutos
    duracion_bloques = models.PositiveSmallIntegerField(
        'Duracion (Bloques de 30 minutos)', default=1,
        validators=[MinValueValidator(1)]
    )
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ACTIVO)
    
    class Meta:
        verbose_name = 'Servicios'
        verbose_name_plural = 'Servicios'
        #Primero ordena por el nombre de la categoria y luego por el del servicio
        ordering = ['categoria__nombre', 'nombre']    
    
    def __str__(self):
        #Ej baño completo(60min)
        return f'{self.nombre}({self.duracion_minutos} min)'
    
    @property
    def duracion_minutos(self):
        #@property: se usa como un campo (servicio.duracion_minutos),
        #pero no se guarda en la base de datos; se caulcula cada vez
        return self.duracion_bloques * MINUTOS_POR_BLOQUE
    
    
    #-----------------------------------------------------------------
    #modelo: horario del veterinario
    #que dias que horas trabaja cada veterinario
    #Ej Dr. Perez, lunes, 08:00 a 12.00
    #Puede tener varios horarios el mismos dia (mañana y tarde)
    
    class HorarioVeterinario(models.Model):
        #settings.AUTH_USER_MODEL = tu modelo Usuario.
        #CASCADE: si se borra el veterinario, se borran sus horarios
        # limit_choices_to: en el formulario solo salen usuarios con rol VETERINARIO.
        veterinario = models.ForeignKey(
            settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
            related_name='horarios', limit_choices_to={'rol': 'VETERINARIO'}
        )
        #Guarda un numero de 0 a 6, pero en pantalla muestra "lunes", "martes" ....
        dia_semana = models.PositiveSmallIntegerField('Dia', choices=DiaSemana.choices)
        # TimeField guarda solo la hora (sin fecha)
        hora_inicio = models.TimeField('Desde')
        hora_fin = models.TimeField('Hasta')
        # Para apagar un horario sin borrarlo
        activo = models.BooleanField(default=True)
        
        class Meta:
            verbose_name = 'Horario de veterinario'
            verbose_name_plural = 'Horario de veterinario'
            ordering = ['veterinario', 'dia_semana', 'hora_inicio']
        
        def __str__(self):
            #get_dia_semana_diaplay() convierte el numero en texto: 0 -> "lunes"
            #:%H:%M muestra la hora como 08:00
            return (f'{self.veterinario} - {self.get_dia_semana_display()}'
                    f'{self.hora_inicio:%H:%M} a {self.hora_fin:%H:%M}')
            
            
        def clean(self):
            #clean() es la revision que Django hace antes de guardar desde un formulario
            #Aqui ponemos reglas que un campo solo no puede revisar.
            if self.hora_inicio and self.hora_fin:
                #Regla 1: no puede empezar despues de terminar
                if self.hora_inicio >= self.hora_fin:
                    raise ValidationError('La hora de inicio debe ser antes de la hora de fin.')
                #Regla 2: la horas deben caer en bloques de 30 minutos Ej (0:00 u 8:30, no 8:00 a 8:15)
                for hora in(self.hora_inicio, self.hora_fin):
                    if hora.minute % MINUTOS_POR_BLOQUE or hora.second:
                        raise ValidationError('Las horas deben ser en punto o y media')
                    
#---------------------------------------------------------------------------------------------------------
#MODELO DE DIAS NO DSIPONIBLES
#Dias que no se atiende: vacaciones de un veterinario
#Dias festivos que la veterinario no atiende

class DiaNoDisponible(models.Model):
    #Datefield guarda solo fehca sin hora
    fecha = models.DateField('Fecha')
    # null=true, blank=True: el veterinario es opcional
    #vacio = aplica para TODA la veterinaria.
    veterinario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        null=True, blank=True, related_name='dias_no_disponibles',
        limit_choices_to={'rol': 'VETERINARIO'},
        help_text='Dejarlo vacio si toda la veterinaria esta cerrada Ej. dia festivo'
    )
    
    motivo = models.CharField('motivo', max_length=150)
    
    class Meta:
        verbose_name = 'Dia no disponible'
        verbose_name_plural = 'Dia no disponible'
        ordering = ['-fecha']
        
    def __str__(self):
        #si no hay veterinario mostrara "toda la veterinaria"
        quien = self.veterinario or 'Toda la veterinaira'
        return f'{self.fecha} - {quien}: {self.motivo}'



#------------------------------------------------------------------------------------------------------------
# MODELO DE CITAS
#El corazon del modulo: que mascota, que servicio
#con que vterinario, que dias y aque horas.

class Cita(models.Model):
    #Los estados en los que va estar la cita
    class EstadoCita(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente'            #Recien agendada
        CONFIRMADA = 'CONFIRMADA', 'Confirmada'          #la veterinaria la confirma
        ATENDIDA = 'ATENDIDA', 'Atendida'                #Ya se atendio la cita
        CANCELADA = 'CANCELADA', 'Cancelada'              #La cancelo el cliente o el personal
        NO_ASISTIO = 'NO_ASISTIO', 'No asistió'           #El cliente no llego
    
    
    # 'mascotas.Mascota' va entre comillas (app.Modelo) para no importar
    # el archivo de otra app. Así evitamos errores de importación en círculo.
    # PROTECT: no deja borrar una mascota que tenga citas (se cuida el historial).
    mascota = models.ForeignKey(
        'mascotas.Mascota', on_delete=models.PROTECT, related_name='citas'
    )            
           
    servicio = models.ForeignKey(
        Servicio, on_delete=models.PROTECT, related_name='citas'
    )
    
    # El veterinario que atenderá. Lo ESCOGE EL CLIENTE al agendar.
    # El sistema solo revisa que esté disponible; no acepta la cita.
    # limit_choices_to: en el formulario solo aparecen usuarios con rol VETERINARIO.
    veterinario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='citas_agendadas', limit_choices_to={'rol': 'VETERINARIO'}
    )
    
    fecha = models.DateField('Fecha')
    hora_inicio = models.TimeField('Hora')
    
    # Toda cita nace PENDIENTE. Solo el admin o el veterinario
    # la pasan a CONFIRMADA desde su panel (método confirmar()).
    # El cliente NUNCA verá este campo en su formulario.
    hora_fin = models.TimeField('Termina', editable=False)
    estado= models.CharField(
        max_length=12, choices=EstadoCita.choices, default=EstadoCita.PENDIENTE
    ) 
    motivo = models.TextField('Motivo de la consulta', blank=True)
    # Quién agendó la cita: el cliente o un empleado que la agendó por él.
    # SET_NULL: si se borra ese usuario, la cita queda y este campo queda vacío.
    creada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='citas_creadas'
    )
    #----------------- CONFIRMACION DEL PERSONAL ------------------------------
    #Quien confirma o rechaza la cita: un admin o unveterinario
    #null/blank=True porque al crearse la cita todavia nadie la ha revisado
    #SET_NULL : si se borra ese usuario, la cota no se pierde
    confirmada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='citas_confirmadas'
    )
    
    #Fecha y hora en que se confirmo. Vacio mientras siga pendiente.
    fecha_confirmacion = models.DateTimeField('Confirmada el', null=True, blank=True)
    # Nota interna del personal. Ej: "se cambio al Dr. Gomez por que, 
    # Dr, Perez tiene cirugia" o el motivo por el que se rechazo
    nota_personal = models.TextField('Nota del personal', blank=True)
    
    
    
    
    
    #auto_now_add: guarda la fehca UNA vez, cuando se crea la cita.
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    #auto_now: se actualiza CADA vez que se guarda la cita
    fecha_actualizacion = models.DateTimeField(auto_now=True)
    
    

    class Meta:
        verbose_name = 'Cita'
        verbose_name_plural = 'Citas'
        ordering = ['fecha', 'hora_inicio']
        # Regla dentro de la propia base de datos:
        # NO puede haber dos citas del mismo veterinario, el mismo día, a la misma hora...
        # ...SALVO que una esté cancelada (ese espacio queda libre otra vez).
        constraints = [
            models.UniqueConstraint(
                # Las columnas que no se pueden repetir juntas
                fields=['veterinario', 'fecha', 'hora_inicio'],
                # La regla no cuenta para citas canceladas
                condition=~Q(estado='CANCELADA'),
                # Nombre interno de la regla en la base de datos
                name='cita_unica_por_veterinario_y_hora',
                #Mensaje que vera el usuario si intenta ocupar un espacio ya tomado
                violation_error_message = 'Este veterinario ya tienen una cita para esa fecha y hora' 
            ),
        ]
        
        def __str__(self):
            #Ej: firularis - consulta general - (2026-11-20  08:30)
            return f'{self.mascota} - {self.servicio.nobre} - ({self.fecha} - {self.hora_inicio:%H:%M})'    


@property
def cliente(self):
    #El dueño no e guarda en la cita: se saca de la mascota
    "asi no repetimos datos"
    return self.mascota.Cliente

@property
def inico(self):
    #Une fecha + hora de un solo dato, con la zona horario de colombia
    #lo necesitamos para comparar con "ahora" (reglas de las 24 horas)
    return timezone.make_aware(datetime.combine(self.fecha, self.hora_inicio))

@property
def calcular_hora_fin(self):
    #Hora de inicio + duracion del servicio = hora en que termina 
    #Ej 8:00 + 60min = 9:00
    inicio = datetime.combine(self.fecha, self.hora_inicio)
    return (inicio + timedelta(minutes=seconds.servicio.duracion_minutos)).time()

def puede_cancelarse(self):
    #Solo se cancelan citas pendientes o confirmadas
    #(una atendida o ya cancelada no tiene sentido cancelarla)
    if self.estado not in(self.EstadoCita.PENDIENTE, self.EstadoCita.CONFIRMADO):
        return False
    #¿faltan mas de 24 horas para cancelar la cita? entonces si se puede cancelar
    return self.inicio - timezone.now() >= timedelta(hours=HORAS_MINIMAS_PARA_CANCELAS)

def puede_confirmarse(self):
    #Solo se confirma cita que esta esperando revision
    return self.estado == self.EstadoCita.PENDIENTE

def confirmar(self, usuario):
    #lo usa el admin o veterinario desde su panel
    #cambia el estado y deja registrada quien confirmo y cuando
    self.estado = self.EstadoCita.CONFIRMADO
    self.confirmado_por = usuario
    self.fecha_confirmacion = timezone.now()
    self.save()

def rechazar(self, usuario, nota):
    #Si el personal no puede atenderla, la cancela y explica por que.
    #Al quedar cancelada, ese espacio queda libre en su agenda
    #(por la condicio que pusimos en el UniqueConstraint)
    self.estado = self.EstadoCita.CANCELADA
    self.confirmada_por = self.usuario
    self.fecha_confirmacion = timezone.now()
    self.nota_personal = nota
    self.save()
    
def save(self, *args, **kwargs):
    #save() se ejecuta cada vez que se guarda una cita.
    # antes de guardar, calculamos la hora de fin automaticamente
    self.hora_fin = self.calcular_hora_fin()
    #.... y luego dejamos que Django la guarde
    super().save(*args, **kwargs)
    
    