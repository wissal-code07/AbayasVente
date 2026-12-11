import unicodedata

from rest_framework import serializers

from .models import Coupon, Order, OrderItem, OrderStatusHistory, Wilaya


def _normaliser(texte):
    texte = unicodedata.normalize('NFKD', (texte or '').lower())
    return ''.join(c for c in texte if not unicodedata.combining(c)).replace('-', ' ').strip()


class WilayaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wilaya
        fields = ['code', 'name', 'name_ar', 'standard_price', 'express_price', 'relay_price',
                  'delay_days', 'is_active']


class OrderItemSerializer(serializers.ModelSerializer):
    total_price = serializers.ReadOnlyField()
    product_slug = serializers.CharField(source='product.slug', read_only=True, default=None)
    product_image = serializers.SerializerMethodField()

    class Meta:
        model  = OrderItem
        fields = ['id', 'product', 'product_slug', 'product_image', 'product_name', 'product_price',
                  'quantity', 'size', 'color', 'total_price']
        read_only_fields = fields

    def get_product_image(self, obj):
        if not obj.product:
            return None
        image = obj.product.images.first()
        if not image:
            return None
        request = self.context.get('request')
        return request.build_absolute_uri(image.image.url) if request else image.image.url


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = OrderStatusHistory
        fields = ['status', 'status_display', 'note', 'created_at']


class OrderItemCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity   = serializers.IntegerField(min_value=1, max_value=50)
    size       = serializers.CharField(max_length=10, required=False, allow_blank=True)
    color      = serializers.CharField(max_length=50, required=False, allow_blank=True)


class OrderCreateSerializer(serializers.Serializer):
    items            = OrderItemCreateSerializer(many=True)
    shipping_name    = serializers.CharField(max_length=200)
    shipping_address = serializers.CharField()
    shipping_city    = serializers.CharField(max_length=100)
    shipping_phone   = serializers.RegexField(r'^\+?[\d\s.-]{9,20}$', error_messages={
        'invalid': "Numéro de téléphone invalide."})
    wilaya_code      = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=58)
    shipping_wilaya  = serializers.CharField(max_length=100, required=False, allow_blank=True, write_only=True)
    delivery_method  = serializers.ChoiceField(choices=[c[0] for c in Order.DELIVERY_CHOICES])
    payment_method   = serializers.ChoiceField(choices=[c[0] for c in Order.PAYMENT_CHOICES])
    coupon_code      = serializers.CharField(max_length=30, required=False, allow_blank=True)
    notes            = serializers.CharField(required=False, allow_blank=True, max_length=1000)

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("La commande doit contenir au moins un article.")
        return value

    def validate_payment_method(self, value):
        from .payments import paiement_carte_actif
        if value == 'card' and not paiement_carte_actif():
            raise serializers.ValidationError("Le paiement par carte n'est pas disponible pour le moment.")
        return value

    def validate(self, attrs):
        # Compatibilité : accepte le nom de la wilaya si le code n'est pas fourni.
        nom = attrs.pop('shipping_wilaya', '')
        if not attrs.get('wilaya_code'):
            cible = _normaliser(nom)
            # Accepte « 16 - Alger », « Alger » ou « 16 »
            if cible[:2].strip().isdigit():
                attrs['wilaya_code'] = int(cible[:2].strip())
            else:
                for w in Wilaya.objects.all():
                    if _normaliser(w.name) == cible:
                        attrs['wilaya_code'] = w.code
                        break
            if not attrs.get('wilaya_code'):
                raise serializers.ValidationError({"wilaya_code": "Veuillez choisir une wilaya."})
        return attrs


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    history = OrderStatusHistorySerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    payment_status_display = serializers.CharField(source='get_payment_status_display', read_only=True)
    delivery_method_display = serializers.CharField(source='get_delivery_method_display', read_only=True)
    coupon_code = serializers.CharField(source='coupon.code', read_only=True, default=None)
    can_cancel = serializers.BooleanField(source='can_be_cancelled_by_client', read_only=True)
    allowed_transitions = serializers.SerializerMethodField()
    customer_email = serializers.EmailField(source='user.email', read_only=True, default=None)
    items_count = serializers.SerializerMethodField()

    class Meta:
        model  = Order
        fields = [
            'id', 'order_number', 'status', 'status_display', 'allowed_transitions',
            'shipping_name', 'shipping_address', 'shipping_city',
            'shipping_wilaya', 'shipping_phone', 'customer_email',
            'delivery_method', 'delivery_method_display', 'delivery_price',
            'payment_method', 'payment_method_display', 'payment_status', 'payment_status_display',
            'payment_url', 'subtotal', 'coupon_code', 'discount', 'total', 'tracking_number',
            'notes', 'items', 'items_count', 'history', 'can_cancel',
            'created_at', 'updated_at',
        ]
        read_only_fields = fields

    def get_allowed_transitions(self, obj):
        return [{'value': s, 'label': dict(Order.STATUS_CHOICES)[s]} for s in Order.TRANSITIONS[obj.status]]

    def get_items_count(self, obj):
        return sum(i.quantity for i in obj.items.all())


class OrderStatusUpdateSerializer(serializers.Serializer):
    """Seuls le statut, le numéro de suivi et une note peuvent être modifiés par l'admin."""

    status = serializers.ChoiceField(choices=[c[0] for c in Order.STATUS_CHOICES], required=False)
    tracking_number = serializers.CharField(max_length=100, required=False, allow_blank=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class CouponSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Coupon
        fields = ['id', 'code', 'type', 'type_display', 'value', 'min_amount', 'max_uses', 'used_count',
                  'valid_from', 'valid_to', 'is_active', 'created_at']
        read_only_fields = ['used_count', 'created_at']

    def validate(self, attrs):
        if attrs.get('type', getattr(self.instance, 'type', None)) == 'percent' and attrs.get('value', 0) > 100:
            raise serializers.ValidationError({"value": "Un pourcentage ne peut pas dépasser 100."})
        return attrs
