from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from shop.forms import CustomLoginForm

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('shop.urls')),
    
    # Authentification
    path('login/', auth_views.LoginView.as_view(
        template_name='shop/login.html',
        authentication_form=CustomLoginForm,
        redirect_authenticated_user=True
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(
        template_name='shop/logout.html'
    ), name='logout'),
    
    # Changement de mot de passe
    path('password_change/', auth_views.PasswordChangeView.as_view(
        template_name='shop/password_change.html',
        success_url='/password_change_done/'
    ), name='password_change'),
    path('password_change_done/', auth_views.PasswordChangeDoneView.as_view(
        template_name='shop/password_change_done.html'
    ), name='password_change_done'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)