"""
Paiement en ligne CIB / Edahabia via Chargily Pay (API v2).

Activez-le en définissant CHARGILY_SECRET_KEY (clé « test_sk_… » ou « live_sk_… ») et
CHARGILY_MODE (test | live). Sans clé, le paiement par carte est simplement désactivé.
Documentation : https://dev.chargily.com/pay-v2/introduction
"""
import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)


class PaiementIndisponible(Exception):
    pass


def paiement_carte_actif():
    return bool(settings.CHARGILY_SECRET_KEY)


def _url_api():
    mode = 'live' if settings.CHARGILY_MODE == 'live' else 'test'
    return f"https://pay.chargily.net/{mode}/api/v2"


def creer_checkout(order):
    """Crée une session de paiement et retourne l'URL vers laquelle rediriger le client."""
    if not paiement_carte_actif():
        raise PaiementIndisponible("Le paiement par carte n'est pas configuré.")
    payload = {
        "amount": int(order.total),
        "currency": "dzd",
        "success_url": f"{settings.FRONTEND_URL}/commande/confirmation/{order.pk}?paiement=ok",
        "failure_url": f"{settings.FRONTEND_URL}/commande/confirmation/{order.pk}?paiement=echec",
        "webhook_endpoint": f"{settings.BACKEND_URL}/api/orders/payment/webhook/",
        "locale": "fr",
        "description": f"Commande {order.order_number}",
        "metadata": {"order_id": order.pk, "order_number": order.order_number},
    }
    requete = urllib.request.Request(
        f"{_url_api()}/checkouts",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {settings.CHARGILY_SECRET_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(requete, timeout=20) as reponse:
            data = json.loads(reponse.read())
    except (urllib.error.URLError, ValueError) as e:
        logger.exception("Chargily : création du paiement impossible")
        raise PaiementIndisponible("Le service de paiement est momentanément indisponible.") from e
    order.payment_reference = data.get("id", "")
    order.payment_url = data.get("checkout_url", "")
    order.save(update_fields=["payment_reference", "payment_url", "updated_at"])
    return order.payment_url


def signature_valide(corps, signature):
    if not (settings.CHARGILY_SECRET_KEY and signature):
        return False
    attendu = hmac.new(settings.CHARGILY_SECRET_KEY.encode(), corps, hashlib.sha256).hexdigest()
    return hmac.compare_digest(attendu, signature)
