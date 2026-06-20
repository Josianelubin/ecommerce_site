from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate, update_session_auth_hash
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.contrib.auth.models import User
from django.db.models import Q
import json
import urllib.parse
from datetime import datetime

from .models import Category, Product, Cart, CartItem, Order, OrderItem, Profile, Address
from .forms import (
    UserRegistrationForm, OrderForm, ProfileUpdateForm, 
    AddressForm, CustomPasswordChangeForm, ContactForm,
    ProductSearchForm
)

# ==================== PAGES PRINCIPALES ====================

def home(request):
    """Page d'accueil"""
    categories = Category.objects.all()
    featured_products = Product.objects.filter(available=True)[:8]
    context = {
        'categories': categories,
        'featured_products': featured_products,
    }
    return render(request, 'shop/home.html', context)


def about(request):
    """Page À propos"""
    return render(request, 'shop/about.html')


def contact(request):
    """Page de contact"""
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            # Ici vous pouvez ajouter l'envoi d'email
            # Par exemple : send_mail(...)
            messages.success(request, 'Votre message a été envoyé avec succès ! Nous vous répondrons dans les plus brefs délais.')
            return redirect('shop:contact')
    else:
        form = ContactForm()
    
    return render(request, 'shop/contact.html', {'form': form})


# ==================== PRODUITS ====================

def product_list(request, category_slug=None):
    """Liste des produits avec recherche et filtres"""
    category = None
    categories = Category.objects.all()
    products = Product.objects.filter(available=True)
    
    # Formulaire de recherche
    form = ProductSearchForm(request.GET)
    
    if form.is_valid():
        query = form.cleaned_data.get('query')
        category_filter = form.cleaned_data.get('category')
        min_price = form.cleaned_data.get('min_price')
        max_price = form.cleaned_data.get('max_price')
        sort_by = form.cleaned_data.get('sort_by')
        
        # Recherche par mot-clé
        if query:
            products = products.filter(
                Q(name__icontains=query) | 
                Q(description__icontains=query)
            )
        
        # Filtre par catégorie
        if category_filter:
            products = products.filter(category=category_filter)
        
        # Filtre par prix
        if min_price:
            products = products.filter(price__gte=min_price)
        if max_price:
            products = products.filter(price__lte=max_price)
        
        # Tri
        if sort_by:
            products = products.order_by(sort_by)
    
    # Filtre par slug de catégorie (pour les liens directs)
    if category_slug and not form.cleaned_data.get('category'):
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=category)
    
    # Pagination
    paginator = Paginator(products, 12)  # 12 produits par page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'category': category,
        'categories': categories,
        'products': page_obj,
        'form': form,
    }
    return render(request, 'shop/product_list.html', context)


def product_detail(request, slug):
    """Détail d'un produit"""
    product = get_object_or_404(Product, slug=slug, available=True)
    related_products = Product.objects.filter(
        category=product.category, 
        available=True
    ).exclude(id=product.id)[:4]
    
    context = {
        'product': product,
        'related_products': related_products,
    }
    return render(request, 'shop/product_detail.html', context)


# ==================== PANIER ====================

def get_or_create_cart(request):
    """Récupère ou crée un panier pour l'utilisateur actuel"""
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        session_id = request.session.session_key
        if not session_id:
            request.session.create()
            session_id = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_id=session_id)
    return cart


def cart_detail(request):
    """Vue du panier"""
    cart = get_or_create_cart(request)
    context = {
        'cart': cart,
    }
    return render(request, 'shop/cart.html', context)


@require_POST
def cart_add(request, product_id):
    """Ajoute un produit au panier"""
    product = get_object_or_404(Product, id=product_id, available=True)
    cart = get_or_create_cart(request)
    
    quantity = int(request.POST.get('quantity', 1))
    
    # Vérifier le stock
    if quantity > product.stock:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'error': f'Stock insuffisant. Il ne reste que {product.stock} articles.'
            })
        messages.error(request, f'Stock insuffisant. Il ne reste que {product.stock} articles.')
        return redirect('shop:cart_detail')
    
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={'quantity': quantity}
    )
    
    if not created:
        if cart_item.quantity + quantity > product.stock:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'error': f'Stock insuffisant. Vous avez déjà {cart_item.quantity} articles dans votre panier.'
                })
            messages.error(request, f'Stock insuffisant. Vous avez déjà {cart_item.quantity} articles dans votre panier.')
            return redirect('shop:cart_detail')
        cart_item.quantity += quantity
        cart_item.save()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'cart_total': cart.get_total_items(),
            'cart_total_price': str(cart.get_total_price()),
        })
    
    messages.success(request, f'{product.name} a été ajouté à votre panier.')
    return redirect('shop:cart_detail')


@require_POST
def cart_update(request, item_id):
    """Met à jour la quantité d'un article"""
    cart_item = get_object_or_404(CartItem, id=item_id)
    
    # Vérifier que l'article appartient au panier de l'utilisateur
    cart = get_or_create_cart(request)
    if cart_item.cart != cart:
        return JsonResponse({'error': 'Accès non autorisé'}, status=403)
    
    quantity = int(request.POST.get('quantity', 1))
    
    # Vérifier le stock
    if quantity > cart_item.product.stock:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'error': f'Stock insuffisant. Il ne reste que {cart_item.product.stock} articles.'
            })
        messages.error(request, f'Stock insuffisant. Il ne reste que {cart_item.product.stock} articles.')
        return redirect('shop:cart_detail')
    
    if quantity > 0:
        cart_item.quantity = quantity
        cart_item.save()
    else:
        cart_item.delete()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'item_total': str(cart_item.get_total_price()),
            'cart_total': str(cart.get_total_price()),
            'cart_total_items': cart.get_total_items(),
        })
    
    return redirect('shop:cart_detail')


@require_POST
def cart_remove(request, item_id):
    """Supprime un article du panier"""
    cart_item = get_object_or_404(CartItem, id=item_id)
    
    # Vérifier que l'article appartient au panier de l'utilisateur
    cart = get_or_create_cart(request)
    if cart_item.cart != cart:
        return JsonResponse({'error': 'Accès non autorisé'}, status=403)
    
    cart_item.delete()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'cart_total': str(cart.get_total_price()),
            'cart_total_items': cart.get_total_items(),
        })
    
    messages.success(request, 'Article retiré du panier.')
    return redirect('shop:cart_detail')


# ==================== COMMANDES ====================

def checkout(request):
    """Page de paiement"""
    cart = get_or_create_cart(request)
    
    if cart.get_total_items() == 0:
        messages.warning(request, 'Votre panier est vide.')
        return redirect('shop:cart_detail')
    
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            # Créer la commande
            order = form.save(commit=False)
            order.total_amount = cart.get_total_price()
            
            if request.user.is_authenticated:
                order.user = request.user
            else:
                order.session_id = request.session.session_key
            
            order.save()
            
            # Transférer les articles du panier vers la commande
            for cart_item in cart.items.all():
                OrderItem.objects.create(
                    order=order,
                    product=cart_item.product,
                    price=cart_item.product.price,
                    quantity=cart_item.quantity
                )
                
                # Mettre à jour le stock
                product = cart_item.product
                product.stock -= cart_item.quantity
                product.save()
            
            # Vider le panier
            cart.items.all().delete()
            
            # Générer le lien WhatsApp
            message = order.get_whatsapp_message()
            encoded_message = urllib.parse.quote(message)
            whatsapp_url = f"https://wa.me/50931682323?text={encoded_message}"
            
            messages.success(request, 'Votre commande a été enregistrée. Veuillez effectuer le paiement et nous envoyer la confirmation via WhatsApp.')
            
            return render(request, 'shop/order_confirmation.html', {
                'order': order,
                'whatsapp_url': whatsapp_url,
            })
    else:
        # Pré-remplir le formulaire si l'utilisateur est connecté
        initial_data = {}
        if request.user.is_authenticated:
            initial_data = {
                'first_name': request.user.first_name,
                'last_name': request.user.last_name,
                'email': request.user.email,
                'phone': request.user.profile.phone if hasattr(request.user, 'profile') else '',
            }
        form = OrderForm(initial=initial_data)
    
    context = {
        'form': form,
        'cart': cart,
        'moncash_number': '+509 3168 2323',
        'moncash_name': 'Josiane Lubin',
    }
    return render(request, 'shop/checkout.html', context)


@login_required
def order_history(request):
    """Historique des commandes de l'utilisateur"""
    orders = Order.objects.filter(user=request.user).order_by('-created')
    
    # Pagination
    paginator = Paginator(orders, 10)  # 10 commandes par page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'shop/order_history.html', {'orders': page_obj})


# ==================== AUTHENTIFICATION ====================

def register(request):
    """Inscription utilisateur"""
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Inscription réussie ! Bienvenue !')
            return redirect('shop:home')
    else:
        form = UserRegistrationForm()
    
    return render(request, 'shop/register.html', {'form': form})


# ==================== PROFIL UTILISATEUR ====================

@login_required
def profile(request):
    """Page de profil utilisateur"""
    return render(request, 'shop/profile.html')


@login_required
@require_POST
def update_profile(request):
    """Mise à jour des informations du profil"""
    try:
        user = request.user
        profile = user.profile
        
        # Mettre à jour l'utilisateur
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.save()
        
        # Mettre à jour le profil
        profile.phone = request.POST.get('phone', '')
        
        birth_date = request.POST.get('birth_date')
        if birth_date:
            profile.birth_date = datetime.strptime(birth_date, '%Y-%m-%d').date()
        else:
            profile.birth_date = None
        
        profile.gender = request.POST.get('gender', '')
        profile.save()
        
        # Obtenir l'affichage du genre
        gender_display = ''
        if profile.gender:
            gender_display = dict(profile.GENDER_CHOICES).get(profile.gender, '')
        
        return JsonResponse({
            'success': True,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
            'phone': profile.phone,
            'birth_date': profile.birth_date.strftime('%d/%m/%Y') if profile.birth_date else '',
            'gender_display': gender_display,
            'full_name': f"{user.first_name} {user.last_name}".strip()
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_POST
def update_avatar(request):
    """Mise à jour de la photo de profil"""
    try:
        if 'avatar' in request.FILES:
            user = request.user
            # Supprimer l'ancien avatar s'il existe
            if user.profile.avatar:
                user.profile.avatar.delete()
            
            user.profile.avatar = request.FILES['avatar']
            user.profile.save()
            
            return JsonResponse({
                'success': True,
                'avatar_url': user.profile.avatar.url
            })
        return JsonResponse({'success': False, 'error': 'Aucune image fournie'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
def add_address(request):
    """Ajouter une nouvelle adresse"""
    if request.method == 'POST':
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            messages.success(request, 'Adresse ajoutée avec succès.')
            return redirect('shop:profile')
    else:
        form = AddressForm()
    
    return render(request, 'shop/add_address.html', {'form': form})


@login_required
def edit_address(request, address_id):
    """Modifier une adresse"""
    address = get_object_or_404(Address, id=address_id, user=request.user)
    
    if request.method == 'POST':
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, 'Adresse modifiée avec succès.')
            return redirect('shop:profile')
    else:
        form = AddressForm(instance=address)
    
    return render(request, 'shop/edit_address.html', {'form': form, 'address': address})


@login_required
@require_POST
def delete_address(request, address_id):
    """Supprimer une adresse"""
    try:
        address = get_object_or_404(Address, id=address_id, user=request.user)
        address.delete()
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        
        messages.success(request, 'Adresse supprimée avec succès.')
        return redirect('shop:profile')
    except Exception as e:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': str(e)})
        messages.error(request, 'Erreur lors de la suppression.')
        return redirect('shop:profile')


@login_required
@require_POST
def set_default_address(request, address_id):
    """Définir une adresse comme par défaut"""
    try:
        address = get_object_or_404(Address, id=address_id, user=request.user)
        
        # Enlever le statut par défaut des autres adresses
        Address.objects.filter(user=request.user, is_default=True).update(is_default=False)
        
        # Définir cette adresse comme par défaut
        address.is_default = True
        address.save()
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        
        messages.success(request, 'Adresse par défaut mise à jour.')
        return redirect('shop:profile')
    except Exception as e:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': str(e)})
        messages.error(request, 'Erreur lors de la mise à jour.')
        return redirect('shop:profile')


@login_required
@require_POST
def update_preferences(request):
    """Mettre à jour les préférences"""
    try:
        profile = request.user.profile
        
        profile.email_notifications = request.POST.get('email_notifications') == 'on'
        profile.whatsapp_notifications = request.POST.get('whatsapp_notifications') == 'on'
        profile.promo_notifications = request.POST.get('promo_notifications') == 'on'
        profile.newsletter = request.POST.get('newsletter') == 'on'
        profile.language = request.POST.get('language', 'fr')
        profile.currency = request.POST.get('currency', 'HTG')
        profile.save()
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        
        messages.success(request, 'Préférences mises à jour avec succès.')
        return redirect('shop:profile')
    except Exception as e:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': str(e)})
        messages.error(request, 'Erreur lors de la mise à jour.')
        return redirect('shop:profile')


@login_required
def change_password(request):
    """Changer le mot de passe"""
    if request.method == 'POST':
        form = CustomPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Votre mot de passe a été modifié avec succès.')
            return redirect('shop:profile')
    else:
        form = CustomPasswordChangeForm(request.user)
    
    return render(request, 'shop/change_password.html', {'form': form})


@login_required
@require_POST
def logout_all_devices(request):
    """Déconnecter tous les autres appareils"""
    try:
        import secrets
        
        # Changer le mot de passe pour déconnecter toutes les sessions
        new_password = secrets.token_urlsafe(32)
        request.user.set_password(new_password)
        request.user.save()
        
        # Garder la session actuelle
        update_session_auth_hash(request, request.user)
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        
        messages.success(request, 'Tous les autres appareils ont été déconnectés.')
        return redirect('shop:profile')
    except Exception as e:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': str(e)})
        messages.error(request, 'Erreur lors de la déconnexion.')
        return redirect('shop:profile')


# ==================== API ENDPOINTS (AJAX) ====================

@require_POST
def api_cart_add(request, product_id):
    """API pour ajouter au panier (AJAX)"""
    try:
        product = get_object_or_404(Product, id=product_id, available=True)
        cart = get_or_create_cart(request)
        
        data = json.loads(request.body)
        quantity = int(data.get('quantity', 1))
        
        if quantity > product.stock:
            return JsonResponse({
                'success': False,
                'error': f'Stock insuffisant. Il ne reste que {product.stock} articles.'
            })
        
        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            defaults={'quantity': quantity}
        )
        
        if not created:
            if cart_item.quantity + quantity > product.stock:
                return JsonResponse({
                    'success': False,
                    'error': f'Stock insuffisant. Vous avez déjà {cart_item.quantity} articles dans votre panier.'
                })
            cart_item.quantity += quantity
            cart_item.save()
        
        return JsonResponse({
            'success': True,
            'cart_total': cart.get_total_items(),
            'cart_total_price': str(cart.get_total_price()),
            'message': f'{product.name} a été ajouté au panier.'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@require_POST
def api_cart_update(request, item_id):
    """API pour mettre à jour la quantité (AJAX)"""
    try:
        cart_item = get_object_or_404(CartItem, id=item_id)
        cart = get_or_create_cart(request)
        
        if cart_item.cart != cart:
            return JsonResponse({'success': False, 'error': 'Accès non autorisé'}, status=403)
        
        data = json.loads(request.body)
        quantity = int(data.get('quantity', 1))
        
        if quantity > cart_item.product.stock:
            return JsonResponse({
                'success': False,
                'error': f'Stock insuffisant. Il ne reste que {cart_item.product.stock} articles.'
            })
        
        if quantity > 0:
            cart_item.quantity = quantity
            cart_item.save()
            item_total = cart_item.get_total_price()
        else:
            cart_item.delete()
            item_total = 0
        
        return JsonResponse({
            'success': True,
            'item_total': str(item_total),
            'cart_total': str(cart.get_total_price()),
            'cart_total_items': cart.get_total_items(),
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@require_POST
def api_cart_remove(request, item_id):
    """API pour supprimer du panier (AJAX)"""
    try:
        cart_item = get_object_or_404(CartItem, id=item_id)
        cart = get_or_create_cart(request)
        
        if cart_item.cart != cart:
            return JsonResponse({'success': False, 'error': 'Accès non autorisé'}, status=403)
        
        cart_item.delete()
        
        return JsonResponse({
            'success': True,
            'cart_total': str(cart.get_total_price()),
            'cart_total_items': cart.get_total_items(),
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})