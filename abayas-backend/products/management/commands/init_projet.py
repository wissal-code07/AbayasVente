"""Prépare le projet : migrations, tailles, couleurs, catégories. Peut être relancée sans risque.

    python manage.py init_projet           # base prête
    python manage.py init_projet --demo    # + produits, client et commandes de démonstration

Si les variables ADMIN_EMAIL et ADMIN_PASSWORD sont définies (par exemple sur Render),
le compte administrateur est créé automatiquement s'il n'existe pas encore.
Si SEED_CATALOGUE=1 et que la boutique n'a encore aucun produit, le catalogue de départ
(produits, variantes et images) est ajouté une seule fois.
"""
import os

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

from products.models import Category, Color, Product, Size
from users.models import User

TAILLES = ["S", "M", "L", "XL", "XXL", "Unique"]
COULEURS = [("Noir", "أسود", "#111111"), ("Blanc", "أبيض", "#f7f5f0"), ("Beige", "بيج", "#d9c4a5"),
            ("Bordeaux", "خمري", "#6d1a2a"), ("Bleu nuit", "أزرق داكن", "#1c2541"), ("Vert", "أخضر", "#2f5d50"),
            ("Gris", "رمادي", "#8a8a8a"), ("Rose poudré", "وردي", "#e8c4c4")]
CATEGORIES = [("Classique", "كلاسيكية"), ("Soirée", "سهرة"), ("Moderne", "عصرية"), ("Premium", "فاخرة")]


class Command(BaseCommand):
    help = "Initialise la base (migrations et référentiels)."

    def add_arguments(self, parser):
        parser.add_argument("--demo", action="store_true", help="Ajoute aussi des données de démonstration.")

    def handle(self, *args, **opts):
        moteur = settings.DATABASES["default"]["ENGINE"]
        if "sqlite" in moteur and not settings.DEBUG:
            self.stdout.write(self.style.WARNING(
                "⚠ Aucune DATABASE_URL : la base SQLite sera effacée à chaque redéploiement. "
                "Ajoutez une base PostgreSQL (variable DATABASE_URL)."
            ))
        call_command("migrate", interactive=False, verbosity=0)
        self.stdout.write("✔ Base de données à jour")
        for i, nom in enumerate(TAILLES):
            Size.objects.get_or_create(name=nom, defaults={"order": i})
        for nom, ar, hexa in COULEURS:
            Color.objects.get_or_create(name=nom, defaults={"name_ar": ar, "hex": hexa})
        for nom, ar in CATEGORIES:
            if not Category.objects.filter(name__iexact=nom).exists():
                Category.objects.create(name=nom, name_ar=ar)
        self.stdout.write(f"✔ Référentiels : {Size.objects.count()} tailles, {Color.objects.count()} couleurs, "
                          f"{Category.objects.count()} catégories, 58 wilayas")
        if opts["demo"]:
            call_command("seed_demo")
        elif os.environ.get("SEED_CATALOGUE", "").lower() in ("1", "true", "oui") and not Product.objects.exists():
            call_command("seed_demo", catalogue=True)
        self.creer_admin()
        if not User.objects.filter(is_staff=True).exists():
            self.stdout.write(self.style.WARNING(
                "Aucun administrateur : créez-en un avec « python manage.py createsuperuser »"
                + (" ou utilisez admin@abayas.dz (démo)." if opts["demo"] else ".")
            ))
        self.stdout.write(self.style.SUCCESS("Projet prêt."))

    def creer_admin(self):
        """Crée l'administrateur à partir des variables d'environnement, sans jamais l'écraser."""
        email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
        mot_de_passe = os.environ.get("ADMIN_PASSWORD", "")
        if not email or not mot_de_passe:
            return
        if User.objects.filter(email__iexact=email).exists():
            self.stdout.write(f"✔ Administrateur {email} déjà présent")
            return
        User.objects.create_superuser(
            email=email, password=mot_de_passe,
            first_name=os.environ.get("ADMIN_FIRST_NAME", "Admin"),
            last_name=os.environ.get("ADMIN_LAST_NAME", "Abayas"),
        )
        self.stdout.write(self.style.SUCCESS(f"✔ Administrateur {email} créé"))
