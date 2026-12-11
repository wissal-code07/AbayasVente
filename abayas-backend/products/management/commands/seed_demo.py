"""Données de démonstration : produits (avec les images de media/products), variantes,
un administrateur, une cliente, des commandes et un code promo. Mot de passe : Abayas@2025"""
import random
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from orders.models import Coupon, Order, OrderStatusHistory
from orders.services import changer_statut, creer_commande
from products.models import Category, Color, Product, ProductImage, ProductVariant, Review, Size
from users.models import Address, User

MDP = "Abayas@2025"
PRODUITS = [
    ("Abaya Cristal", "عباية كريستال", "Soirée", 8900, 10900, "promo", ["AbayaCristal1.jpg", "AbayaCristal2.jpg"],
     "Abaya de soirée ornée de cristaux, coupe fluide et manches évasées."),
    ("Abaya Blanche Cérémonie", "عباية بيضاء للمناسبات", "Premium", 12500, None, "new",
     ["Abaya_Blanche_Cérémonie.jpg"], "Crêpe premium blanc, finitions dorées, idéale pour les cérémonies."),
    ("Abaya Nuit Impériale", "عباية الليل الإمبراطوري", "Premium", 14900, None, "", 
     ["Abaya_Nuit_Impériale_-_Hayaa_Haute_Couture.jpg"], "Haute couture, broderies ton sur ton et doublure satinée."),
    ("Abaya Dentelle", "عباية دانتيل", "Soirée", 9800, None, "new", ["Dantella_Abaya.jpg"],
     "Empiècements de dentelle sur les manches, tissu léger et respirant."),
    ("Abaya Modest Fashion", "عباية محتشمة", "Moderne", 6500, 7500, "promo", ["modest_fashion.jpg", "modest_fashion_PG26C0t.jpg"],
     "Coupe moderne et confortable pour le quotidien."),
    ("Abaya Noire Brodée", "عباية سوداء مطرزة", "Classique", 7200, None, "", ["noire_Brodé.jpg"],
     "Le grand classique : noir profond et broderies délicates au col."),
    ("Abaya Essentielle", "عباية أساسية", "Classique", 4900, None, "", ["télécharger.jpg"],
     "Une abaya simple et élégante, à porter en toute occasion."),
    ("Abaya Kimono", "عباية كيمونو", "Moderne", 5900, None, "new", ["télécharger_1.jpg"],
     "Style kimono ouvert, ceinture assortie."),
]


class Command(BaseCommand):
    help = "Ajoute des données de démonstration."

    @transaction.atomic
    def handle(self, *args, **opts):
        rng = random.Random(4)
        dossier = Path(settings.MEDIA_ROOT) / "products"
        tailles = list(Size.objects.exclude(name="Unique"))
        couleurs = {c.name: c for c in Color.objects.all()}

        admin, cree = User.objects.get_or_create(email="admin@abayas.dz", defaults=dict(
            first_name="Admin", last_name="Abayas", is_staff=True, is_superuser=True))
        if cree:
            admin.set_password(MDP)
            admin.save()
        cliente, cree = User.objects.get_or_create(email="cliente@abayas.dz", defaults=dict(
            first_name="Amina", last_name="Benali", phone="0555123456"))
        if cree:
            cliente.set_password(MDP)
            cliente.save()
            Address.objects.create(user=cliente, label="Domicile", first_name="Amina", last_name="Benali",
                                   address="12 rue Didouche Mourad", city="Alger Centre", wilaya="Alger",
                                   phone="0555123456")

        produits = []
        for nom, nom_ar, cat, prix, ancien, badge, images, desc in PRODUITS:
            if Product.objects.filter(name=nom).exists():
                produits.append(Product.objects.get(name=nom))
                continue
            p = Product.objects.create(
                name=nom, name_ar=nom_ar, description=desc, category=Category.objects.get(name=cat),
                price=prix, old_price=ancien, badge=badge,
            )
            for i, fichier in enumerate(images):
                chemin = dossier / fichier
                if chemin.exists():
                    img = ProductImage(product=p, is_primary=i == 0, order=i)
                    if settings.CLOUDINARY_URL:  # envoi du fichier vers Cloudinary
                        with chemin.open("rb") as f:
                            img.image.save(fichier, File(f), save=False)
                    else:  # réutilise le fichier déjà présent dans media/products
                        img.image.name = f"products/{fichier}"
                    img.save()
            for coul in rng.sample(list(couleurs), 2):
                for t in tailles[:4]:
                    ProductVariant.objects.create(product=p, size=t, color=couleurs[coul], stock=rng.randint(0, 6))
                    p.sizes.add(t)
                p.colors.add(couleurs[coul])
            p.sync_stock()
            produits.append(p)

        Coupon.objects.get_or_create(code="BIENVENUE10", defaults=dict(type="percent", value=10, min_amount=5000))

        if not Order.objects.filter(user=cliente).exists():
            for i, statut in enumerate(["delivered", "shipped", "pending"]):
                p = produits[i]
                v = p.variants.filter(stock__gt=0).first()
                if not v:
                    continue
                o = creer_commande(cliente, {
                    "items": [{"product_id": p.pk, "quantity": 1, "size": v.size.name, "color": v.color.name}],
                    "shipping_name": "Amina Benali", "shipping_address": "12 rue Didouche Mourad",
                    "shipping_city": "Alger Centre", "shipping_phone": "0555123456", "wilaya_code": 16,
                    "delivery_method": "standard", "payment_method": "cod",
                })
                for s in {"delivered": ["confirmed", "shipped", "delivered"], "shipped": ["confirmed", "shipped"]}.get(statut, []):
                    changer_statut(o, s, user=admin)
                Order.objects.filter(pk=o.pk).update(created_at=timezone.now() - timedelta(days=10 - 4 * i))
            Review.objects.get_or_create(product=produits[0], user=cliente, defaults=dict(
                rating=5, comment="Magnifique, tissu de qualité et livraison rapide.", verified_purchase=True))

        self.stdout.write(self.style.SUCCESS(
            f"Démo : {len(produits)} produits, code promo BIENVENUE10.\n"
            f"Admin : admin@abayas.dz — Cliente : cliente@abayas.dz — mot de passe : {MDP}"
        ))
