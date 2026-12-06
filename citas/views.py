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
from django.views.generic import CreateView, ListView, DeleteView, UpdateView, View, DetailView, TemplateView
from django.utils.dateparse import parse_date
from datetime import datetime, timedelta

from django.shortcuts import get_object_or_404, redirect
from django.db.models import Count, Prefetch, ProtectedError, Q
from django.contrib.messages.views import SuccessMessageMixin
from .forms import CitaClienteForm
from .mixins import ClienteRequeridoMixin
from .models import Cita, Servicio, HORAS_MINIMAS_PARA_CANCELAS, CategoriaServicio, ahora_local, DiaNoDisponible
from .permisos import SoloAdminMixin, SoloClienteMixin, SoloPersonalMixin 
from .models import CategoriaServicio
from .forms import CategoriaServicioForm, AgendarCitaForm, CambiarEstadoCitaForm, DiaNoDisponible, DiaNoDisponibleForm, HorarioVeterinarioForm, ServicioForm, HorarioVeterinario
from django.contrib.auth import get_user_model
from . import services


Usuario = get_user_model()






#---------------------------------------------------------------------------------------------- utilidades

def _fecha(texto):
    """2026-11-20 o '2026-11-20T00:00-05:00', -> date (o None si es valida)"""
    try:
        return parse_date((texto or"")[:10])
    except ValueError:
        return None
    
def _servicio_activo(request):
    """Lee ?servicio=<id> de la dirección. Devuelve None si no es válido."""
    try:
        pk = int(request.GET.get("servicio", ""))
    except ValueError:
        return None
    return Servicio.object.filter(pk=pk, estado="ACTIVO", categoria__estado="ACTIVO").first()

class QuerystringMixin:
    """Guarda los filtros de la dirección para que los botones de página no los pierdan."""

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        parametros = self.request.GET.copy()
        parametros.pop("page", None)
        contexto["querystring"] = parametros.urlencode()
        return contexto
    

class PanelFormularioMixin(SoloAdminMixin, SuccessMessageMixin):
    """Base de las pantallas de crear y editar del panel del administrador."""

    template_name = "citas/panel/formulario.html"
    titulo = ""

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["titulo"] = self.titulo
        contexto["volver_url"] = self.success_url
        return contexto
    
class PanelEliminarView(SoloAdminMixin, DeleteView):
    """Base de las pantallas de eliminar (solo para horarios y días no disponibles)."""

    template_name = "citas/panel/confirmar_eliminar.html"
    success_message = ""

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        messages.success(self.request, self.success_message)
        return respuesta

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["volver_url"] = self.success_url
        return contexto
    
class CambiarEstadoView(SoloAdminMixin, View):
    """Activa o desactiva (no se borra, para no perder el historial)."""

    http_method_names = ["post"]
    model = None
    success_url = None
    nombre = ""

    def validar(self, objeto, nuevo_estado):
        """Devuelve un texto de error, o None si se puede cambiar."""
        return None

    def post(self, request, pk):
        objeto = get_object_or_404(self.model, pk=pk)
        activo = self.model.Estado.ACTIVO
        nuevo = self.model.Estado.INACTIVO if objeto.estado == activo else activo
        error = self.validar(objeto, nuevo)
        if error:
            messages.error(request, error)
        else:
            objeto.estado = nuevo
            objeto.save(update_fields=["estado"])
            messages.success(request, f"{self.nombre} «{objeto}»: ahora está {nuevo.label.lower()}.")
        return redirect(self.success_url)


# ================================================================================================= categorias


class CategoriaListView(SoloAdminMixin, ListView):
    template_name = "citas/panel/categorias.html"
    context_object_name = "categorias"

    def get_queryset(self):
        return CategoriaServicio.objects.annotate(
            total_activos=Count("servicios", filter=Q(servicios__estado="ACTIVO"))
        )


class CategoriaCreateView(PanelFormularioMixin, CreateView):
    model = CategoriaServicio
    form_class = CategoriaServicioForm
    success_url = reverse_lazy("citas:categoria_lista")
    success_message = "Categoría creada."
    titulo = "Nueva categoría"


class CategoriaUpdateView(PanelFormularioMixin, UpdateView):
    model = CategoriaServicio
    form_class = CategoriaServicioForm
    success_url = reverse_lazy("citas:categoria_lista")
    success_message = "Categoría actualizada."
    titulo = "Editar categoría"

    def form_valid(self, form):
        # No se puede dejar inactiva una categoría que todavía tiene servicios activos
        categoria = self.get_object()
        if (
            form.cleaned_data["estado"] == CategoriaServicio.Estado.INACTIVO
            and categoria.servicios.filter(estado=Servicio.Estado.ACTIVO).exists()
        ):
            form.add_error("estado", "Primero desactiva los servicios activos de esta categoría.")
            return self.form_invalid(form)
        return super().form_valid(form)


class CategoriaEstadoView(CambiarEstadoView):
    model = CategoriaServicio
    success_url = reverse_lazy("citas:categoria_lista")
    nombre = "Categoría"

    def validar(self, objeto, nuevo_estado):
        if (
            nuevo_estado == CategoriaServicio.Estado.INACTIVO
            and objeto.servicios.filter(estado=Servicio.Estado.ACTIVO).exists()
        ):
            return "Primero desactiva los servicios activos de esta categoría."
        return None


#========================================================================================== servivicios

class ServicioListView(SoloAdminMixin, QuerystringMixin, ListView):
    template_name = "citas/panel/servicios.html"
    context_object_name = "servicios"
    paginate_by = 20

    def get_queryset(self):
        servicios = Servicio.objects.select_related("categoria")
        filtros = self.request.GET
        texto = filtros.get("q", "").strip()
        if texto:
            servicios = servicios.filter(Q(nombre__icontains=texto) | Q(descripcion__icontains=texto))
        if filtros.get("categoria", "").isdigit():
            servicios = servicios.filter(categoria_id=filtros["categoria"])
        if filtros.get("estado") in Servicio.Estado.values:
            servicios = servicios.filter(estado=filtros["estado"])
        return servicios

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["categorias"] = CategoriaServicio.objects.all()
        return contexto


class ServicioCreateView(PanelFormularioMixin, CreateView):
    model = Servicio
    form_class = ServicioForm
    success_url = reverse_lazy("citas:servicio_lista")
    success_message = "Servicio creado."
    titulo = "Nuevo servicio"


class ServicioUpdateView(PanelFormularioMixin, UpdateView):
    model = Servicio
    form_class = ServicioForm
    success_url = reverse_lazy("citas:servicio_lista")
    success_message = "Servicio actualizado."
    titulo = "Editar servicio"


class ServicioEstadoView(CambiarEstadoView):
    model = Servicio
    success_url = reverse_lazy("citas:servicio_lista")
    nombre = "Servicio"

    def validar(self, objeto, nuevo_estado):
        if (
            nuevo_estado == Servicio.Estado.ACTIVO
            and objeto.categoria.estado != CategoriaServicio.Estado.ACTIVO
        ):
            return "Primero activa la categoría de este servicio."
        return None


# ======================================================================= Horarios de los veterinarios

class HorarioListView(SoloAdminMixin, ListView):
    template_name = "citas/panel/horarios.html"
    context_object_name = "horarios"

    def get_queryset(self):
        horarios = HorarioVeterinario.objects.select_related("veterinario").order_by(
            "veterinario_id", "dia_semana", "hora_inicio"
        )
        if self.request.GET.get("veterinario", "").isdigit():
            horarios = horarios.filter(veterinario_id=self.request.GET["veterinario"])
        return horarios

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["veterinarios"] = Usuario.objects.filter(rol="VETERINARIO", is_active=True)
        return contexto


class HorarioCreateView(PanelFormularioMixin, CreateView):
    model = HorarioVeterinario
    form_class = HorarioVeterinarioForm
    success_url = reverse_lazy("citas:horario_lista")
    success_message = "Horario guardado."
    titulo = "Nuevo horario de atención"


class HorarioUpdateView(PanelFormularioMixin, UpdateView):
    model = HorarioVeterinario
    form_class = HorarioVeterinarioForm
    success_url = reverse_lazy("citas:horario_lista")
    success_message = "Horario actualizado."
    titulo = "Editar horario de atención"


class HorarioDeleteView(PanelEliminarView):
    model = HorarioVeterinario
    success_url = reverse_lazy("citas:horario_lista")
    success_message = "Horario eliminado."



# ================================================================ días no disponibles

class DiaListView(SoloAdminMixin, ListView):
    template_name = "citas/panel/dias_no_disponibles.html"
    context_object_name = "dias"

    def get_queryset(self):
        return DiaNoDisponible.objects.select_related("veterinario")


class DiaFormularioMixin(PanelFormularioMixin):
    model = DiaNoDisponible
    form_class = DiaNoDisponibleForm
    success_url = reverse_lazy("citas:dia_lista")

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        self._avisar_citas_afectadas(self.object)
        return respuesta

    def _avisar_citas_afectadas(self, dia):
        """Si ya hay citas en esas fechas, se le avisa al administrador para que las atienda."""
        citas = Cita.objects.filter(
            fecha__range=(dia.fecha_inicio, dia.fecha_fin),
            estado__in=(Cita.Estado.PENDIENTE, Cita.Estado.CONFIRMADA),
        )
        if dia.veterinario_id:
            citas = citas.filter(veterinario_id=dia.veterinario_id)
        total = citas.count()
        if total:
            messages.warning(
                self.request,
                f"Ojo: ya hay {total} cita(s) en esas fechas. Revísalas en la lista de citas "
                "y reprográmalas o cancélalas.",
            )


class DiaCreateView(DiaFormularioMixin, CreateView):
    success_message = "Día no disponible registrado."
    titulo = "Registrar día no disponible"


class DiaUpdateView(DiaFormularioMixin, UpdateView):
    success_message = "Día no disponible actualizado."
    titulo = "Editar día no disponible"


class DiaDeleteView(PanelEliminarView):
    model = DiaNoDisponible
    success_url = reverse_lazy("citas:dia_lista")
    success_message = "Día no disponible eliminado."


# ================================================================ citas (administrador y veterinario)

class CitaListView(SoloPersonalMixin, QuerystringMixin, ListView):
    template_name = "citas/panel/citas.html"
    context_object_name = "citas"
    paginate_by = 20

    def get_queryset(self):
        citas = services.citas_visibles_para(self.request.user)
        filtros = self.request.GET

        texto = filtros.get("q", "").strip()
        if texto:
            citas = citas.filter(
                Q(mascota__nombre__icontains=texto)
                | Q(cliente__first_name__icontains=texto)
                | Q(cliente__last_name__icontains=texto)
                | Q(cliente__username__icontains=texto)
            )
        if _fecha(filtros.get("desde")):
            citas = citas.filter(fecha__gte=_fecha(filtros["desde"]))
        if _fecha(filtros.get("hasta")):
            citas = citas.filter(fecha__lte=_fecha(filtros["hasta"]))
        if filtros.get("estado") in Cita.Estado.values:
            citas = citas.filter(estado=filtros["estado"])
        if filtros.get("servicio", "").isdigit():
            citas = citas.filter(servicio_id=filtros["servicio"])
        if self.request.user.rol == "ADMIN" and filtros.get("veterinario", "").isdigit():
            citas = citas.filter(veterinario_id=filtros["veterinario"])
        return citas

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["estados"] = Cita.Estado.choices
        contexto["servicios"] = Servicio.objects.all()
        if self.request.user.rol == "ADMIN":
            contexto["veterinarios"] = Usuario.objects.filter(rol="VETERINARIO", is_active=True)
        return contexto


class CitaDetailView(SoloPersonalMixin, DetailView):
    template_name = "citas/panel/cita_detalle.html"
    context_object_name = "cita"

    def get_queryset(self):
        return services.citas_visibles_para(self.request.user)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        cita = self.object
        contexto["transiciones"] = [
            (estado, Cita.Estado(estado).label) for estado in Cita.CAMBIOS_PERMITIDOS[cita.estado]
        ]
        contexto["cambios"] = cita.cambios_estado.select_related("cambiado_por")
        return contexto


class CitaEstadoView(SoloPersonalMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        cita = get_object_or_404(services.citas_visibles_para(request.user), pk=pk)
        form = CambiarEstadoCitaForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Elige un estado válido.")
        else:
            datos = form.cleaned_data
            try:
                services.cambiar_estado(
                    cita,
                    datos["estado"],
                    request.user,
                    observaciones=datos["observaciones"].strip(),
                    motivo=datos["motivo"].strip(),
                )
            except services.ReglaDeCitaError as error:
                messages.error(request, str(error))
            else:
                messages.success(request, f"La cita ahora está {cita.get_estado_display().lower()}.")
        return redirect("citas:cita_detalle", pk=cita.pk)


class AgendaView(SoloPersonalMixin, TemplateView):
    """Agenda del día o de la semana. El veterinario ve la suya; el administrador, todas."""

    template_name = "citas/panel/agenda.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        usuario = self.request.user
        filtros = self.request.GET

        hoy = ahora_local().date()
        fecha = _fecha(filtros.get("fecha")) or hoy
        semana = filtros.get("vista") == "semana"
        if semana:
            desde = fecha - timedelta(days=fecha.weekday())
            hasta = desde + timedelta(days=6)
            paso = 7
        else:
            desde = hasta = fecha
            paso = 1

        citas = (
            services.citas_visibles_para(usuario)
            .filter(fecha__range=(desde, hasta))
            .exclude(estado=Cita.Estado.CANCELADA)
        )
        if usuario.rol == "ADMIN" and filtros.get("veterinario", "").isdigit():
            citas = citas.filter(veterinario_id=filtros["veterinario"])

        por_dia = {}
        for cita in citas:
            por_dia.setdefault(cita.fecha, []).append(cita)
        dias = [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]

        contexto.update(
            grupos=[(dia, por_dia.get(dia, [])) for dia in dias],
            fecha=fecha,
            hoy=hoy,
            semana=semana,
            anterior=fecha - timedelta(days=paso),
            siguiente=fecha + timedelta(days=paso),
        )
        if usuario.rol == "ADMIN":
            contexto["veterinarios"] = Usuario.objects.filter(rol="VETERINARIO", is_active=True)
        return contexto


class ClienteListView(SoloPersonalMixin, QuerystringMixin, ListView):
    """Primer paso para agendar por un cliente: buscarlo."""

    template_name = "citas/panel/clientes.html"
    context_object_name = "clientes"
    paginate_by = 15

    def get_queryset(self):
        clientes = Usuario.objects.filter(rol="CLIENTE", is_active=True).order_by(
            "first_name", "last_name", "username"
        )
        texto = self.request.GET.get("q", "").strip()
        if texto:
            clientes = clientes.filter(
                Q(first_name__icontains=texto)
                | Q(last_name__icontains=texto)
                | Q(username__icontains=texto)
                | Q(Number_Document__icontains=texto)
            )
        return clientes
    
    