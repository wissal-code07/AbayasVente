"""Prépare le projet : migrations, tailles, couleurs, catégories. Peut être relancée sans risque.

    python manage.py init_projet           # base prête
    python manage.py init_projet --demo    # + produits, client et commandes de démonstration
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand

from products.models import Category, Color, Size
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
        if not User.objects.filter(is_staff=True).exists():
            self.stdout.write(self.style.WARNING(
                "Aucun administrateur : créez-en un avec « python manage.py createsuperuser »"
                + (" ou utilisez admin@abayas.dz (démo)." if opts["demo"] else ".")
            ))
        self.stdout.write(self.style.SUCCESS("Projet prêt."))
