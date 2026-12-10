"""Règles métier des commandes : création, stock, changement de statut."""
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from rest_framework.exceptions import ValidationError

from products.models import Product, ProductVariant

from .emails import email_changement_statut, email_confirmation_commande
from .models import Coupon, Order, OrderItem, OrderStatusHistory, Wilaya


def _trouver_variante(product, size, color):
    """Retourne la variante (verrouillée) correspondant à la taille/couleur, ou None si le produit n'en a pas."""
    variantes = ProductVariant.objects.select_for_update().filter(product=product)
    if not variantes.exists():
        return None
    qs = variantes
    qs = qs.filter(size__name__iexact=size) if size else qs.filter(size__isnull=True)
    qs = qs.filter(color__name__iexact=color) if color else qs.filter(color__isnull=True)
    variante = qs.first()
    if variante is None:
        details = " / ".join(v for v in (size, color) if v) or "sans taille ni couleur"
        raise ValidationError({"items": [f"« {product.name} » n'est pas disponible en {details}."]})
    return variante


def _verifier_options(product, size, color):
    if size and product.sizes.exists() and not product.sizes.filter(name__iexact=size).exists():
        raise ValidationError({"items": [f"Taille « {size} » indisponible pour « {product.name} »."]})
    if color and product.colors.exists() and not product.colors.filter(name__iexact=color).exists():
        raise ValidationError({"items": [f"Couleur « {color} » indisponible pour « {product.name} »."]})


def calculer_livraison(wilaya_code, methode):
    wilaya = Wilaya.objects.filter(code=wilaya_code, is_active=True).first() if wilaya_code else None
    if wilaya is None:
        raise ValidationError({"wilaya": "Wilaya invalide ou non desservie."})
    return wilaya, wilaya.price_for(methode)


def appliquer_coupon(code, subtotal, verrouiller=False):
    if not code:
        return None, Decimal(0)
    qs = Coupon.objects.select_for_update() if verrouiller else Coupon.objects
    coupon = qs.filter(code__iexact=code.strip()).first()
    if coupon is None:
        raise ValidationError({"coupon_code": "Code promo inconnu."})
    erreur = coupon.validate(subtotal)
    if erreur:
        raise ValidationError({"coupon_code": erreur})
    return coupon, coupon.discount_for(subtotal)


@transaction.atomic
def creer_commande(user, data):
    """
    Crée une commande de façon atomique :
    - vérifie que chaque produit est actif et que le stock (par variante) suffit ;
    - décrémente le stock en le verrouillant (pas de survente en cas de commandes simultanées) ;
    - calcule livraison (selon la wilaya) et remise côté serveur.
    """
    items_data = data.pop('items')
    coupon_code = data.pop('coupon_code', '')

    # Regroupe les lignes identiques
    regroupes = {}
    for it in items_data:
        cle = (it['product_id'], (it.get('size') or '').strip(), (it.get('color') or '').strip())
        regroupes[cle] = regroupes.get(cle, 0) + it['quantity']

    lignes, subtotal = [], Decimal(0)
    for (product_id, size, color), quantite in regroupes.items():
        product = Product.objects.select_for_update().filter(pk=product_id, is_active=True).first()
        if product is None:
            raise ValidationError({"items": ["Un produit de votre panier n'est plus disponible."]})
        _verifier_options(product, size, color)
        variante = _trouver_variante(product, size, color)
        disponible = variante.stock if variante else product.stock
        if quantite > disponible:
            raise ValidationError({"items": [
                f"Stock insuffisant pour « {product.name} »"
                + (f" ({' / '.join(v for v in (size, color) if v)})" if size or color else "")
                + f" : {disponible} disponible(s)."
            ]})
        lignes.append((product, variante, size, color, quantite))
        subtotal += product.price * quantite

    wilaya, livraison = calculer_livraison(data.pop('wilaya_code', None), data['delivery_method'])
    coupon, remise = appliquer_coupon(coupon_code, subtotal, verrouiller=True)

    order = Order.objects.create(
        user=user,
        wilaya=wilaya,
        shipping_wilaya=wilaya.name,
        delivery_price=livraison,
        subtotal=subtotal,
        coupon=coupon,
        discount=remise,
        total=subtotal - remise + livraison,
        **data,
    )
    for product, variante, size, color, quantite in lignes:
        OrderItem.objects.create(
            order=order, product=product, variant=variante,
            product_name=product.name, product_price=product.price,
            quantity=quantite, size=size, color=color,
        )
        if variante:
            ProductVariant.objects.filter(pk=variante.pk).update(stock=F('stock') - quantite)
            product.sync_stock()
        else:
            Product.objects.filter(pk=product.pk).update(stock=F('stock') - quantite)

    if coupon:
        Coupon.objects.filter(pk=coupon.pk).update(used_count=F('used_count') + 1)
    OrderStatusHistory.objects.create(order=order, status='pending', note="Commande passée", changed_by=user)

    transaction.on_commit(lambda: email_confirmation_commande(order))
    return order


def _restaurer_stock(order):
    if order.stock_restored:
        return
    for item in order.items.select_related('variant', 'product'):
        if item.variant_id:
            ProductVariant.objects.filter(pk=item.variant_id).update(stock=F('stock') + item.quantity)
            if item.product:
                item.product.sync_stock()
        elif item.product_id:
            Product.objects.filter(pk=item.product_id).update(stock=F('stock') + item.quantity)
    if order.coupon_id:
        Coupon.objects.filter(pk=order.coupon_id, used_count__gt=0).update(used_count=F('used_count') - 1)
    order.stock_restored = True


@transaction.atomic
def changer_statut(order, statut, user=None, note="", tracking_number=None):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if statut == order.status:
        return order
    if not order.can_transition_to(statut):
        raise ValidationError({
            "status": f"Impossible de passer de « {order.get_status_display()} » à "
                      f"« {dict(Order.STATUS_CHOICES).get(statut, statut)} »."
        })
    if statut == 'cancelled':
        _restaurer_stock(order)
    if statut == 'delivered':
        for item in order.items.all():
            if item.product_id:
                Product.objects.filter(pk=item.product_id).update(sold=F('sold') + item.quantity)
        if order.payment_method == 'cod':
            order.payment_status = 'paid'
    if tracking_number is not None:
        order.tracking_number = tracking_number
    order.status = statut
    order.save()
    OrderStatusHistory.objects.create(order=order, status=statut, note=note[:255], changed_by=user)
    transaction.on_commit(lambda: email_changement_statut(order))
    return order
