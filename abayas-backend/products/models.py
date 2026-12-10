from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count, Sum
from django.utils.text import slugify


def slug_unique(instance, valeur, champ="slug"):
    """Génère un slug unique : « abaya-noire », puis « abaya-noire-2 », etc."""
    base = slugify(valeur)[:45] or "produit"
    slug, n = base, 2
    Model = type(instance)
    while Model.objects.filter(**{champ: slug}).exclude(pk=instance.pk).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class Category(models.Model):
    name       = models.CharField(max_length=100, unique=True)
    name_ar    = models.CharField("Nom (arabe)", max_length=100, blank=True)
    slug       = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Catégorie'
        verbose_name_plural = 'Catégories'
        ordering            = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slug_unique(self, self.name)
        super().save(*args, **kwargs)


class Color(models.Model):
    name    = models.CharField(max_length=50, unique=True)
    name_ar = models.CharField("Nom (arabe)", max_length=50, blank=True)
    hex     = models.CharField(max_length=7, default='#000000')

    class Meta:
        ordering = ['name']
        verbose_name = 'Couleur'

    def __str__(self):
        return self.name


class Size(models.Model):
    name  = models.CharField(max_length=10, unique=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']
        verbose_name = 'Taille'

    def __str__(self):
        return self.name


class Product(models.Model):
    BADGE_CHOICES = [
        ('new',   'Nouveau'),
        ('promo', 'Promotion'),
        ('',      'Aucun'),
    ]

    name        = models.CharField(max_length=200)
    name_ar     = models.CharField("Nom (arabe)", max_length=200, blank=True)
    slug        = models.SlugField(unique=True, blank=True)
    description = models.TextField(blank=True)
    description_ar = models.TextField("Description (arabe)", blank=True)
    category    = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='products')
    price       = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    old_price   = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    stock       = models.PositiveIntegerField(
        default=0, help_text="Stock total. Calculé automatiquement si le produit a des variantes."
    )
    low_stock_threshold = models.PositiveIntegerField("Seuil d'alerte stock", default=3)
    sold        = models.PositiveIntegerField("Vendus", default=0)
    sizes       = models.ManyToManyField(Size,  blank=True)
    colors      = models.ManyToManyField(Color, blank=True)
    badge       = models.CharField(max_length=10, choices=BADGE_CHOICES, blank=True, default='')
    is_active   = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Produit'
        verbose_name_plural = 'Produits'
        ordering            = ['-created_at']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slug_unique(self, self.name)
        super().save(*args, **kwargs)

    @property
    def discount_percent(self):
        if self.old_price and self.old_price > self.price:
            return round(((self.old_price - self.price) / self.old_price) * 100)
        return None

    @property
    def is_low_stock(self):
        return self.stock <= self.low_stock_threshold

    def has_variants(self):
        return self.variants.exists()

    def sync_stock(self):
        """Recalcule le stock total à partir des variantes (si elles existent)."""
        if self.has_variants():
            total = self.variants.aggregate(t=Sum('stock'))['t'] or 0
            Product.objects.filter(pk=self.pk).update(stock=total)
            self.stock = total

    def rating_summary(self):
        data = self.reviews.filter(is_visible=True).aggregate(moyenne=Avg('rating'), nombre=Count('id'))
        return {
            'average': round(data['moyenne'], 1) if data['moyenne'] else None,
            'count': data['nombre'],
        }


class ProductVariant(models.Model):
    """Stock d'une combinaison taille / couleur d'un produit."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    size    = models.ForeignKey(Size, on_delete=models.CASCADE, null=True, blank=True)
    color   = models.ForeignKey(Color, on_delete=models.CASCADE, null=True, blank=True)
    stock   = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = 'Variante'
        constraints = [
            models.UniqueConstraint(fields=['product', 'size', 'color'], name='variante_unique'),
        ]
        ordering = ['size__order', 'color__name']

    def __str__(self):
        parts = [p for p in (self.size and self.size.name, self.color and self.color.name) if p]
        return f"{self.product.name} — {' / '.join(parts) or 'standard'}"


class ProductImage(models.Model):
    product    = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image      = models.ImageField(upload_to='products/')
    is_primary = models.BooleanField(default=False)
    order      = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_primary', 'order', 'id']

    def __str__(self):
        return f"Image de {self.product.name}"


class Review(models.Model):
    product    = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    rating     = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment    = models.TextField(blank=True, max_length=2000)
    verified_purchase = models.BooleanField("Achat vérifié", default=False)
    is_visible = models.BooleanField("Visible", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Avis'
        verbose_name_plural = 'Avis'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['product', 'user'], name='un_avis_par_client'),
        ]

    def __str__(self):
        return f"{self.rating}★ — {self.product.name}"


class Favorite(models.Model):
    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favorites')
    product    = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='favorited_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Favori'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['user', 'product'], name='favori_unique'),
        ]
