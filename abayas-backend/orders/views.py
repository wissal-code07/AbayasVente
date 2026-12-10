import json
import logging
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Order, Wilaya
from .payments import PaiementIndisponible, creer_checkout, paiement_carte_actif, signature_valide
from .serializers import OrderCreateSerializer, OrderSerializer, WilayaSerializer
from .services import appliquer_coupon, calculer_livraison, changer_statut, creer_commande

logger = logging.getLogger(__name__)


def _commandes_avec_details():
    return Order.objects.select_related('coupon', 'user').prefetch_related('items__product__images', 'history')


class CheckoutConfigView(APIView):
    """Options disponibles au moment de commander : wilayas, livraison, paiement."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({
            'wilayas': WilayaSerializer(Wilaya.objects.filter(is_active=True), many=True).data,
            'delivery_methods': [{'value': v, 'label': l} for v, l in Order.DELIVERY_CHOICES],
            'payment_methods': [
                {'value': v, 'label': l, 'available': v != 'card' or paiement_carte_actif()}
                for v, l in Order.PAYMENT_CHOICES
            ],
        })


class QuoteView(APIView):
    """Calcule livraison, remise et total avant validation (aucune commande créée)."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            subtotal = Decimal(str(request.data.get('subtotal', 0)))
        except InvalidOperation:
            return Response({'subtotal': 'Montant invalide.'}, status=400)
        methode = request.data.get('delivery_method', 'standard')
        livraison = Decimal(0)
        if request.data.get('wilaya_code'):
            _, livraison = calculer_livraison(request.data.get('wilaya_code'), methode)
        coupon, remise = appliquer_coupon(request.data.get('coupon_code', ''), subtotal)
        return Response({
            'subtotal': subtotal,
            'delivery_price': livraison,
            'discount': remise,
            'coupon_code': coupon.code if coupon else None,
            'total': subtotal - remise + livraison,
        })


class OrderListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return _commandes_avec_details().filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = OrderCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        order = creer_commande(request.user, dict(serializer.validated_data))
        if order.payment_method == 'card':
            try:
                creer_checkout(order)
            except PaiementIndisponible as e:
                logger.warning("Paiement indisponible pour %s : %s", order.order_number, e)
        order = _commandes_avec_details().get(pk=order.pk)
        return Response(OrderSerializer(order, context={'request': request}).data, status=status.HTTP_201_CREATED)


class OrderDetailView(generics.RetrieveAPIView):
    serializer_class   = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return _commandes_avec_details().filter(user=self.request.user)


class CancelOrderView(APIView):
    """Annulation par le client (commande non expédiée et non payée en ligne). Le stock est rétabli."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, user=request.user)
        if not order.can_be_cancelled_by_client:
            return Response({"error": "Cette commande ne peut plus être annulée."}, status=400)
        changer_statut(order, 'cancelled', user=request.user, note="Annulée par le client")
        return Response({"message": "Commande annulée."})


class PayOrderView(APIView):
    """(Re)lance le paiement par carte d'une commande non payée."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, user=request.user)
        if order.payment_method != 'card' or order.payment_status == 'paid' or order.status == 'cancelled':
            return Response({"error": "Cette commande n'est pas en attente de paiement."}, status=400)
        try:
            url = creer_checkout(order)
        except PaiementIndisponible as e:
            return Response({"error": str(e)}, status=503)
        return Response({"payment_url": url})


class PaymentWebhookView(APIView):
    """Notification de Chargily Pay (signature HMAC vérifiée)."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        corps = request.body
        if not signature_valide(corps, request.headers.get('signature', '')):
            return Response(status=403)
        try:
            evenement = json.loads(corps)
            checkout = evenement.get('data', {})
            order_id = (checkout.get('metadata') or {}).get('order_id')
        except (ValueError, AttributeError):
            return Response(status=400)
        order = Order.objects.filter(pk=order_id).first()
        if order is None:
            return Response(status=200)

        with transaction.atomic():
            if evenement.get('type') == 'checkout.paid':
                order.payment_status = 'paid'
                order.payment_reference = checkout.get('id', order.payment_reference)
                order.save(update_fields=['payment_status', 'payment_reference', 'updated_at'])
                if order.status == 'pending':
                    changer_statut(order, 'confirmed', note="Paiement en ligne reçu")
            elif evenement.get('type') == 'checkout.failed' and order.payment_status != 'paid':
                order.payment_status = 'failed'
                order.save(update_fields=['payment_status', 'updated_at'])
        return Response(status=200)
