from django.contrib import admin
from django.utils.html import format_html
from .models import Category, Product, Cart, CartItem, Order, OrderItem
from .models import Profile, Address

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'phone', 'birth_date', 'gender', 'created']
    list_filter = ['gender', 'created']
    search_fields = ['user__username', 'user__email', 'phone']
    readonly_fields = ['created', 'updated']

@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ['user', 'address_type', 'is_default', 'city', 'phone']
    list_filter = ['address_type', 'is_default', 'country']
    search_fields = ['user__username', 'address_line1', 'city', 'phone']

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'product_count']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name']
    
    def product_count(self, obj):
        return obj.products.count()
    product_count.short_description = "Nombre de produits"

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['image_tag', 'name', 'category', 'price', 'stock', 'available', 'created']
    list_filter = ['available', 'created', 'updated', 'category']
    list_editable = ['price', 'stock', 'available']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name', 'description']
    list_display_links = ['name']
    list_per_page = 20
    
    fieldsets = (
        ('Informations Générales', {
            'fields': ('category', 'name', 'slug', 'image')
        }),
        ('Description et Prix', {
            'fields': ('description', 'price', 'stock')
        }),
        ('Disponibilité', {
            'fields': ('available',)
        }),
    )
    
    def image_tag(self, obj):
        if obj.image:
            return format_html('<img src="{}" width="50" height="50" style="object-fit: cover;" />'.format(obj.image.url))
        return "Pas d'image"
    image_tag.short_description = 'Image'

class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    readonly_fields = ['product', 'quantity', 'get_total_price']
    
    def get_total_price(self, obj):
        return f"{obj.get_total_price()} Gdes"
    get_total_price.short_description = "Prix total"

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'session_id', 'get_total_items', 'get_total_price', 'created']
    list_filter = ['created']
    search_fields = ['user__username', 'session_id']
    inlines = [CartItemInline]
    readonly_fields = ['get_total_price']
    
    def get_total_items(self, obj):
        return obj.get_total_items()
    get_total_items.short_description = "Articles"
    
    def get_total_price(self, obj):
        return f"{obj.get_total_price()} Gdes"
    get_total_price.short_description = "Total"

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['product', 'price', 'quantity', 'get_total_price']
    
    def get_total_price(self, obj):
        return f"{obj.get_total_price()} Gdes"
    get_total_price.short_description = "Total"

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'first_name', 'last_name', 'phone', 'total_amount', 'status', 'created']
    list_filter = ['status', 'created', 'whatsapp_confirmed']
    search_fields = ['first_name', 'last_name', 'email', 'phone']
    list_editable = ['status']
    inlines = [OrderItemInline]
    readonly_fields = ['total_amount', 'created', 'get_whatsapp_link']
    
    fieldsets = (
        ('Client', {
            'fields': ('first_name', 'last_name', 'email', 'phone')
        }),
        ('Livraison', {
            'fields': ('address', 'city', 'notes')
        }),
        ('Paiement', {
            'fields': ('total_amount', 'moncash_transaction_id', 'whatsapp_confirmed')
        }),
        ('Statut', {
            'fields': ('status', 'get_whatsapp_link')
        }),
        ('Informations système', {
            'fields': ('user', 'session_id', 'created', 'updated'),
            'classes': ('collapse',)
        }),
    )
    
    def get_whatsapp_link(self, obj):
        if obj.id:
            message = obj.get_whatsapp_message()
            import urllib.parse
            encoded_message = urllib.parse.quote(message)
            url = f"https://wa.me/50931682323?text={encoded_message}"
            return format_html('<a href="{}" target="_blank">📱 Envoyer la confirmation WhatsApp</a>', url)
        return "Générer d'abord la commande"
    get_whatsapp_link.short_description = "Lien WhatsApp"

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'product', 'price', 'quantity', 'get_total_price']
    list_filter = ['order__status']
    search_fields = ['order__first_name', 'order__last_name', 'product__name']
    
    def get_total_price(self, obj):
        return f"{obj.get_total_price()} Gdes"
    get_total_price.short_description = "Total"