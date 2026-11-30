from django.urls import path
from . import views

urlpatterns = [
    path('', views.ListaProveedoresView.as_view(), name='lista_provedores'),
    path('nuevo/', views.CrearProveedorView.as_view(), name='crear_proveedor'),
    path('editar/<int:pk>/', views.EditarProveedorView.as_view(), name='editar_proveedor'),
    path('toggle/<int:pk>/', views.toggle_estado_proveedor, name='toggle_proveedor'),
]
