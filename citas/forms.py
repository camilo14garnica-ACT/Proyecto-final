from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q

from mascotas.models import Mascota

from .models import CategoriaServicio, Cita, DiaNoDisponible, HorarioVeterinario, Servicio

Usuario = get_user_model()


class BootstrapMixin:
    """Le pone el estilo de Bootstrap 5 a todos los campos del formulario."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            widget = campo.widget
            if isinstance(widget, forms.HiddenInput):
                continue
            if isinstance(widget, forms.CheckboxInput):
                clase = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                clase = "form-select"
            else:
                clase = "form-control"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {clase}".strip()


# ---------------------------------------------------------------- panel del administrador

class CategoriaServicioForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = CategoriaServicio
        fields = ["nombre", "descripcion", "estado"]


class ServicioForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Servicio
        fields = ["nombre", "descripcion", "categoria", "precio", "bloques", "estado"]
        labels = {"bloques": "Bloques de 30 minutos (1 = 30 min, 2 = 1 hora...)"}
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "precio": forms.NumberInput(attrs={"min": 0, "step": "100"}),
            "bloques": forms.NumberInput(attrs={"min": 1, "max": 16}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo categorías activas (más la que ya tiene el servicio, si se está editando)
        filtro = Q(estado=CategoriaServicio.Estado.ACTIVO)
        if self.instance.pk:
            filtro |= Q(pk=self.instance.categoria_id)
        self.fields["categoria"].queryset = CategoriaServicio.objects.filter(filtro)


class HorarioVeterinarioForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = HorarioVeterinario
        fields = ["veterinario", "dia_semana", "hora_inicio", "hora_fin", "activo"]
        widgets = {
            "hora_inicio": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
            "hora_fin": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["veterinario"].queryset = Usuario.objects.filter(rol="VETERINARIO", is_active=True)


class DiaNoDisponibleForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = DiaNoDisponible
        fields = ["veterinario", "fecha_inicio", "fecha_fin", "motivo"]
        widgets = {
            "fecha_inicio": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "fecha_fin": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["veterinario"].queryset = Usuario.objects.filter(rol="VETERINARIO", is_active=True)
        self.fields["veterinario"].empty_label = "Toda la veterinaria"
        self.fields["veterinario"].label = "Veterinario"


class CambiarEstadoCitaForm(BootstrapMixin, forms.Form):
    """Lo usa el personal para cambiar el estado de una cita."""

    estado = forms.ChoiceField(choices=Cita.Estado.choices)
    observaciones = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 3}), label="Observaciones"
    )
    motivo = forms.CharField(required=False, max_length=200, label="Motivo (si la cancelas)")


# ---------------------------------------------------------------- agendar (cliente y personal)

class AgendarCitaForm(forms.Form):
    """La fecha y la hora se eligen en el calendario de la página.

    Lo usa el cliente para sí mismo y el personal para agendar por un cliente.
    """

    servicio = forms.ModelChoiceField(
        queryset=Servicio.objects.filter(estado="ACTIVO", categoria__estado="ACTIVO"),
        empty_label="Elige un servicio",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    mascota = forms.ModelChoiceField(
        queryset=Mascota.objects.none(),
        empty_label="Elige la mascota",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    fecha = forms.DateField(widget=forms.HiddenInput)
    hora = forms.TimeField(input_formats=["%H:%M"], widget=forms.HiddenInput)

    def __init__(self, *args, cliente, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo las mascotas activas del cliente
        self.fields["mascota"].queryset = Mascota.objects.filter(Cliente=cliente, estado="ACTIVO")
