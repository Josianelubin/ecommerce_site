from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils.text import slugify
from django.db.models.signals import post_save
from django.dispatch import receiver  # ← IMPORTANT : Cette ligne était manquante

class Category(models.Model):
    """Catégorie de produits"""
    name = models.CharField(max_length=200, verbose_name="Nom")
    slug = models.SlugField(unique=True, verbose_name="URL")
    image = models.ImageField(upload_to='categories/', blank=True, null=True, verbose_name="Image")
    description = models.TextField(blank=True, verbose_name="Description")
    
    class Meta:
        verbose_name = "Catégorie"
        verbose_name_plural = "Catégories"
        ordering = ['name']
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        return reverse('shop:product_list_by_category', args=[self.slug])

class Product(models.Model):
    """Modèle de produit"""
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products', verbose_name="Catégorie")
    name = models.CharField(max_length=200, verbose_name="Nom du produit")
    slug = models.SlugField(unique=True, verbose_name="URL")
    image = models.ImageField(upload_to='products/', verbose_name="Image")
    description = models.TextField(verbose_name="Description")
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Prix (Gdes)")
    stock = models.IntegerField(default=0, verbose_name="Stock")
    available = models.BooleanField(default=True, verbose_name="Disponible")
    created = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    updated = models.DateTimeField(auto_now=True, verbose_name="Dernière mise à jour")
    
    class Meta:
        verbose_name = "Produit"
        verbose_name_plural = "Produits"
        ordering = ['-created']
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        return reverse('shop:product_detail', args=[self.slug])

class Cart(models.Model):
    """Modèle pour le panier"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Utilisateur")
    session_id = models.CharField(max_length=255, null=True, blank=True, verbose_name="ID de session")
    created = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    updated = models.DateTimeField(auto_now=True, verbose_name="Dernière mise à jour")
    
    class Meta:
        verbose_name = "Panier"
        verbose_name_plural = "Paniers"
    
    def __str__(self):
        return f"Panier {self.id} - {self.user or self.session_id}"
    
    def get_total_price(self):
        """Calcule le prix total du panier"""
        return sum(item.get_total_price() for item in self.items.all())
    
    def get_total_items(self):
        """Retourne le nombre total d'articles dans le panier"""
        return sum(item.quantity for item in self.items.all())

class CartItem(models.Model):
    """Article dans le panier"""
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items', verbose_name="Panier")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="Produit")
    quantity = models.PositiveIntegerField(default=1, verbose_name="Quantité")
    
    class Meta:
        verbose_name = "Article du panier"
        verbose_name_plural = "Articles du panier"
        unique_together = [['cart', 'product']]
    
    def __str__(self):
        return f"{self.quantity} x {self.product.name}"
    
    def get_total_price(self):
        """Calcule le prix total pour cet article"""
        return self.product.price * self.quantity

class Order(models.Model):
    """Modèle pour les commandes"""
    STATUS_CHOICES = [
        ('pending', 'En attente de paiement'),
        ('paid', 'Paiement reçu'),
        ('processing', 'En traitement'),
        ('shipped', 'Expédié'),
        ('delivered', 'Livré'),
        ('cancelled', 'Annulé'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Utilisateur")
    session_id = models.CharField(max_length=255, null=True, blank=True, verbose_name="ID de session")
    first_name = models.CharField(max_length=100, verbose_name="Prénom")
    last_name = models.CharField(max_length=100, verbose_name="Nom")
    email = models.EmailField(verbose_name="Email")
    phone = models.CharField(max_length=20, verbose_name="Téléphone")
    address = models.TextField(verbose_name="Adresse de livraison")
    city = models.CharField(max_length=100, verbose_name="Ville")
    notes = models.TextField(blank=True, verbose_name="Notes de commande")
    
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Montant total")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Statut")
    
    moncash_transaction_id = models.CharField(max_length=255, blank=True, null=True, verbose_name="ID transaction MonCash")
    whatsapp_confirmed = models.BooleanField(default=False, verbose_name="Confirmé via WhatsApp")
    
    created = models.DateTimeField(auto_now_add=True, verbose_name="Date de commande")
    updated = models.DateTimeField(auto_now=True, verbose_name="Dernière mise à jour")
    
    class Meta:
        verbose_name = "Commande"
        verbose_name_plural = "Commandes"
        ordering = ['-created']
    
    def __str__(self):
        return f"Commande #{self.id} - {self.first_name} {self.last_name}"
    
    def get_whatsapp_message(self):
        """Génère le message WhatsApp pour la commande"""
        items_text = ""
        for item in self.items.all():
            items_text += f"- {item.quantity}x {item.product.name} - {item.price} Gdes\n"
        
        message = f"""🛍️ *NOUVELLE COMMANDE* 🛍️
                    
👤 *Client:* {self.first_name} {self.last_name}
📞 *Téléphone:* {self.phone}
📍 *Adresse:* {self.address}, {self.city}

📦 *PRODUITS COMMANDÉS:*
{items_text}
💰 *TOTAL: {self.total_amount} Gdes*

💳 *Paiement:* MonCash
📱 *MonCash:* +509 3168 2323
✅ *Statut:* En attente de confirmation

Merci de confirmer la réception du paiement pour traiter cette commande. 🙏"""
        
        return message

class OrderItem(models.Model):
    """Articles dans une commande"""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items', verbose_name="Commande")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="Produit")
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Prix unitaire")
    quantity = models.PositiveIntegerField(default=1, verbose_name="Quantité")
    
    class Meta:
        verbose_name = "Article de commande"
        verbose_name_plural = "Articles de commande"
    
    def __str__(self):
        return f"{self.quantity} x {self.product.name}"
    
    def get_total_price(self):
        return self.price * self.quantity

class Profile(models.Model):
    """Profil utilisateur étendu"""
    GENDER_CHOICES = [
        ('M', 'Masculin'),
        ('F', 'Féminin'),
        ('O', 'Autre'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True, verbose_name="Photo de profil")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Téléphone")
    birth_date = models.DateField(blank=True, null=True, verbose_name="Date de naissance")
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, blank=True, verbose_name="Genre")
    
    # Préférences
    email_notifications = models.BooleanField(default=True, verbose_name="Notifications email")
    whatsapp_notifications = models.BooleanField(default=False, verbose_name="Notifications WhatsApp")
    promo_notifications = models.BooleanField(default=True, verbose_name="Offres promotionnelles")
    newsletter = models.BooleanField(default=False, verbose_name="Newsletter")
    
    # Langue et région
    language = models.CharField(max_length=2, default='fr', verbose_name="Langue")
    currency = models.CharField(max_length=3, default='HTG', verbose_name="Devise")
    
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Profil"
        verbose_name_plural = "Profils"
    
    def __str__(self):
        return f"Profil de {self.user.username}"

class Address(models.Model):
    """Adresse de livraison/facturation"""
    ADDRESS_TYPE_CHOICES = [
        ('home', 'Domicile'),
        ('work', 'Bureau'),
        ('other', 'Autre'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    address_type = models.CharField(max_length=10, choices=ADDRESS_TYPE_CHOICES, default='home')
    is_default = models.BooleanField(default=False, verbose_name="Adresse par défaut")
    
    first_name = models.CharField(max_length=100, verbose_name="Prénom")
    last_name = models.CharField(max_length=100, verbose_name="Nom")
    phone = models.CharField(max_length=20, verbose_name="Téléphone")
    
    address_line1 = models.CharField(max_length=255, verbose_name="Adresse")
    address_line2 = models.CharField(max_length=255, blank=True, verbose_name="Complément d'adresse")
    city = models.CharField(max_length=100, verbose_name="Ville")
    postal_code = models.CharField(max_length=20, verbose_name="Code postal")
    country = models.CharField(max_length=100, default='Haïti', verbose_name="Pays")
    
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Adresse"
        verbose_name_plural = "Adresses"
        ordering = ['-is_default', '-created']
    
    def __str__(self):
        return f"{self.get_address_type_display()} - {self.address_line1[:30]}"
    
    def save(self, *args, **kwargs):
        if self.is_default:
            # S'assurer qu'une seule adresse par défaut par utilisateur
            Address.objects.filter(user=self.user, is_default=True).update(is_default=False)
        super().save(*args, **kwargs)


# Signaux pour créer automatiquement un profil lors de la création d'un utilisateur
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Crée automatiquement un profil lors de la création d'un utilisateur"""
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Sauvegarde le profil lors de la sauvegarde de l'utilisateur"""
    try:
        instance.profile.save()
    except Profile.DoesNotExist:
        # Si le profil n'existe pas (cas rare), le créer
        Profile.objects.create(user=instance)