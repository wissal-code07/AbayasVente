import json

from django.db import transaction
from rest_framework import serializers

from products.models import Category, Color, Product, ProductVariant, Review, Size
from products.serializers import ProductImageSerializer, url_image


class VariantWriteSerializer(serializers.Serializer):
    size = serializers.PrimaryKeyRelatedField(queryset=Size.objects.all(), allow_null=True, required=False)
    color = serializers.PrimaryKeyRelatedField(queryset=Color.objects.all(), allow_null=True, required=False)
    stock = serializers.IntegerField(min_value=0)


class VariantsField(serializers.Field):
    """Accepte une liste JSON ou une chaîne JSON (envoi multipart)."""

    def to_internal_value(self, data):
        if isinstance(data, str):
            try:
                data = json.loads(data or '[]')
            except ValueError:
                raise serializers.ValidationError("Format de variantes invalide.")
        if not isinstance(data, list):
            raise serializers.ValidationError("Une liste de variantes est attendue.")
        ser = VariantWriteSerializer(data=data, many=True)
        ser.is_valid(raise_exception=True)
        vus = set()
        for v in ser.validated_data:
            cle = (v.get('size') and v['size'].pk, v.get('color') and v['color'].pk)
            if cle in vus:
                raise serializers.ValidationError("Une même combinaison taille / couleur apparaît deux fois.")
            vus.add(cle)
        return ser.validated_data

    def to_representation(self, value):
        return [
            {'id': v.id, 'size': v.size_id, 'color': v.color_id, 'stock': v.stock,
             'size_name': v.size.name if v.size else None, 'color_name': v.color.name if v.color else None}
            for v in value.select_related('size', 'color')
        ]


class AdminProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    colors        = serializers.PrimaryKeyRelatedField(many=True, queryset=Color.objects.all(), required=False)
    sizes         = serializers.PrimaryKeyRelatedField(many=True, queryset=Size.objects.all(), required=False)
    colors_names  = serializers.SerializerMethodField()
    sizes_names   = serializers.SerializerMethodField()
    variants      = VariantsField(required=False)
    images        = ProductImageSerializer(many=True, read_only=True)
    primary_image = serializers.SerializerMethodField()
    is_low_stock  = serializers.BooleanField(read_only=True)

    class Meta:
        model  = Product
        fields = [
            'id', 'name', 'name_ar', 'slug', 'description', 'description_ar', 'category', 'category_name',
            'price', 'old_price', 'stock', 'low_stock_threshold', 'is_low_stock', 'sold', 'badge',
            'is_active', 'created_at', 'colors', 'sizes', 'colors_names', 'sizes_names', 'variants',
            'images', 'primary_image',
        ]
        read_only_fields = ['sold', 'created_at']
        extra_kwargs = {'slug': {'required': False}}

    def get_colors_names(self, obj):
        return [{'id': c.id, 'name': c.name, 'hex': c.hex} for c in obj.colors.all()]

    def get_sizes_names(self, obj):
        return [{'id': s.id, 'name': s.name} for s in obj.sizes.all()]

    def get_primary_image(self, obj):
        image = obj.images.first()
        return url_image(self.context, image.image) if image else None

    def validate(self, attrs):
        prix, ancien = attrs.get('price', getattr(self.instance, 'price', None)), attrs.get('old_price')
        if ancien is not None and prix is not None and ancien <= prix:
            raise serializers.ValidationError({"old_price": "L'ancien prix doit être supérieur au prix actuel."})
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['variants'] = VariantsField().to_representation(instance.variants)
        return data

    @transaction.atomic
    def _enregistrer_variantes(self, product, variantes):
        if variantes is None:
            return
        product.variants.all().delete()
        for v in variantes:
            ProductVariant.objects.create(product=product, size=v.get('size'), color=v.get('color'), stock=v['stock'])
            # Les tailles / couleurs des variantes sont aussi proposées sur la fiche produit
            if v.get('size'):
                product.sizes.add(v['size'])
            if v.get('color'):
                product.colors.add(v['color'])
        product.sync_stock()

    def create(self, validated_data):
        variantes = validated_data.pop('variants', None)
        product = super().create(validated_data)
        self._enregistrer_variantes(product, variantes)
        return product

    def update(self, instance, validated_data):
        # Champs absents = inchangés (corrige l'effacement des tailles/couleurs lors d'une mise à jour partielle)
        variantes = validated_data.pop('variants', None)
        product = super().update(instance, validated_data)
        self._enregistrer_variantes(product, variantes)
        return product


class CategoryAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'name_ar', 'slug']
        extra_kwargs = {'slug': {'required': False}}


class ColorAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Color
        fields = ['id', 'name', 'name_ar', 'hex']


class SizeAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Size
        fields = ['id', 'name', 'order']


class AdminReviewSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'product', 'product_name', 'user_email', 'rating', 'comment',
                  'verified_purchase', 'is_visible', 'created_at']
        read_only_fields = ['product', 'rating', 'comment', 'verified_purchase', 'created_at']
