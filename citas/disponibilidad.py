#----------------------------------------------------------------------------
#DISPONIBILIDAD DE LOS VETERINARIOS 
#Aqui estan todas las reglas para saner si un veterinario puede
#atender en cierta fech y hora. las usan el formulaio(para revisar
# la cita) y el calendario (para mostrar los espacios libres)
#un solo lugar = las mismas reglas en todo el sistema.

#datetime: para hcaer cuentas con horas
from datetime import datetime, date, timedelta

# Q para escribir condiciones con "O" (|) en las consultas
from django.db.models import Q
#timezome: fecha y hora actual en colombia
from django.utils import timezone

from .models import HorarioVeterinario, DiaNoDisponible, Cita, MINUTOS_POR_BLOQUE


#------------------------- FUNCIONES DE AYUDA (piezas pequeñas)-----------------------------

def sumar_minutos(hora, minutos):
    """Suma minutos a una hora. Ej: sumar_minutos(8:00, 90) -> 9:30.
    Python no deja sumar minutos a una hora sola, por eso la unimos
    a una fecha cualquiera (date.min), sumamos y sacamos solo la hora."""
    return (datetime.combine(date.min, hora) + timedelta(minutes=minutos)).time()

def se_cruzan(inicio_a, fin_a, inicio_b, fin_b):
    """¿Dos rangos de tiempo se cruzan?
    Se cruzan si cada uno empieza antes de que el otro termine.
    Si uno termina justo cuando el otro empieza (10:00 y 10:00), NO se cruzan."""
    return inicio_a < fin_b and inicio_b < fin_a

def esta_en_dia_no_dispoible(veterinario,fecha):
    """¿Ese día el veterinario no atiende?
    Sirve si el día es SOLO de él (vacaciones) o de TODA la
    veterinaria (festivo: veterinario vacío)."""
    return DiaNoDisponible.objects.filter(
        Q(veterinario=veterinario) | Q(veterinario__isnull=True),   # |significa "o"
        fecha=fecha,
    ).exists()  #exists() devuelve True/False sin trae todos los datos (mas rapido)
    
def horarios_del_dia(veterinario, fecha):
    """Los horarios activos del veterinario para el día de la semana de esa fecha.
    fecha.weekday() da 0 para lunes ... 6 para domingo (igual que DiaSemana)."""
    return HorarioVeterinario.objects.filter(
        veterinario=veterinario,
        dia_semana=fecha.weekday(),
        activo=True,
    )
def citas_ocuapdas(veterinario, fecha, excluir_cita_id=None):
    """Las citas que ocupan la agenda del veterinario ese día.
    Las CANCELADAS no cuentan, porque liberaron su espacio.
    excluir_cita_id sirve al EDITAR una cita: para que no choque consigo misma."""
    citas = Cita.objects.filter(veterinario=veterinario, fecha=fecha). exclude(
        estado=Cita.EstadoCita.CANCELADA
    )
    if excluir_cita_id:
        citas = citas.exclude(pk=excluir_cita_id)
    return citas



#---------------- FUNCION 1: REVISAR UNA CITA -------------------------------
def revisa_disponibilidad(fecha, veterinario, hora_inicio, servicio, excluir_cita_id=None):
    """Revisa si la cita que pidió el cliente es posible.
    Devuelve None si TODO está bien,
    o un texto explicando el problema (ese texto se le muestra al cliente)."""
    
    # la cita termina = inicio + lo que dura el servicio
    hora_fin = sumar_minutos(hora_fin, servicio.duracion_minutos)
    
    # Revisión 1: si al sumar se pasa de medianoche, la hora "da la vuelta"
    # y queda más temprano que el inicio (ej. 23:30 + 60 min = 00:30)
    if hora_fin <= hora_inicio:
        return 'El servicio terminara despues de medianoche. Escoge una hora mas temprano'
    
    #Revision 2 ¿vacaiones o festivos?
    if esta_en_dia_no_dispoible(veterinario, fecha):
        return 'El veterinario no atiende en esta fecha. Escoge otro dia'
    
    #Revision 3: ¿trabaja ese dia y la cita cabe COMPLETA dentro de uno de sus horarios?
    
    horarios = horarios_del_dia(veterinario, fecha)
    if not horarios.exists():
        return 'El veterinario no trabaja ese dia de la semana'
    
    # any() = "¿al menos uno cumple?". La cita debe empezar y terminar
    # dentro del mismo horario (ej. dentro de 8:00-12:00).
    cabe = any(
        h.hora_inicio <= hora_inicio and hora_fin <= h.hora_fin
        for h in horarios
    )
    if not cabe:
        return (f'la cita iria de {hora_inicio:%H:%M} a {hora_fin:%H:%M}'
                f'y queda fuera del horario del veterinario')

    # Revision 4: ¿se cruza con otra cita?
    for cita in citas_ocuapdas(veterinario, fecha, excluir_cita_id):
        if se_cruzan(hora_inicio, hora_fin, cita.hora_inicio, cita.hora_fin):
            return (f'El veterinario ya tiene una cita de {cita.hora_inicio:%H:%M}'
                    f'a {cita.hora_fin:%H:%M}. Escoge otra cita')
    # Si pasa las 4 revisiones, esta libre
    return None


#------------------ FUNCION 2: LISTAR LOS ESPACIOS LIBRES ------------------------------------------
def espacios_libres(veterinario, fecha, servicio):
    """Devuelve la lista de horas en las que SÍ se puede empezar ese servicio.
    Ej: [08:00, 08:30, 10:00, ...]. La usará el calendario del cliente."""
    
    ahora = timezone.localtime()
    
    #Fechas pasadas o dias no disponibles: no hay espacios
    if fecha < ahora.date() or esta_en_dia_no_dispoible(veterinario, fecha):
        return []
    
    # Traemos las citas UNA sola vez y las guardamos en una lista,
    # para no consultar la base de datos en cada vuelta del ciclo
    ocupadas = list(citas_ocuapdas(veterinario, fecha))
    duracion = servicio.duracion_minutos
    libres = []
    
    #Recorremos cada horario del dia (ej 8:00-12:00 y 14:00-18:00)
    for horario in horarios_del_dia(veterinario, fecha):
        hora = horario.hora_inicio
        
        # Probamos cada bloque de 30min: 8:30, 9:00...
        while True:
            fin = sumar_minutos(hora, duracion)
            #Si el servicio ya no cabe antes del cierre, terminamos este horario
            if fin > horario.hora_fin or fin <= hora:
                break
            # Si no se cruza con NINGUNA cita, esa hora esta libre
            if not any(se_cruzan(hora, fin, c.hora_inicio, c.hora_fin) for c in ocupadas):
                libres.append(hora)
            #Pasamos el siguiente bloque
            hora = sumar_minutos(hora, MINUTOS_POR_BLOQUE)
    #Si es HOY, quitamos las horas que ya pasaron
    if fecha == ahora.date():
        libres = [h for h in libres if h > ahora.time()]
    
    #set() quita repetidos (por si dos horarios se tocan) y sorted() ordena
    return sorted(set(libres))




        
    
        