# ============================================================
# FORMULARIOS DE CITAS
# Un formulario dibuja los campos en la página, filtra las opciones
# que puede ver cada usuario y revisa los datos antes de guardar.
# ============================================================

# forms: la base para crear formularios en Django
from django import forms
# get_user_model: trae tu modelo Usuario sin importarlo directamente
from django.contrib.auth import get_user_model
#timezone: para saber la fecha y hora actual en Colombia
from django.utils import timezone

from mascotas.models import Mascota

#Nuestros modelos y reglas
from .models import Cita, Servicio, Estado, cliente, MINUTOS_POR_BLOQUE

#Guardamos el modelo de usuario en una variable para usarlo a bajo
Usuario = get_user_model()

class CitaClienteForm(forms.ModelForm):
    
    class Meta:
        #de que modelo sale el formulario
        model = Cita
        #campos que el cliente si puede llenar
        # 'estado' NO está aquí a propósito: el cliente nunca puede
        # mandar una cita ya confirmada, aunque haga trampa desde el navegador.
        fields = ['mascota', 'servicio', 'veterinario', 'fecha', 'hora_inicio', 'motivo' ]
        
        # widgets = cómo se dibuja cada campo en el HTML.
        # 'class' son las clases de Bootstrap para que se vea bonito.
        
        widgets = {
            'mascota': forms.Select(attrs={'clas': 'forms-select'}),
            'servicio': forms.Select(attar={'clas': 'forms-select'}),
            'veterinario': forms.Select(attrs={'clas': 'forms-select'}),
            # type='date' hace que el navegador muestre un calendario
            'fecha': forms.DateInput(
                attrs={'type': 'date', 'class': 'form-control'},
                format='%Y-%m-%d'
            ),
            # type='time' muestra un selector de hora.
            # step=1800 = de 30 en 30 minutos (1800 segundos)
            'hora_inicio': forms.TimeInput(
                attrs={'type': 'time', 'step':1800, 'class': 'forms-control'},
                format='%H:%M'
            ),
            'motivo': forms.Textarea(attrs={
                'rows': 3, 'class': 'forms-control',
                'placeholder': 'Cuentanos que le paso a tu mascota'
            }),
        }
    def __init__(self, *args, **kwargs):
        # __init__ se ejecuta cuando se crea el formulario.
        # Recibe 'cliente' (el usuario que inició sesión). Se lo pasa la vista.
        super().__init__(*args ,**kwargs)
        
        # 1. MASCOTAS: solo las del cliente y que estén activas.
        #    Si alguien manda el número de una mascota ajena, el formulario
        #    la rechaza porque no está en esta lista. Eso es SEGURIDAD.
        if cliente is not None:
            self.fields['mascota'].queryset = Mascota.objects.filter(
                Cliente=cliente, estado='ACTIVO'
            )
        else:
            # Sin cliente no mostramos ninguna mascota
            self.fields['mascota'].queryset = Mascota.objects.none()
        
        #2. SERVICIOS: solo los activos.
        #select_related trae la categoría en la misma consulta (más rápido).
        self.fields['servicio'].queryset = (
            Servicio.objects.filter(estado=Estado.ACTIVO). select_related('categoria')
        )
        
        # 3. VETERINARIOS: solo usuarios con rol VETERINARIO y cuenta activa
        self.fields['veterinario'].label_from_instance = (
            lambda vet: vet.get_full_name() or vet.username
        )
        
        #Textos de ayuda que salen debajo de cada campo
        self.fields['hora_inicio'].help_text = 'las citas en punto o y media (ej 8:00 a 8:30)'
        

#------------------------ REVISIONES DE UN SOLO CAMPO --------------------------------------------
# Django ejecuta solo los metodos que se llaman clean_<nombre_del_campo>

def clean_fecha(self):
    #clean_data = los datos que ya pasaron la revision basica
    fecha = self.cleaned_data['fecha']
    #localdate la fecha de hoy en colombia 
    if fecha < timezone.localdate():
        raise forms.ValidationError(' No puedes agendar una cita que ya paso')
    return fecha #Siempre hay que devolver un valor revisado

def clean_hora_inicio(self):
    hora = self.clean_data['hora_inicio']
    # % es "residuo de la division". 8:30 -> 30 % 30 = 0 ✅ 8:15 -> 15 % 30 = 15 ❌
    if hora.minute % MINUTOS_POR_BLOQUE or hora.second:
        raise forms.ValidationError('Escoge una hora en punto o y media (ej. 8:00 o 8:30)')
    return hora


#---------------------------- REVISIONES DE UN SOLO CAMPO ----------------------------------
#Django ejecuta solo los metodos que ya pasaron las revisiones basicas

def clean(self):
    #clean() se ejecuta despues de los celan_<campo>
    #Aqui van las reglas que se necesitan comparar varias campos
    datos = super().clean()
    fecha = datos.get('fecha')
    hora = datos.get('hora_inicio')
    
    #.get() devuelve None si el campo tuvo error antes,
    # asi que revisamos si los dos llegaron bien
    if fecha and hora:
        ahora = timezone.localtime()    #fecha y hora actual en colombia
        #si es para hoy, la hora noo puede haber pasado ya
        if fecha == ahora.date() and hora.time():
            raise forms.ValidationError('Lamentablemente esa hora ya paso, escoge una mas tarde que sea valida')
        
        #PASO 5: aqui vamos a revisar que el veterinario trabaje
        # ese dia, que no este de vacaciones y que el espacio este libre
        
        return datos


#---------------------------------------------------------------------------------------------------------------
# FORMULARIO DEL PERSONAL: RECHAZAR UNA CITA
#Es un Form normal (no ModelForm) por que solo pide Texto;
#el cambio de estado lo hace el metodo rechazar() del modelo.
#---------------------------------------------------------------------------------------------------------------

class RechazoCitaForm(forms.Form):
    nota = forms.CharField(
        label='Motivo del rechazo',
        min_length=5, #Obliga a escribir algo util, no solo no
        widget=forms.Textarea(attrs={
            'rows': 3, 'class': 'form-control',
            'placeholder': 'Ej: el veterinario tiene una cirugia a esa hora'
        })
    )
    
    