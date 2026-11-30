# ============================================================
# MIXINS DE PERMISOS
# Un mixin es una pieza que se "pega" a una vista para darle
# una habilidad extra. Estos revisan QUIÉN puede entrar.
# ============================================================

# LoginRequiredMixin: si no ha iniciado sesión, lo manda al login.
# UserPassesTestMixin: ejecuta test_func(); si da False, muestra "Prohibido" (error 403).
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

class ClienteRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Solo deja entrar a usuarios con rol CLIENTE."""
    def test_func(self):
        # self.request.user = el usuario que inicio sesion
        return self.request.user.rol == 'CLIENTE'

class PersonalRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Solo deja entrar a ADMIN o VETERINARIO (lo usamos en el paso siguiente)"""
    
    def test_func(self):
        #'in' revisa si el rol eta dentro de esa tupla
        return self.request.user.rol in ('ADMIN', 'VETERINARIO')
    