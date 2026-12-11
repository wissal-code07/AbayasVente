from decimal import Decimal
from unittest import mock

from django.core import mail
from django.test import override_settings

from abayas_backend.test_utils import BaseAPITest
from orders.models import Coupon, Order
from products.models import Product, ProductVariant


class CommandeTests(BaseAPITest):
    def setUp(self):
        self.connecter(self.cliente)

    def test_commande_calcule_tout_cote_serveur_et_decremente_le_stock(self):
        with self.captureOnCommitCallbacks(execute=True):
            r = self.commande([{"product_id": self.simple.pk, "quantity": 2}])
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Decimal(r.data["subtotal"]), 10000)
        self.assertEqual(Decimal(r.data["delivery_price"]), 400)  # Alger, domicile
        self.assertEqual(Decimal(r.data["total"]), 10400)
        self.assertEqual(r.data["shipping_wilaya"], "Alger")
        self.simple.refresh_from_db()
        self.assertEqual(self.simple.stock, 1)
        self.assertEqual(len(r.data["history"]), 1)
        self.assertEqual(len(mail.outbox), 1)  # confirmation au client

    def test_stock_insuffisant_refuse_sans_rien_enregistrer(self):
        r = self.commande([{"product_id": self.simple.pk, "quantity": 1},
                           {"product_id": self.variee.pk, "quantity": 5, "size": "M", "color": "Noir"}])
        self.assertEqual(r.status_code, 400)
        self.assertIn("Stock insuffisant", str(r.data))
        self.assertEqual(Order.objects.count(), 0)
        self.simple.refresh_from_db()
        self.assertEqual(self.simple.stock, 3)  # transaction annulée

    def test_stock_par_variante(self):
        r = self.commande([{"product_id": self.variee.pk, "quantity": 1, "size": "L", "color": "Noir"}])
        self.assertEqual(r.status_code, 400)  # L/Noir épuisée
        r = self.commande([{"product_id": self.variee.pk, "quantity": 2, "size": "M", "color": "Noir"}])
        self.assertEqual(r.status_code, 201, r.data)
        self.v_m.refresh_from_db()
        self.variee.refresh_from_db()
        self.assertEqual((self.v_m.stock, self.variee.stock), (0, 0))

    def test_taille_inexistante_refusee(self):
        r = self.commande([{"product_id": self.variee.pk, "quantity": 1, "size": "XXL", "color": "Noir"}])
        self.assertEqual(r.status_code, 400)

    def test_lignes_identiques_regroupees_pour_le_controle_du_stock(self):
        r = self.commande([{"product_id": self.simple.pk, "quantity": 2},
                           {"product_id": self.simple.pk, "quantity": 2}])
        self.assertEqual(r.status_code, 400)

    def test_annulation_client_retablit_le_stock(self):
        r = self.commande([{"product_id": self.variee.pk, "quantity": 1, "size": "M", "color": "Noir"}])
        r2 = self.client.post(f"/api/orders/{r.data['id']}/cancel/")
        self.assertEqual(r2.status_code, 200)
        self.v_m.refresh_from_db()
        self.assertEqual(self.v_m.stock, 2)
        self.assertEqual(self.client.post(f"/api/orders/{r.data['id']}/cancel/").status_code, 400)

    def test_nom_de_wilaya_accepte_pour_compatibilite(self):
        r = self.commande([{"product_id": self.simple.pk, "quantity": 1}], wilaya_code=None, shipping_wilaya="Tamanrasset")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Decimal(r.data["delivery_price"]), 1200)

    def test_code_promo(self):
        Coupon.objects.create(code="ETE20", type="percent", value=20, min_amount=4000, max_uses=1)
        q = self.client.post("/api/orders/quote/", {"subtotal": 5000, "wilaya_code": 16,
                             "delivery_method": "express", "coupon_code": "ete20"}, format="json")
        self.assertEqual((Decimal(q.data["discount"]), Decimal(q.data["total"])), (1000, 4700))
        r = self.commande([{"product_id": self.simple.pk, "quantity": 1}], coupon_code="ETE20")
        self.assertEqual(Decimal(r.data["discount"]), 1000)
        r = self.commande([{"product_id": self.simple.pk, "quantity": 1}], coupon_code="ETE20")
        self.assertEqual(r.status_code, 400)  # utilisations épuisées

    def test_carte_refusee_si_paiement_non_configure(self):
        r = self.commande([{"product_id": self.simple.pk, "quantity": 1}], payment_method="card")
        self.assertEqual(r.status_code, 400)


class StatutTests(BaseAPITest):
    def setUp(self):
        self.connecter(self.cliente)
        self.order = self.commande([{"product_id": self.simple.pk, "quantity": 1}]).data
        self.connecter(self.admin)

    def patch(self, **data):
        return self.client.patch(f"/api/admin/orders/{self.order['id']}/", data, format="json")

    def test_transitions_controlees_et_ventes_comptees(self):
        self.assertEqual(self.patch(status="delivered").status_code, 400)  # pending → delivered interdit
        for s in ("confirmed", "shipped"):
            self.assertEqual(self.patch(status=s).status_code, 200)
        r = self.patch(status="delivered", tracking_number="YAL-123")
        self.assertEqual((r.data["status"], r.data["tracking_number"], r.data["payment_status"]),
                         ("delivered", "YAL-123", "paid"))
        self.assertEqual(self.patch(status="pending").status_code, 400)  # livrée = finale
        self.simple.refresh_from_db()
        self.assertEqual(self.simple.sold, 1)
        self.assertEqual(len(r.data["history"]), 4)

    def test_admin_ne_peut_pas_modifier_les_montants(self):
        self.patch(total="1")
        self.assertEqual(Order.objects.get().total, Decimal("5400"))

    def test_annulation_admin_retablit_le_stock(self):
        self.patch(status="cancelled")
        self.simple.refresh_from_db()
        self.assertEqual(self.simple.stock, 3)


@override_settings(CHARGILY_SECRET_KEY="test_sk_x", FRONTEND_URL="http://f", BACKEND_URL="http://b")
class PaiementTests(BaseAPITest):
    def test_checkout_puis_webhook_signe(self):
        import hashlib, hmac, json
        self.connecter(self.cliente)
        faux = mock.MagicMock()
        faux.__enter__.return_value.read.return_value = json.dumps(
            {"id": "chk_1", "checkout_url": "https://pay.chargily.net/test/checkout/chk_1"}).encode()
        with mock.patch("urllib.request.urlopen", return_value=faux):
            r = self.commande([{"product_id": self.simple.pk, "quantity": 1}], payment_method="card")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["payment_url"].endswith("chk_1"))

        corps = json.dumps({"type": "checkout.paid", "data": {"id": "chk_1", "metadata": {"order_id": r.data["id"]}}}).encode()
        self.assertEqual(self.client.post("/api/orders/payment/webhook/", corps, content_type="application/json",
                                          HTTP_SIGNATURE="mauvaise").status_code, 403)
        sig = hmac.new(b"test_sk_x", corps, hashlib.sha256).hexdigest()
        self.client.post("/api/orders/payment/webhook/", corps, content_type="application/json", HTTP_SIGNATURE=sig)
        o = Order.objects.get()
        self.assertEqual((o.payment_status, o.status), ("paid", "confirmed"))
