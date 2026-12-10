import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from products.models import Product


class Wilaya(models.Model):
    """Les 58 wilayas avec leurs tarifs de livraison (modifiables dans l'administration)."""

    code           = models.PositiveSmallIntegerField(primary_key=True)
    name           = models.CharField(max_length=60)
    name_ar        = models.CharField(max_length=60, blank=True)
    standard_price = models.DecimalField(max_digits=8, decimal_places=2, default=600)
    express_price  = models.DecimalField(max_digits=8, decimal_places=2, default=900)
    relay_price    = models.DecimalField(max_digits=8, decimal_places=2, default=400)
    delay_days     = models.CharField("Délai indicatif", max_length=20, default="2-4 jours")
    is_active      = models.BooleanField("Livrée", default=True)

    class Meta:
        ordering = ['code']
        verbose_name = 'Wilaya'

    def __str__(self):
        return f"{self.code:02d} - {self.name}"

    def price_for(self, method):
        return {
            'standard': self.standard_price,
            'express': self.express_price,
            'relay': self.relay_price,
        }.get(method, self.standard_price)


class Coupon(models.Model):
    TYPE_CHOICES = [('percent', 'Pourcentage'), ('fixed', 'Montant fixe')]

    code         = models.CharField(max_length=30, unique=True)
    type         = models.CharField(max_length=10, choices=TYPE_CHOICES, default='percent')
    value        = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    min_amount   = models.DecimalField("Montant minimum", max_digits=10, decimal_places=2, default=0)
    max_uses     = models.PositiveIntegerField("Utilisations max", null=True, blank=True)
    used_count   = models.PositiveIntegerField("Utilisations", default=0)
    valid_from   = models.DateTimeField(null=True, blank=True)
    valid_to     = models.DateTimeField(null=True, blank=True)
    is_active    = models.BooleanField(default=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Code promo'

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def validate(self, subtotal):
        """Retourne un message d'erreur, ou None si le code est utilisable."""
        now = timezone.now()
        if not self.is_active:
            return "Ce code promo n'est plus actif."
        if self.valid_from and now < self.valid_from:
            return "Ce code promo n'est pas encore valable."
        if self.valid_to and now > self.valid_to:
            return "Ce code promo a expiré."
        if self.max_uses is not None and self.used_count >= self.max_uses:
            return "Ce code promo a atteint son nombre maximal d'utilisations."
        if subtotal < self.min_amount:
            return f"Ce code nécessite un minimum d'achat de {self.min_amount:,.0f} DA."
        return None

    def discount_for(self, subtotal):
        if self.type == 'percent':
            remise = subtotal * min(self.value, Decimal(100)) / Decimal(100)
        else:
            remise = self.value
        return min(remise, subtotal).quantize(Decimal('0.01'))


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending',   'En attente'),
        ('confirmed', 'Confirmée'),
        ('shipped',   'Expédiée'),
        ('delivered', 'Livrée'),
        ('cancelled', 'Annulée'),
    ]
    # Transitions autorisées entre statuts
    TRANSITIONS = {
        'pending':   ['confirmed', 'cancelled'],
        'confirmed': ['shipped', 'cancelled'],
        'shipped':   ['delivered', 'cancelled'],
        'delivered': [],
        'cancelled': [],
    }

    PAYMENT_CHOICES = [
        ('cod',      'Paiement à la livraison'),
        ('card',     'Carte CIB / Edahabia'),
        ('virement', 'Virement bancaire'),
    ]
    PAYMENT_STATUS_CHOICES = [
        ('unpaid',   'Non payée'),
        ('paid',     'Payée'),
        ('failed',   'Échec du paiement'),
        ('refunded', 'Remboursée'),
    ]
    DELIVERY_CHOICES = [
        ('standard', 'Livraison à domicile'),
        ('express',  'Livraison express'),
        ('relay',    'Point relais / bureau'),
    ]

    user              = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='orders')
    order_number      = models.CharField(max_length=20, unique=True)
    status            = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # Adresse de livraison (copie au moment de la commande)
    shipping_name     = models.CharField(max_length=200)
    shipping_address  = models.TextField()
    shipping_city     = models.CharField(max_length=100)
    shipping_wilaya   = models.CharField(max_length=100)
    shipping_phone    = models.CharField(max_length=20)
    wilaya            = models.ForeignKey(Wilaya, on_delete=models.SET_NULL, null=True, blank=True)

    # Livraison & paiement
    delivery_method   = models.CharField(max_length=20, choices=DELIVERY_CHOICES, default='standard')
    delivery_price    = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    payment_method    = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='cod')
    payment_status    = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='unpaid')
    payment_reference = models.CharField(max_length=100, blank=True)
    payment_url       = models.URLField(max_length=500, blank=True)

    # Totaux
    subtotal          = models.DecimalField(max_digits=10, decimal_places=2)
    coupon            = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')
    discount          = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total             = models.DecimalField(max_digits=10, decimal_places=2)

    tracking_number   = models.CharField("Numéro de suivi", max_length=100, blank=True)
    notes             = models.TextField(blank=True)
    stock_restored    = models.BooleanField(default=False, editable=False)
    created_at        = models.DateTimeField(auto_now_add=True)
    updated_at        = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Commande'
        verbose_name_plural = 'Commandes'
        ordering            = ['-created_at']

    def __str__(self):
        return f"Commande {self.order_number}"

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = f"CMD-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def can_transition_to(self, status):
        return status in self.TRANSITIONS.get(self.status, [])

    @property
    def can_be_cancelled_by_client(self):
        return self.status in ('pending', 'confirmed') and self.payment_status != 'paid'


class OrderItem(models.Model):
    order    = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product  = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    variant  = models.ForeignKey('products.ProductVariant', on_delete=models.SET_NULL, null=True, blank=True)

    # Copie des données produit au moment de la commande
    product_name  = models.CharField(max_length=200)
    product_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity      = models.PositiveIntegerField(default=1)
    size          = models.CharField(max_length=10, blank=True)
    color         = models.CharField(max_length=50, blank=True)

    class Meta:
        verbose_name        = 'Article de commande'
        verbose_name_plural = 'Articles de commande'

    def __str__(self):
        return f"{self.quantity}x {self.product_name}"

    @property
    def total_price(self):
        return self.product_price * self.quantity


class OrderStatusHistory(models.Model):
    order      = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='history')
    status     = models.CharField(max_length=20, choices=Order.STATUS_CHOICES)
    note       = models.CharField(max_length=255, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        verbose_name = 'Historique de statut'

    def __str__(self):
        return f"{self.order.order_number} → {self.status}"
