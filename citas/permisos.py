from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect

class RolRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Deja entrar solo a los roles de la lista `roles`.
    
        - Sin sesión: lo manda a iniciar sesión.
        - Con sesión pero rol equivocado: lo devuelve al inicio con un aviso.
        """
    roles = ()
    
    def test_func(self):
        return self.request.user.rol in self.roles
    
    def handle_no_permission(self):
        if self.request.user.is_aunthenticated:
            messages.warning(self.request, "No tienes permiso para entraar a esa seccion")
            return redirect("inicio")
        return super().handle_no_permission()
    
class SoloAdminMixin(RolRequeridoMixin):
     roles = ("ADMIN",)
     
class SoloPersonalMixin(RolRequeridoMixin):
    roles = ("ADMIN", "VETERINARIO")
    
class SoloClienteMixin(RolRequeridoMixin):
    roles = ("CLIENTE")
    
          
        
   