from django.urls import path
from . import views

app_name = 'shop'

urlpatterns = [
    # Pages principales
    path('', views.home, name='home'),
    path('produits/', views.product_list, name='product_list'),
    path('categorie/<slug:category_slug>/', views.product_list, name='product_list_by_category'),
    path('produit/<slug:slug>/', views.product_detail, name='product_detail'),
    
    # Panier
    path('panier/', views.cart_detail, name='cart_detail'),
    path('panier/ajouter/<int:product_id>/', views.cart_add, name='cart_add'),
    path('panier/modifier/<int:item_id>/', views.cart_update, name='cart_update'),
    path('panier/supprimer/<int:item_id>/', views.cart_remove, name='cart_remove'),
    
    # Paiement et commandes
    path('paiement/', views.checkout, name='checkout'),
    path('commandes/', views.order_history, name='order_history'),
    
    # Authentification
    path('inscription/', views.register, name='register'),
    
    # Profil utilisateur
    path('profil/', views.profile, name='profile'),
    path('profil/mise-a-jour/', views.update_profile, name='update_profile'),
    path('profil/avatar/', views.update_avatar, name='update_avatar'),
    path('profil/adresse/ajouter/', views.add_address, name='add_address'),
    path('adresse/<int:address_id>/default/', views.set_default_address, name='set_default_address'),
    path('adresse/<int:address_id>/supprimer/', views.delete_address, name='delete_address'),
    path('profil/preferences/', views.update_preferences, name='update_preferences'),
    path('deconnecter-tous/', views.logout_all_devices, name='logout_all_devices'),
    
    # Pages statiques
    path('a-propos/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
]