from rest_framework import serializers

from .models import Category, Color, Favorite, Product, ProductImage, ProductVariant, Review, Size


def url_image(context, image):
    request = context.get('request')
    url = image.url
    return request.build_absolute_uri(url) if request and url.startswith('/') else url


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()

    class Meta:
        model  = Category
        fields = ['id', 'name', 'name_ar', 'slug', 'product_count']

    def get_product_count(self, obj):
        annote = getattr(obj, 'nb_produits', None)
        return annote if annote is not None else obj.products.filter(is_active=True).count()


class ColorSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Color
        fields = ['id', 'name', 'name_ar', 'hex']


class SizeSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Size
        fields = ['id', 'name']


class ProductImageSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model  = ProductImage
        fields = ['id', 'image', 'is_primary', 'order']

    def get_image(self, obj):
        return url_image(self.context, obj.image)


class VariantSerializer(serializers.ModelSerializer):
    size = serializers.CharField(source='size.name', default=None, read_only=True)
    color = serializers.CharField(source='color.name', default=None, read_only=True)

    class Meta:
        model = ProductVariant
        fields = ['id', 'size', 'color', 'stock']


class _ProductBase(serializers.ModelSerializer):
    category         = CategorySerializer(read_only=True)
    colors           = ColorSerializer(many=True, read_only=True)
    sizes            = SizeSerializer(many=True, read_only=True)
    discount_percent = serializers.ReadOnlyField()
    rating           = serializers.SerializerMethodField()
    is_favorite      = serializers.SerializerMethodField()
    in_stock         = serializers.SerializerMethodField()

    def get_rating(self, obj):
        moyenne = getattr(obj, 'note_moyenne', None)
        nombre = getattr(obj, 'nb_avis', None)
        if nombre is None:
            return obj.rating_summary()
        return {'average': round(moyenne, 1) if moyenne else None, 'count': nombre}

    def get_is_favorite(self, obj):
        favoris = self.context.get('favoris')
        if favoris is not None:
            return obj.pk in favoris
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return Favorite.objects.filter(user=request.user, product=obj).exists()
        return False

    def get_in_stock(self, obj):
        return obj.stock > 0


class ProductListSerializer(_ProductBase):
    """Version légère pour les listes."""

    primary_image = serializers.SerializerMethodField()

    class Meta:
        model  = Product
        fields = [
            'id', 'name', 'name_ar', 'slug', 'category', 'price', 'old_price',
            'badge', 'colors', 'sizes', 'primary_image', 'discount_percent',
            'stock', 'in_stock', 'rating', 'is_favorite', 'is_active', 'created_at',
        ]

    def get_primary_image(self, obj):
        images = list(obj.images.all())  # utilise le prefetch
        image = next((i for i in images if i.is_primary), images[0] if images else None)
        return url_image(self.context, image.image) if image else None


class ProductDetailSerializer(_ProductBase):
    images   = ProductImageSerializer(many=True, read_only=True)
    variants = VariantSerializer(many=True, read_only=True)

    class Meta:
        model  = Product
        fields = [
            'id', 'name', 'name_ar', 'slug', 'description', 'description_ar', 'category',
            'price', 'old_price', 'discount_percent', 'badge', 'colors', 'sizes', 'images',
            'variants', 'stock', 'in_stock', 'rating', 'is_favorite', 'is_active',
            'created_at', 'updated_at',
        ]


class ReviewSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ['id', 'rating', 'comment', 'author', 'verified_purchase', 'is_mine', 'created_at']
        read_only_fields = ['id', 'author', 'verified_purchase', 'is_mine', 'created_at']

    def get_author(self, obj):
        # Prénom + initiale du nom, pour préserver la vie privée
        return f"{obj.user.first_name} {obj.user.last_name[:1]}.".strip()

    def get_is_mine(self, obj):
        request = self.context.get('request')
        return bool(request and request.user.is_authenticated and obj.user_id == request.user.id)


class FavoriteSerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)

    class Meta:
        model = Favorite
        fields = ['id', 'product', 'created_at']
