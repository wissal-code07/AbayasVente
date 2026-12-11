"""Préparation de la boutique : référentiels, catalogue de départ et administrateur.

Utilisée par « python manage.py init_projet » et, en production, automatiquement après
« python manage.py migrate » quand ADMIN_EMAIL ou SEED_CATALOGUE sont définis
(ainsi la commande de build habituelle de Render suffit).
"""
import os

from django.core.management import call_command

TAILLES = ["S", "M", "L", "XL", "XXL", "Unique"]
COULEURS = [("Noir", "أسود", "#111111"), ("Blanc", "أبيض", "#f7f5f0"), ("Beige", "بيج", "#d9c4a5"),
            ("Bordeaux", "خمري", "#6d1a2a"), ("Bleu nuit", "أزرق داكن", "#1c2541"), ("Vert", "أخضر", "#2f5d50"),
            ("Gris", "رمادي", "#8a8a8a"), ("Rose poudré", "وردي", "#e8c4c4")]
CATEGORIES = [("Classique", "كلاسيكية"), ("Soirée", "سهرة"), ("Moderne", "عصرية"), ("Premium", "فاخرة")]


def _oui(nom):
    return os.environ.get(nom, "").strip().lower() in ("1", "true", "oui", "yes")


def creer_referentiels():
    from products.models import Category, Color, Size
    for i, nom in enumerate(TAILLES):
        Size.objects.get_or_create(name=nom, defaults={"order": i})
    for nom, ar, hexa in COULEURS:
        Color.objects.get_or_create(name=nom, defaults={"name_ar": ar, "hex": hexa})
    for nom, ar in CATEGORIES:
        if not Category.objects.filter(name__iexact=nom).exists():
            Category.objects.create(name=nom, name_ar=ar)
    return f"✔ Référentiels : {Size.objects.count()} tailles, {Color.objects.count()} couleurs, {Category.objects.count()} catégories"


def peupler_catalogue_si_vide():
    """Ajoute le catalogue de départ une seule fois, si SEED_CATALOGUE=1 et qu'il n'y a aucun produit."""
    from products.models import Product
    if _oui("SEED_CATALOGUE") and not Product.objects.exists():
        call_command("seed_demo", catalogue=True)
        return True
    return False


def creer_admin():
    """Crée l'administrateur défini par ADMIN_EMAIL / ADMIN_PASSWORD, sans jamais l'écraser."""
    from users.models import User
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    mot_de_passe = os.environ.get("ADMIN_PASSWORD", "")
    if not email or not mot_de_passe:
        return None
    if User.objects.filter(email__iexact=email).exists():
        return f"✔ Administrateur {email} déjà présent"
    User.objects.create_superuser(
        email=email, password=mot_de_passe,
        first_name=os.environ.get("ADMIN_FIRST_NAME", "Admin"),
        last_name=os.environ.get("ADMIN_LAST_NAME", "Abayas"),
    )
    return f"✔ Administrateur {email} créé"


def preparation_auto_active():
    return bool(os.environ.get("ADMIN_EMAIL")) or _oui("SEED_CATALOGUE")


def apres_migration(sender, **kwargs):
    """Signal post_migrate : prépare la boutique en production (une fois toutes les migrations appliquées)."""
    if not preparation_auto_active():
        return
    print(creer_referentiels())
    peupler_catalogue_si_vide()
    message = creer_admin()
    if message:
        print(message)
