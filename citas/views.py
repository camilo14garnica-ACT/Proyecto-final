# ============================================================
# VISTAS DE CITAS
# La vista es el "cerebro" de cada página: recibe la petición,
# decide qué datos usar y qué plantilla mostrar.
# ============================================================

# messages: avisos que se muestran una vez (ej. "cita solicitada")
from django.contrib import messages
# IntegrityError: el error que da la base de datos si se rompe una regla (UniqueConstraint)
from django.db import IntegrityError, transaction
# reverse_lazy: convierte el NOMBRE de una url en su dirección (ej. 'citas:mis_citas' -> '/citas/mis-citas/')
from django.urls import reverse_lazy
# Las vistas genéricas de Django
from django.views.generic import CreateView, ListView

from .forms import CitaClienteForm
from .mixins import ClienteRequeridoMixin
from .models import Cita

# ============================================================
# CLIENTE: PEDIR UNA CITA
# ============================================================

class CitaCreateView(ClienteRequeridoMixin, CreateView):
    model = Cita                        #que modelo crea
    form_class = CitaClienteForm        # que formulario usa
    template_name = 'citas/cita_form.html'  #que plantilla muestra
    success_url = reverse_lazy('citas:mis_citas')   #a donde va si todo sale bien
    
    def get_form_kwargs(self):
        # Aquí armamos los datos con que se crea el formulario.
        # Le agregamos 'cliente' para que el __init__ del formulario
        # muestre SOLO las mascotas de este usuario.
        kwargs = super().get_form_kwargs()
        kwargs['cliente'] = self.request.user
        return kwargs
    
    def form_valid(self, form):
        # Se ejecuta cuando el formulario pasó TODAS las revisiones.
        # form.instance = la cita que está a punto de guardarse.
        form.instance.creada_por = self.request.user
        #El estado NO lo tocamos: queda PENDIENTE (El valor por defecto del modelo)
        
        try:
            # transaction.atomic(): si algo falla al guardar, se deshace todo
            with transaction.atomic():
                respuesta = super().form_valid(form)
        except IntegrityError:
            # Caso raro: dos clientes pidieron el MISMO espacio al mismo segundo.
            # El formulario aprobó a los dos, pero la base de datos (UniqueConstraint)
            # solo deja guardar al primero. Al segundo le mostramos este aviso.
            form.add_error(None, 'Alguien acaba de tomar ese horario. Por favor escoge otro')
            return self.form_invalid(form)
        
        messages.success(
            self.request,
            'Tu cita fue solicitada. Te avisareos cuando la veterinaria la confirme'
        )
        return respuesta


# ============================================================
# CLIENTE: VER MIS CITAS
# ============================================================

class MisCitasView(ClienteRequeridoMixin, ListView):
    template_name = 'citas/mis_citas.html'
    # Nombre con que la lista llega a la plantilla: {% for cita in citas %}
    context_object_name = 'citas'
    
    def get_queryset(self):
        # SOLO las citas de las mascotas de este cliente.
        # mascota__Cliente = "el dueño de la mascota" (doble guion bajo)
        return (
            Cita.objects.filter(mascota__cliente=self.request.user)
            # Trae mascota, servicio y veterinario en la misma consulta (más rápido)
            .select_related('mascota', 'servicio', 'veterinario')
            # las mas nuevas primero 
            .order_by('-fecha', '-hora_inicio')
        )
        