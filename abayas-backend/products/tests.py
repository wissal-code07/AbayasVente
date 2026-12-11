from abayas_backend.test_utils import BaseAPITest
from orders.models import Order
from orders.services import changer_statut
from products.models import Product


class ProduitTests(BaseAPITest):
    def test_slugs_uniques(self):
        a = Product.objects.create(name="Abaya Lina", price=1000)
        b = Product.objects.create(name="Abaya Lina", price=1000)
        self.assertEqual((a.slug, b.slug), ("abaya-lina", "abaya-lina-2"))

    def test_recherche_api(self):
        r = self.client.get("/api/products/?search=variée")
        self.assertEqual([p["name"] for p in r.data["results"]], ["Abaya variée"])

    def test_filtre_plusieurs_tailles(self):
        r = self.client.get("/api/products/?size=M,XL")
        self.assertEqual([p["name"] for p in r.data["results"]], ["Abaya variée"])

    def test_detail_avec_variantes(self):
        r = self.client.get(f"/api/products/{self.variee.slug}/")
        self.assertEqual(len(r.data["variants"]), 2)
        self.assertEqual(r.data["stock"], 2)

    def test_favoris(self):
        self.connecter(self.cliente)
        self.client.post("/api/products/favorites/", {"product_id": self.simple.pk}, format="json")
        self.assertTrue(self.client.get(f"/api/products/{self.simple.slug}/").data["is_favorite"])
        self.assertEqual(len(self.client.get("/api/products/favorites/").data), 1)
        self.client.delete(f"/api/products/favorites/{self.simple.pk}/")
        self.assertEqual(len(self.client.get("/api/products/favorites/").data), 0)

    def test_avis_avec_achat_verifie(self):
        self.connecter(self.cliente)
        o = self.commande([{"product_id": self.simple.pk, "quantity": 1}]).data
        for s in ("confirmed", "shipped", "delivered"):
            changer_statut(Order.objects.get(pk=o["id"]), s)
        r = self.client.post(f"/api/products/{self.simple.slug}/reviews/", {"rating": 4, "comment": "Bien"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["verified_purchase"])
        self.client.post(f"/api/products/{self.simple.slug}/reviews/", {"rating": 5}, format="json")  # modification
        data = self.client.get(f"/api/products/{self.simple.slug}/reviews/").data
        self.assertEqual((data["summary"]["count"], data["summary"]["average"]), (1, 5.0))
        self.assertEqual(self.client.post(f"/api/products/{self.simple.slug}/reviews/", {"rating": 6}).status_code, 400)
