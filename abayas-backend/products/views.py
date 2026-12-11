from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.models import OrderItem

from .filters import ProductFilter
from .models import Category, Color, Favorite, Product, Review, Size
from .serializers import (
    CategorySerializer,
    ColorSerializer,
    FavoriteSerializer,
    ProductDetailSerializer,
    ProductListSerializer,
    ReviewSerializer,
    SizeSerializer,
)


def produits_publics():
    return (
        Product.objects.filter(is_active=True)
        .select_related('category')
        .prefetch_related('images', 'colors', 'sizes')
        .annotate(
            note_moyenne=Avg('reviews__rating', filter=Q(reviews__is_visible=True)),
            nb_avis=Count('reviews', filter=Q(reviews__is_visible=True), distinct=True),
        )
    )


class FavorisContextMixin:
    """Charge en une requête les favoris du client pour remplir « is_favorite »."""

    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = self.request.user
        if user.is_authenticated:
            context['favoris'] = set(Favorite.objects.filter(user=user).values_list('product_id', flat=True))
        else:
            context['favoris'] = set()
        return context


class ProductListView(FavorisContextMixin, generics.ListAPIView):
    """
    Produits actifs.
    Filtres : category, badge, color, size, min_price, max_price, in_stock
    Recherche : ?search=  —  Tri : ?ordering=price|-price|created_at|name|-sold
    """

    serializer_class   = ProductListSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends    = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class    = ProductFilter
    search_fields      = ['name', 'name_ar', 'description', 'category__name', 'colors__name']
    ordering_fields    = ['price', 'created_at', 'name', 'sold']
    ordering           = ['-created_at']

    def get_queryset(self):
        return produits_publics().distinct()


class ProductDetailView(FavorisContextMixin, generics.RetrieveAPIView):
    serializer_class   = ProductDetailSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field       = 'slug'

    def get_queryset(self):
        return produits_publics().prefetch_related('variants__size', 'variants__color')


class SimilarProductsView(FavorisContextMixin, generics.ListAPIView):
    serializer_class   = ProductListSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class   = None

    def get_queryset(self):
        product = Product.objects.filter(slug=self.kwargs['slug'], is_active=True).first()
        if product is None:
            return Product.objects.none()
        return produits_publics().filter(category=product.category).exclude(pk=product.pk)[:4]


class CategoryListView(generics.ListAPIView):
    serializer_class   = CategorySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class   = None

    def get_queryset(self):
        return Category.objects.annotate(nb_produits=Count('products', filter=Q(products__is_active=True)))


class ColorListView(generics.ListAPIView):
    queryset           = Color.objects.all()
    serializer_class   = ColorSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class   = None


class SizeListView(generics.ListAPIView):
    queryset           = Size.objects.all().order_by('order')
    serializer_class   = SizeSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class   = None


class ProductReviewsView(APIView):
    """GET : avis visibles d'un produit. POST : ajoute ou modifie l'avis du client connecté."""

    def get_permissions(self):
        if self.request.method == 'GET':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get(self, request, slug):
        product = get_object_or_404(Product, slug=slug, is_active=True)
        avis = product.reviews.filter(is_visible=True).select_related('user')
        return Response({
            'summary': product.rating_summary(),
            'results': ReviewSerializer(avis, many=True, context={'request': request}).data,
            'can_review': request.user.is_authenticated,
        })

    def post(self, request, slug):
        product = get_object_or_404(Product, slug=slug, is_active=True)
        serializer = ReviewSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        achete = OrderItem.objects.filter(
            order__user=request.user, order__status='delivered', product=product
        ).exists()
        avis, created = Review.objects.update_or_create(
            product=product, user=request.user,
            defaults={**serializer.validated_data, 'verified_purchase': achete},
        )
        return Response(
            ReviewSerializer(avis, context={'request': request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def delete(self, request, slug):
        Review.objects.filter(product__slug=slug, user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FavoriteListView(generics.ListCreateAPIView):
    serializer_class = FavoriteSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Favorite.objects.filter(user=self.request.user, product__is_active=True).select_related(
            'product__category').prefetch_related('product__images', 'product__colors', 'product__sizes')

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['favoris'] = set(Favorite.objects.filter(user=self.request.user).values_list('product_id', flat=True))
        return context

    def create(self, request, *args, **kwargs):
        product = get_object_or_404(Product, pk=request.data.get('product_id'), is_active=True)
        favori, created = Favorite.objects.get_or_create(user=request.user, product=product)
        return Response(
            FavoriteSerializer(favori, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class FavoriteDeleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, product_id):
        Favorite.objects.filter(user=request.user, product_id=product_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
