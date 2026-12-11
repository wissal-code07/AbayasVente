import re
from decimal import Decimal

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile

from abayas_backend.test_utils import MDP, BaseAPITest
from orders.models import Order
from users.models import Address, User


class AuthTests(BaseAPITest):
    def test_inscription_connexion_et_profil(self):
        r = self.client.post("/api/users/register/", {"email": "N@x.dz", "first_name": "N", "last_name": "L",
                             "password": MDP, "password2": MDP}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post("/api/users/login/", {"email": "n@x.dz", "password": MDP}, format="json")
        self.assertEqual(r.data["user"]["email"], "n@x.dz")
        self.assertFalse(r.data["user"]["is_staff"])
        r = self.client.post("/api/users/register/", {"email": "n@x.dz", "first_name": "N", "last_name": "L",
                             "password": MDP, "password2": MDP}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_mot_de_passe_oublie(self):
        r = self.client.post("/api/users/password-reset/", {"email": "inconnu@x.dz"}, format="json")
        self.assertEqual((r.status_code, len(mail.outbox)), (200, 0))
        self.client.post("/api/users/password-reset/", {"email": "c@x.dz"}, format="json")
        uid, token = re.search(r"uid=([^&]+)&token=(\S+)", mail.outbox[0].body).groups()
        r = self.client.post("/api/users/password-reset/confirm/", {"uid": uid, "token": token,
                             "new_password": "Nouveau@2026"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(User.objects.get(email="c@x.dz").check_password("Nouveau@2026"))
        r = self.client.post("/api/users/password-reset/confirm/", {"uid": uid, "token": token,
                             "new_password": "Autre@2026x"}, format="json")
        self.assertEqual(r.status_code, 400)  # lien à usage unique

    def test_adresse_par_defaut(self):
        a1 = Address.objects.create(user=self.cliente, first_name="A", last_name="B", address="x", city="y",
                                    wilaya="Alger", phone="1")
        a2 = Address.objects.create(user=self.cliente, first_name="A", last_name="B", address="x", city="y",
                                    wilaya="Oran", phone="1", is_default=True)
        a1.refresh_from_db()
        self.assertEqual((a1.is_default, a2.is_default), (False, True))
        self.connecter(self.cliente)
        self.client.delete(f"/api/users/addresses/{a2.pk}/")
        a1.refresh_from_db()
        self.assertTrue(a1.is_default)


class AdminTests(BaseAPITest):
    def setUp(self):
        self.connecter(self.cliente)
        for _ in range(3):
            self.commande([{"product_id": self.simple.pk, "quantity": 1}])
        Order.objects.last().status = "cancelled"
        self.connecter(self.admin)

    def test_reserve_au_personnel(self):
        self.connecter(self.cliente)
        self.assertEqual(self.client.get("/api/admin/stats/").status_code, 403)

    def test_statistiques_exactes(self):
        o = Order.objects.order_by("id").last()
        self.client.patch(f"/api/admin/orders/{o.pk}/", {"status": "cancelled"}, format="json")
        r = self.client.get("/api/admin/stats/?period=7").data
        self.assertEqual(r["orders"]["value"], 2)
        self.assertEqual(Decimal(r["revenue"]["value"]), 10800)
        self.assertEqual(Decimal(r["avgOrder"]["value"]), 5400)
        self.assertEqual(r["cancelled"], 1)
        self.assertEqual(r["top_products"][0]["quantity"], 2)
        self.assertEqual(len(self.client.get("/api/admin/revenue/?period=7").data), 7)
        self.assertEqual(r["low_stock_count"], 2)  # stock 1 (simple) et 0 (variée)

    def test_listes_non_tronquees(self):
        r = self.client.get("/api/admin/orders/?page_size=1000")
        self.assertEqual(r.data["count"], 3)
        self.assertEqual(len(r.data["results"]), 3)

    def test_modification_partielle_conserve_tailles_et_couleurs(self):
        self.client.patch(f"/api/admin/products/{self.variee.pk}/", {"price": "9000"}, format="json")
        self.variee.refresh_from_db()
        self.assertEqual(self.variee.sizes.count(), 2)
        self.assertEqual(self.variee.colors.count(), 1)
        self.assertEqual(self.variee.variants.count(), 2)

    def test_variantes_et_stock(self):
        r = self.client.patch(f"/api/admin/products/{self.simple.pk}/", {"variants": [
            {"size": self.m.pk, "color": self.blanc.pk, "stock": 4},
            {"size": self.l.pk, "color": self.blanc.pk, "stock": 1}]}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["stock"], 5)
        self.assertEqual(len(r.data["sizes"]), 2)

    def test_desactivation_client_avec_valeur_texte(self):
        r = self.client.patch(f"/api/admin/users/{self.cliente.pk}/toggle/", {"is_active": "false"})
        self.assertFalse(r.data["is_active"])
        self.assertEqual(r.data["orders_count"], 3)

    def test_export_csv(self):
        r = self.client.get("/api/admin/orders/export/")
        contenu = r.content.decode("utf-8-sig")
        self.assertIn("N° commande;Date", contenu)
        self.assertEqual(len(contenu.strip().splitlines()), 4)

    def test_envoi_de_plusieurs_images(self):
        png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
               b"\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")
        fichiers = [SimpleUploadedFile(f"i{i}.png", png, content_type="image/png") for i in range(2)]
        with self.settings(MEDIA_ROOT="/tmp/test_media"):
            r = self.client.post(f"/api/admin/products/{self.simple.pk}/images/", {"images": fichiers}, format="multipart")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(r.data), 2)
        self.assertEqual(sum(1 for i in r.data if i["is_primary"]), 1)
