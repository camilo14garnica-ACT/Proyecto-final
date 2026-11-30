from django import forms
from .models import Proveedor


class ProveedorForm(forms.ModelForm):
    class Meta:
        model = Proveedor
        fields = [
            'nombre', 'tipo_documento', 'numero_documento',
            'telefono', 'email', 'direccion', 'ciudad',
            'categoria', 'observaciones', 'estado',
        ]
        labels = {
            'nombre': 'Razón social / Nombre',
            'tipo_documento': 'Tipo de documento',
            'numero_documento': 'Número de documento',
            'telefono': 'Teléfono',
            'email': 'Correo electrónico',
            'direccion': 'Dirección',
            'ciudad': 'Ciudad',
            'categoria': 'Categoría',
            'observaciones': 'Observaciones',
            'estado': 'Estado',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej. Laboratorios Vida S.A.S.',
            }),
            'tipo_documento': forms.Select(attrs={'class': 'form-select'}),
            'numero_documento': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej. 900123456-1',
            }),
            'telefono': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej. 3101234567',
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'proveedor@correo.com',
            }),
            'direccion': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Calle 10 # 5-20',
            }),
            'ciudad': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej. Sogamoso',
            }),
            'categoria': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej. Medicamentos, Alimentos',
            }),
            'observaciones': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Información adicional del proveedor...',
            }),
            'estado': forms.Select(attrs={'class': 'form-select'}),
        }
        error_messages = {
            'nombre': {'required': 'El nombre o razón social es obligatorio.'},
            'tipo_documento': {'required': 'Selecciona el tipo de documento.'},
            'numero_documento': {
                'required': 'El número de documento es obligatorio.',
                'unique': 'Ya existe un proveedor con ese número de documento.',
            },
        }

    def clean_nombre(self):
        return self.cleaned_data['nombre'].strip()

    def clean_numero_documento(self):
        return self.cleaned_data['numero_documento'].strip()
