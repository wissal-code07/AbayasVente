"""E-mails envoyés aux clients et à l'administration. Un échec d'envoi ne bloque jamais la commande."""
import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def _envoyer(sujet, message, destinataires):
    destinataires = [d for d in destinataires if d]
    if not destinataires:
        return
    try:
        send_mail(sujet, message, settings.DEFAULT_FROM_EMAIL, destinataires, fail_silently=False)
    except Exception:  # pragma: no cover - dépend du serveur SMTP
        logger.exception("Échec de l'envoi d'un e-mail à %s", destinataires)


def _lignes(order):
    lignes = []
    for item in order.items.all():
        variante = " / ".join(v for v in (item.size, item.color) if v)
        lignes.append(
            f"  - {item.quantity} × {item.product_name}{f' ({variante})' if variante else ''} "
            f"— {item.total_price:,.0f} DA"
        )
    return "\n".join(lignes)


def email_confirmation_commande(order):
    client = order.user
    texte = (
        f"Bonjour {order.shipping_name},\n\n"
        f"Merci pour votre commande {order.order_number} !\n\n"
        f"{_lignes(order)}\n\n"
        f"Sous-total : {order.subtotal:,.0f} DA\n"
        + (f"Réduction : -{order.discount:,.0f} DA\n" if order.discount else "")
        + f"Livraison : {order.delivery_price:,.0f} DA\n"
        f"Total : {order.total:,.0f} DA\n\n"
        f"Livraison : {order.get_delivery_method_display()} — {order.shipping_address}, "
        f"{order.shipping_city}, {order.shipping_wilaya}\n"
        f"Paiement : {order.get_payment_method_display()}\n\n"
        f"Suivez votre commande : {settings.FRONTEND_URL}/compte/commandes\n\n"
        "L'équipe Abayas Vente"
    )
    _envoyer(f"Confirmation de votre commande {order.order_number}", texte, [client and client.email])
    _envoyer(
        f"Nouvelle commande {order.order_number} — {order.total:,.0f} DA",
        f"Nouvelle commande de {order.shipping_name} ({order.shipping_phone}).\n\n{_lignes(order)}\n\n"
        f"Total : {order.total:,.0f} DA",
        [settings.ADMIN_NOTIFICATION_EMAIL],
    )


MESSAGES_STATUT = {
    'confirmed': "a été confirmée et est en cours de préparation.",
    'shipped': "a été expédiée.",
    'delivered': "a été livrée. Merci pour votre confiance !",
    'cancelled': "a été annulée.",
}


def email_changement_statut(order):
    if order.status not in MESSAGES_STATUT or not order.user:
        return
    suivi = f"\nNuméro de suivi : {order.tracking_number}" if order.tracking_number else ""
    _envoyer(
        f"Commande {order.order_number} : {order.get_status_display().lower()}",
        f"Bonjour {order.shipping_name},\n\nVotre commande {order.order_number} "
        f"{MESSAGES_STATUT[order.status]}{suivi}\n\n"
        f"Détails : {settings.FRONTEND_URL}/compte/commandes\n\nL'équipe Abayas Vente",
        [order.user.email],
    )
