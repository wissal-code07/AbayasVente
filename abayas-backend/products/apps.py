from django.apps import AppConfig
from django.db.models.signals import post_migrate


class ProductsConfig(AppConfig):
    name = 'products'

    def ready(self):
        from .preparation import apres_migration
        # Après « migrate » : référentiels, catalogue de départ et administrateur (si configurés)
        post_migrate.connect(apres_migration, sender=self, dispatch_uid="abayas_preparation")
