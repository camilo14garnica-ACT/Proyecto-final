"""Cálculo de horarios libres.

Este archivo no usa Django a propósito: así la parte más delicada del módulo
se puede probar sola y rápido (ver test_disponibilidad.py).
"""
from datetime import time

# Cada bloque dura 30 minutos (decisión del proyecto)
MINUTOS_POR_BLOQUE = 30


def _a_minutos(hora):
    return hora.hour * 60 + hora.minute


def _a_hora(minutos):
    return time(minutos // 60, minutos % 60)


def calcular_inicios_libres(tramos, duracion_minutos, ocupados, minimo_inicio=None,
                            paso=MINUTOS_POR_BLOQUE):
    """Devuelve las horas de inicio en las que cabe un servicio.

    tramos:           lista de (hora_inicio, hora_fin) en que atiende el veterinario.
    duracion_minutos: lo que dura el servicio.
    ocupados:         lista de (hora_inicio, hora_fin) de citas que ya existen.
    minimo_inicio:    no ofrecer horas anteriores a esta (para el día de hoy).
    paso:             cada cuántos minutos puede empezar una cita (8:00, 8:30, ...).
    """
    if duracion_minutos <= 0:
        raise ValueError("La duración del servicio debe ser mayor que cero.")

    ocupados_min = [(_a_minutos(i), _a_minutos(f)) for i, f in ocupados]
    minimo = _a_minutos(minimo_inicio) if minimo_inicio else 0
    libres = set()

    for tramo_inicio, tramo_fin in tramos:
        inicio_tramo = _a_minutos(tramo_inicio)
        fin_tramo = _a_minutos(tramo_fin)

        # Primera hora posible, redondeada hacia arriba a la cuadrícula de 30 min
        primero = max(inicio_tramo, minimo)
        primero = -(-primero // paso) * paso

        # El servicio tiene que terminar antes de que acabe el tramo
        for inicio in range(primero, fin_tramo - duracion_minutos + 1, paso):
            final = inicio + duracion_minutos
            # Se cruza si empieza antes de que la otra termine y termina después de que empiece
            if any(inicio < o_fin and final > o_inicio for o_inicio, o_fin in ocupados_min):
                continue
            libres.add(inicio)

    return [_a_hora(m) for m in sorted(libres)]
                                  