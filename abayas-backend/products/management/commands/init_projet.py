"""Prépare le projet : migrations, tailles, couleurs, catégories. Peut être relancée sans risque.

    python manage.py init_projet           # base prête
    python manage.py init_projet --demo    # + produits, client et commandes de démonstration

Si les variables ADMIN_EMAIL et ADMIN_PASSWORD sont définies (par exemple sur Render),
le compte administrateur est créé automatiquement s'il n'existe pas encore.
Si SEED_CATALOGUE=1 et que la boutique n'a encore aucun produit, le catalogue de départ
(produits, variantes et images) est ajouté une seule fois.
"""
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

from products.preparation import creer_admin, creer_referentiels, peupler_catalogue_si_vide
from users.models import User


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
        self.stdout.write(creer_referentiels() + ", 58 wilayas")
        if opts["demo"]:
            call_command("seed_demo")
        else:
            peupler_catalogue_si_vide()
        message = creer_admin()
        if message:
            self.stdout.write(self.style.SUCCESS(message))
        if not User.objects.filter(is_staff=True).exists():
            self.stdout.write(self.style.WARNING(
                "Aucun administrateur : définissez ADMIN_EMAIL / ADMIN_PASSWORD ou lancez « python manage.py createsuperuser »"
                + (" (ou utilisez admin@abayas.dz en démo)." if opts["demo"] else ".")
            ))
        self.stdout.write(self.style.SUCCESS("Projet prêt."))
