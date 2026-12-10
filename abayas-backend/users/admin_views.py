"""API d'administration (réservée au personnel : is_staff)."""
import csv
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, parsers, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.models import Coupon, Order, OrderItem, Wilaya
from orders.serializers import CouponSerializer, OrderSerializer, OrderStatusUpdateSerializer, WilayaSerializer
from orders.services import changer_statut
from products.models import Category, Color, Product, ProductImage, Review, Size
from products.serializers import url_image

from .admin_serializers import (
    AdminProductSerializer,
    AdminReviewSerializer,
    CategoryAdminSerializer,
    ColorAdminSerializer,
    SizeAdminSerializer,
)
from .models import User
from .serializers import AdminUserSerializer

ADMIN = [permissions.IsAdminUser]
ZERO = Value(Decimal(0), output_field=DecimalField(max_digits=12, decimal_places=2))
JOURS_FR = ['lun.', 'mar.', 'mer.', 'jeu.', 'ven.', 'sam.', 'dim.']


def _variation(actuel, precedent):
    if not precedent:
        return {'change': None, 'up': actuel >= 0}
    pct = (float(actuel) - float(precedent)) / float(precedent) * 100
    return {'change': round(pct, 1), 'up': pct >= 0}


def _periode(request):
    try:
        jours = int(request.query_params.get('period', 30))
    except ValueError:
        jours = 30
    return max(1, min(jours, 365))


def _indicateurs(debut, fin):
    """Chiffre d'affaires = commandes non annulées (livrées ou en cours)."""
    commandes = Order.objects.filter(created_at__gte=debut, created_at__lt=fin)
    valides = commandes.exclude(status='cancelled')
    ca = valides.aggregate(t=Coalesce(Sum('total'), ZERO))['t']
    nb = valides.count()
    return {
        'revenue': ca,
        'orders': nb,
        'avg_order': (ca / nb) if nb else Decimal(0),
        'new_clients': User.objects.filter(is_staff=False, created_at__gte=debut, created_at__lt=fin).count(),
        'cancelled': commandes.filter(status='cancelled').count(),
    }


class AdminStatsView(APIView):
    permission_classes = ADMIN

    def get(self, request):
        jours = _periode(request)
        maintenant = timezone.now()
        debut = maintenant - timedelta(days=jours)
        actuel = _indicateurs(debut, maintenant)
        precedent = _indicateurs(debut - timedelta(days=jours), debut)

        valides = OrderItem.objects.filter(order__created_at__gte=debut).exclude(order__status='cancelled')
        top_produits = (
            valides.values('product_id', 'product_name')
            .annotate(quantite=Sum('quantity'), ca=Sum(F('product_price') * F('quantity')))
            .order_by('-quantite')[:5]
        )
        par_categorie = (
            valides.values(nom=Coalesce('product__category__name', Value('Sans catégorie')))
            .annotate(quantite=Sum('quantity'), ca=Sum(F('product_price') * F('quantity')))
            .order_by('-ca')
        )
        stock_bas = Product.objects.filter(is_active=True, stock__lte=F('low_stock_threshold')).order_by('stock')

        return Response({
            'period': jours,
            'revenue':  {'value': actuel['revenue'], **_variation(actuel['revenue'], precedent['revenue'])},
            'orders':   {'value': actuel['orders'], **_variation(actuel['orders'], precedent['orders'])},
            'clients':  {'value': actuel['new_clients'], **_variation(actuel['new_clients'], precedent['new_clients']),
                         'total': User.objects.filter(is_staff=False).count()},
            'avgOrder': {'value': round(actuel['avg_order'], 2), **_variation(actuel['avg_order'], precedent['avg_order'])},
            'cancelled': actuel['cancelled'],
            'pending_orders': Order.objects.filter(status='pending').count(),
            'status_breakdown': {
                code: Order.objects.filter(created_at__gte=debut, status=code).count()
                for code, _ in Order.STATUS_CHOICES
            },
            'top_products': [
                {'id': p['product_id'], 'name': p['product_name'], 'quantity': p['quantite'], 'revenue': p['ca']}
                for p in top_produits
            ],
            'sales_by_category': [
                {'name': c['nom'], 'quantity': c['quantite'], 'revenue': c['ca']} for c in par_categorie
            ],
            'low_stock_count': stock_bas.count(),
            'low_stock': [
                {'id': p.id, 'name': p.name, 'stock': p.stock, 'threshold': p.low_stock_threshold}
                for p in stock_bas[:10]
            ],
        })


class RevenueDataView(APIView):
    """Chiffre d'affaires et nombre de commandes par jour sur la période (jours vides inclus)."""

    permission_classes = ADMIN

    def get(self, request):
        jours = _periode(request)
        fin = timezone.localdate()
        debut = fin - timedelta(days=jours - 1)
        lignes = (
            Order.objects.exclude(status='cancelled')
            .filter(created_at__date__gte=debut)
            .annotate(jour=TruncDate('created_at'))
            .values('jour')
            .annotate(ca=Sum('total'), nb=Count('id'))
        )
        par_jour = {l['jour']: l for l in lignes}
        data = []
        for i in range(jours):
            jour = debut + timedelta(days=i)
            ligne = par_jour.get(jour, {})
            data.append({
                'date': jour.isoformat(),
                'day': f"{JOURS_FR[jour.weekday()]} {jour.day}" if jours <= 14 else jour.strftime('%d/%m'),
                'value': float(ligne.get('ca') or 0),
                'orders': ligne.get('nb', 0),
            })
        return Response(data)


# ── Commandes ──

def _commandes_filtrees(request):
    qs = Order.objects.select_related('user', 'coupon').prefetch_related('items__product__images', 'history')
    p = request.query_params
    if p.get('status') and p['status'] != 'tous':
        qs = qs.filter(status=p['status'])
    if p.get('payment_status'):
        qs = qs.filter(payment_status=p['payment_status'])
    if p.get('search'):
        s = p['search']
        qs = qs.filter(Q(order_number__icontains=s) | Q(shipping_name__icontains=s)
                       | Q(shipping_phone__icontains=s) | Q(user__email__icontains=s))
    if p.get('date_from'):
        qs = qs.filter(created_at__date__gte=p['date_from'])
    if p.get('date_to'):
        qs = qs.filter(created_at__date__lte=p['date_to'])
    return qs


class AdminOrdersView(generics.ListAPIView):
    permission_classes = ADMIN
    serializer_class   = OrderSerializer
    filter_backends    = []

    def get_queryset(self):
        return _commandes_filtrees(self.request)


class AdminOrderUpdateView(APIView):
    """GET : détail. PATCH : changement de statut (transitions contrôlées), numéro de suivi, note."""

    permission_classes = ADMIN

    def get(self, request, pk):
        order = get_object_or_404(_commandes_filtrees(request), pk=pk)
        return Response(OrderSerializer(order, context={'request': request}).data)

    def patch(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        ser = OrderStatusUpdateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if d.get('status') and d['status'] != order.status:
            order = changer_statut(order, d['status'], user=request.user, note=d.get('note', ''),
                                   tracking_number=d.get('tracking_number'))
        elif 'tracking_number' in d:
            order.tracking_number = d['tracking_number']
            order.save(update_fields=['tracking_number', 'updated_at'])
        order = _commandes_filtrees(request).get(pk=order.pk)
        return Response(OrderSerializer(order, context={'request': request}).data)


class AdminOrdersExportView(APIView):
    """Export CSV (compatible Excel) des commandes, avec les mêmes filtres que la liste."""

    permission_classes = ADMIN

    def get(self, request):
        reponse = HttpResponse(content_type='text/csv; charset=utf-8')
        reponse['Content-Disposition'] = f'attachment; filename="commandes_{timezone.localdate():%Y%m%d}.csv"'
        reponse.write('﻿')  # BOM pour qu'Excel lise correctement les accents
        w = csv.writer(reponse, delimiter=';')
        w.writerow(['N° commande', 'Date', 'Client', 'E-mail', 'Téléphone', 'Adresse', 'Ville', 'Wilaya',
                    'Articles', 'Sous-total', 'Remise', 'Livraison', 'Total', 'Statut', 'Paiement',
                    'État du paiement', 'Livraison (mode)', 'N° de suivi'])
        for o in _commandes_filtrees(request):
            articles = ' | '.join(
                f"{i.quantity}x {i.product_name}" + (f" ({'/'.join(v for v in (i.size, i.color) if v)})"
                                                     if i.size or i.color else '')
                for i in o.items.all()
            )
            w.writerow([
                o.order_number, timezone.localtime(o.created_at).strftime('%d/%m/%Y %H:%M'), o.shipping_name,
                o.user.email if o.user else '', o.shipping_phone, o.shipping_address, o.shipping_city,
                o.shipping_wilaya, articles, o.subtotal, o.discount, o.delivery_price, o.total,
                o.get_status_display(), o.get_payment_method_display(), o.get_payment_status_display(),
                o.get_delivery_method_display(), o.tracking_number,
            ])
        return reponse


# ── Produits ──

class AdminProductsView(generics.ListCreateAPIView):
    permission_classes = ADMIN
    serializer_class   = AdminProductSerializer
    filter_backends    = []

    def get_queryset(self):
        qs = Product.objects.select_related('category').prefetch_related(
            'images', 'colors', 'sizes', 'variants__size', 'variants__color')
        p = self.request.query_params
        if p.get('status') == 'actif':
            qs = qs.filter(is_active=True)
        elif p.get('status') == 'inactif':
            qs = qs.filter(is_active=False)
        if p.get('low_stock') in ('1', 'true'):
            qs = qs.filter(stock__lte=F('low_stock_threshold'))
        if p.get('category'):
            qs = qs.filter(category_id=p['category'])
        if p.get('search'):
            qs = qs.filter(Q(name__icontains=p['search']) | Q(slug__icontains=p['search']))
        return qs


class AdminProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = ADMIN
    queryset           = Product.objects.all()
    serializer_class   = AdminProductSerializer


class AdminProductImagesView(APIView):
    """GET : images du produit. POST : ajoute une ou plusieurs images (champ « images » ou « image »)."""

    permission_classes = ADMIN
    parser_classes     = [parsers.MultiPartParser, parsers.FormParser]

    def _data(self, request, img):
        return {'id': img.id, 'image': url_image({'request': request}, img.image), 'is_primary': img.is_primary}

    def get(self, request, pk):
        return Response([self._data(request, img) for img in ProductImage.objects.filter(product_id=pk)])

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        fichiers = request.FILES.getlist('images') or request.FILES.getlist('image')
        if not fichiers:
            return Response({'error': 'Image requise'}, status=400)
        for f in fichiers:
            if not (f.content_type or '').startswith('image/'):
                return Response({'error': f"« {f.name} » n'est pas une image."}, status=400)
            if f.size > 8 * 1024 * 1024:
                return Response({'error': f"« {f.name} » dépasse 8 Mo."}, status=400)
        principale = str(request.data.get('is_primary', 'false')).lower() == 'true'
        if principale or not product.images.exists():
            ProductImage.objects.filter(product=product, is_primary=True).update(is_primary=False)
            principale = True
        depart = product.images.count()
        creees = [
            ProductImage.objects.create(product=product, image=f, is_primary=(principale and i == 0), order=depart + i)
            for i, f in enumerate(fichiers)
        ]
        data = [self._data(request, img) for img in creees]
        return Response(data if len(data) > 1 else data[0], status=201)


class AdminProductImagePrimaryView(APIView):
    permission_classes = ADMIN

    def post(self, request, pk):
        img = get_object_or_404(ProductImage, pk=pk)
        ProductImage.objects.filter(product=img.product, is_primary=True).update(is_primary=False)
        img.is_primary = True
        img.save(update_fields=['is_primary'])
        return Response({'status': 'ok'})


class AdminProductImageDeleteView(APIView):
    permission_classes = ADMIN

    def delete(self, request, pk):
        img = get_object_or_404(ProductImage, pk=pk)
        product, etait_principale = img.product, img.is_primary
        img.image.delete(save=False)
        img.delete()
        if etait_principale:
            suivante = product.images.first()
            if suivante:
                suivante.is_primary = True
                suivante.save(update_fields=['is_primary'])
        return Response({'status': 'ok'})


# ── Clients ──

class AdminUsersView(generics.ListAPIView):
    permission_classes = ADMIN
    serializer_class   = AdminUserSerializer
    filter_backends    = []

    def get_queryset(self):
        qs = User.objects.filter(is_staff=False).annotate(
            orders_count=Count('orders', distinct=True),
            total_spent=Coalesce(Sum('orders__total', filter=Q(orders__status='delivered')), ZERO),
        )
        p = self.request.query_params
        if p.get('status') == 'actif':
            qs = qs.filter(is_active=True)
        elif p.get('status') == 'inactif':
            qs = qs.filter(is_active=False)
        if p.get('search'):
            s = p['search']
            qs = qs.filter(Q(email__icontains=s) | Q(first_name__icontains=s) | Q(last_name__icontains=s)
                           | Q(phone__icontains=s))
        return qs


def _booleen(valeur):
    if isinstance(valeur, bool):
        return valeur
    return str(valeur).strip().lower() in ('1', 'true', 'vrai', 'oui', 'on')


class AdminUserToggleView(APIView):
    permission_classes = ADMIN

    def patch(self, request, pk):
        user = get_object_or_404(User, pk=pk, is_staff=False)
        if 'is_active' in request.data:
            user.is_active = _booleen(request.data['is_active'])
            user.save(update_fields=['is_active'])
        user = User.objects.annotate(
            orders_count=Count('orders', distinct=True),
            total_spent=Coalesce(Sum('orders__total', filter=Q(orders__status='delivered')), ZERO),
        ).get(pk=user.pk)
        return Response(AdminUserSerializer(user).data)


# ── Référentiels, codes promo, wilayas, avis ──

def _crud(modele, serializer, ordre=None):
    class Liste(generics.ListCreateAPIView):
        permission_classes = ADMIN
        queryset = modele.objects.all().order_by(*(ordre or ['pk']))
        serializer_class = serializer
        pagination_class = None
        filter_backends = []

    class Detail(generics.RetrieveUpdateDestroyAPIView):
        permission_classes = ADMIN
        queryset = modele.objects.all()
        serializer_class = serializer

    return Liste, Detail


CategoryList, CategoryDetail = _crud(Category, CategoryAdminSerializer, ['name'])
ColorList, ColorDetail = _crud(Color, ColorAdminSerializer, ['name'])
SizeList, SizeDetail = _crud(Size, SizeAdminSerializer, ['order'])
CouponList, CouponDetail = _crud(Coupon, CouponSerializer, ['-created_at'])


class AdminWilayasView(generics.ListAPIView):
    permission_classes = ADMIN
    queryset = Wilaya.objects.all()
    serializer_class = WilayaSerializer
    pagination_class = None
    filter_backends = []


class AdminWilayaDetailView(generics.UpdateAPIView):
    permission_classes = ADMIN
    queryset = Wilaya.objects.all()
    serializer_class = WilayaSerializer
    http_method_names = ['patch']


class AdminReviewsView(generics.ListAPIView):
    permission_classes = ADMIN
    queryset = Review.objects.select_related('product', 'user')
    serializer_class = AdminReviewSerializer
    filter_backends = []


class AdminReviewDetailView(generics.UpdateAPIView, generics.DestroyAPIView):
    permission_classes = ADMIN
    queryset = Review.objects.all()
    serializer_class = AdminReviewSerializer
    http_method_names = ['patch', 'delete']
