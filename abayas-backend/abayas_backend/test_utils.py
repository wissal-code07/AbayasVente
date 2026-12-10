from django.core.management import call_command
from rest_framework.test import APIClient, APITestCase

from products.models import Category, Color, Product, ProductVariant, Size
from users.models import User

MDP = "Abayas@2025"


class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("init_projet", verbosity=0)
        cls.admin = User.objects.create_user("admin@x.dz", MDP, first_name="Ad", last_name="Min", is_staff=True)
        cls.cliente = User.objects.create_user("c@x.dz", MDP, first_name="Amina", last_name="B")
        cls.cat = Category.objects.get(name="Soirée")
        cls.m, cls.l = Size.objects.get(name="M"), Size.objects.get(name="L")
        cls.noir, cls.blanc = Color.objects.get(name="Noir"), Color.objects.get(name="Blanc")
        cls.simple = Product.objects.create(name="Abaya simple", category=cls.cat, price=5000, stock=3)
        cls.variee = Product.objects.create(name="Abaya variée", category=cls.cat, price=8000)
        cls.variee.sizes.set([cls.m, cls.l])
        cls.variee.colors.set([cls.noir])
        cls.v_m = ProductVariant.objects.create(product=cls.variee, size=cls.m, color=cls.noir, stock=2)
        cls.v_l = ProductVariant.objects.create(product=cls.variee, size=cls.l, color=cls.noir, stock=0)
        cls.variee.sync_stock()

    def connecter(self, user):
        self.client = APIClient()
        self.client.force_authenticate(user)
        return self.client

    def commande(self, items, **extra):
        payload = {
            "items": items, "shipping_name": "Amina B", "shipping_address": "12 rue X",
            "shipping_city": "Alger", "shipping_phone": "0555123456", "wilaya_code": 16,
            "delivery_method": "standard", "payment_method": "cod", **extra,
        }
        return self.client.post("/api/orders/", payload, format="json")
