from .models import Cart

def cart_total(request):
    """Context processor pour ajouter le total du panier à tous les templates"""
    cart_total_items = 0
    
    if request.user.is_authenticated:
        try:
            cart = Cart.objects.get(user=request.user)
            cart_total_items = cart.get_total_items()
        except Cart.DoesNotExist:
            pass
    else:
        session_id = request.session.session_key
        if session_id:
            try:
                cart = Cart.objects.get(session_id=session_id)
                cart_total_items = cart.get_total_items()
            except Cart.DoesNotExist:
                pass
    
    return {
        'cart_total_items': cart_total_items,
    }