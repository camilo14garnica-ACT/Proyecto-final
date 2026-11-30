from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from .forms import ProveedorForm
from .models import Proveedor


def es_admin(usuario):
    return usuario.is_superuser or usuario.rol == 'ADMIN'


class AdminRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    login_url = reverse_lazy('login')

    def test_func(self):
        return es_admin(self.request.user)

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, 'Solo los administradores pueden gestionar proveedores.')
        return redirect('inicio')


# ─── LISTAR Y BUSCAR ───────────────────────────────────────────────────────────

class ListaProveedoresView(AdminRequeridoMixin, ListView):
    model = Proveedor
    template_name = 'provedores/lista_provedores.html'
    context_object_name = 'proveedores'
    paginate_by = 15

    def get_queryset(self):
        qs = Proveedor.objects.all()

        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(nombre__icontains=q) |
                Q(numero_documento__icontains=q) |
                Q(ciudad__icontains=q) |
                Q(categoria__icontains=q)
            )

        estado = self.request.GET.get('estado', '')
        if estado in ('ACTIVO', 'INACTIVO'):
            qs = qs.filter(estado=estado)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Gestión de Proveedores'
        context['q'] = self.request.GET.get('q', '')
        context['estado_filtro'] = self.request.GET.get('estado', '')
        return context


# ─── CREAR ─────────────────────────────────────────────────────────────────────

class CrearProveedorView(AdminRequeridoMixin, CreateView):
    model = Proveedor
    form_class = ProveedorForm
    template_name = 'provedores/proveedor_form.html'
    success_url = reverse_lazy('lista_provedores')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Registrar proveedor'
        context['accion'] = 'Registrar'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Proveedor registrado correctamente.')
        return super().form_valid(form)


# ─── EDITAR ─────────────────────────────────────────────────────────────────────

class EditarProveedorView(AdminRequeridoMixin, UpdateView):
    model = Proveedor
    form_class = ProveedorForm
    template_name = 'provedores/proveedor_form.html'
    success_url = reverse_lazy('lista_provedores')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = f'Editar proveedor: {self.object.nombre}'
        context['accion'] = 'Guardar cambios'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Proveedor actualizado correctamente.')
        return super().form_valid(form)


# ─── DESACTIVAR / REACTIVAR ────────────────────────────────────────────────────

@login_required
@require_POST
def toggle_estado_proveedor(request, pk):
    if not es_admin(request.user):
        messages.error(request, 'No tienes permisos para realizar esta acción.')
        return redirect('inicio')

    proveedor = get_object_or_404(Proveedor, pk=pk)
    if proveedor.estado == 'ACTIVO':
        proveedor.estado = 'INACTIVO'
        messages.warning(request, f'Proveedor "{proveedor.nombre}" desactivado.')
    else:
        proveedor.estado = 'ACTIVO'
        messages.success(request, f'Proveedor "{proveedor.nombre}" reactivado.')

    proveedor.save(update_fields=['estado', 'fecha_actualizacion'])
    return redirect('lista_provedores')
