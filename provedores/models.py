from django.db import models
from django.core.validators import RegexValidator


class Proveedor(models.Model):

    ESTADOS = [('ACTIVO', 'Activo'), ('INACTIVO', 'Inactivo')]

    TIPO_DOCUMENTO_CHOICES = [
        ('NIT', 'NIT'),
        ('CC', 'Cédula de ciudadanía'),
        ('CE', 'Cédula de extranjería'),
        ('PA', 'Pasaporte'),
    ]

    # Datos de identificación
    nombre = models.CharField(max_length=150, verbose_name='Razón social / Nombre')
    tipo_documento = models.CharField(
        max_length=3,
        choices=TIPO_DOCUMENTO_CHOICES,
        default='NIT',
        verbose_name='Tipo de documento',
    )
    numero_documento = models.CharField(
        max_length=20,
        unique=True,
        verbose_name='Número de documento',
        error_messages={
            'unique': 'Ya existe un proveedor registrado con ese número de documento.',
        },
    )

    # Contacto
    telefono = models.CharField(
        max_length=20,
        blank=True,
        verbose_name='Teléfono',
        validators=[
            RegexValidator(
                regex=r'^\+?[\d\s\-]{7,20}$',
                message='Introduce un número de teléfono válido.',
            )
        ],
    )
    email = models.EmailField(blank=True, verbose_name='Correo electrónico')
    direccion = models.CharField(max_length=200, blank=True, verbose_name='Dirección')
    ciudad = models.CharField(max_length=100, blank=True, verbose_name='Ciudad')

    # Comercial
    categoria = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Categoría / Tipo de producto',
        help_text='Ej: Medicamentos, Alimentos, Equipos médicos',
    )
    observaciones = models.TextField(blank=True, verbose_name='Observaciones')

    # Control
    estado = models.CharField(max_length=10, choices=ESTADOS, default='ACTIVO', verbose_name='Estado')
    fecha_registro = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de registro')
    fecha_actualizacion = models.DateTimeField(auto_now=True, verbose_name='Última actualización')

    class Meta:
        verbose_name = 'Proveedor'
        verbose_name_plural = 'Proveedores'
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre} ({self.numero_documento})'

    @property
    def activo(self):
        return self.estado == 'ACTIVO'
