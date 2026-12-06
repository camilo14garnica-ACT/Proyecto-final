"""Pruebas de la de horarios libres
Se corren con: python manage.py test citas"""

import unittest
from datetime import time

from .disponibilidad import calcular_inicios_libres

def h(texto):
    """09:30 -> time(9, 30')"""
    horas, minutos = texto.split(":")
    return time(int(horas), int(minutos))

def como_texto(lista):
    return [f"{x:%H:%M}" for x in lista]


class HorariosLibresTest(unittest.TestCase):
    def test_servicio_de_un_bloque_ocupa_cada_30_minutos(self):
        r = calcular_inicios_libres([(h("08:00"), h("12:00"))], 30, [])
        self.assertEqual(
            como_texto(r),
            ["08:30", "09:30", "10:00", "10:30", "11:00", "11:30"],
        )
        
    def test_una_cita_pegada_a_otra_si_se_permite(self):
        ocupados = [(h("08:00"), h("08:30"))]
        r = calcular_inicios_libres([(h("08:00"), h("09:00"))], 30, ocupados)
        self.assertEqual(como_texto(r), ["08:30"])
        
    def test_dos_tramos_en_el_mismo_dia(self):
        tramos = [(h("08:00"), h("09:00")), (h("14:00"), h("15:00"))]
        r = calcular_inicios_libres(tramos, 30, [])
        self.assertEqual(como_texto(r), ["08:00", "08:30", "14:00", "14:30"])
        
    def test_no_hay_espacio_si_el_servicio_es_mas_largo_que_el_tramo(self):
        r = calcular_inicios_libres([(h("08:00"), h("08:30"))], 60, [])
        self.assertEqual(r, [])
    
    def test_minimo_inicio_quita_horas_que_ya_pasaron(self):
        r = calcular_inicios_libres([(h("08:00"), h("11:00"))], 30, [], minimo_inicio=h("09:10"))
        self.assertEqual(como_texto(r), ["09:30", "10:00", "10:30"])    
    
    def test_tramo_que_no_empieza_en_punto_se_ajusta_a_la_cuadricula(self):
        r = calcular_inicios_libres([(h("08:15"), h("10:00"))], 30, [])
        self.assertEqual(como_texto(r), ["08:30", "09:00", "09:30"])
    
    def test_tramos_repetidos_no_duplican_horas(self):
        tramos = [(h("08:00"), h("09:00")), (h("08:00"), h("09:00"))]
        r = calcular_inicios_libres(tramos, 30, [])
        self.assertEqual(como_texto(r), ["08:00", "08:30"])    
        
    def test_dia_completamente_ocupado(self):
        ocupados = [(h("08:00"), h("09:00"))]
        r = calcular_inicios_libres([(h("08:00"), h("09:00"))], 30, ocupados)
        self.assertEqual(r, [])
        
    def test_duracion_cero_da_error(self):
        with self.assertRaises(ValueError):
            calcular_inicios_libres([(h("08:00"), h("09:00"))], 0, [])


if __name__ == "__main__":
    unittest.main()
