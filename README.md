# Abayas Vente — Backend (API Django)

API REST de la boutique [Abayas Vente](https://github.com/wissal-code07/Abayas-Vente) (frontend React).

## Démarrage rapide

Prérequis : **Python 3.10+**.

- **Windows** : double-cliquez sur `demarrer.bat`
- **macOS / Linux** : `./demarrer.sh`

Ou à la main :

```bash
cd abayas-backend
python -m venv venv
venv\Scripts\activate            # macOS / Linux : source venv/bin/activate
pip install -r requirements.txt
python manage.py init_projet --demo   # --demo : produits, admin et cliente de démonstration
python manage.py runserver
```

API : http://127.0.0.1:8000/api/ — administration Django : http://127.0.0.1:8000/admin/

Comptes de démonstration (`--demo`, mot de passe `Abayas@2025`) : `admin@abayas.dz` et `cliente@abayas.dz`.
Code promo de démonstration : `BIENVENUE10`. Sinon, créez un admin avec `python manage.py createsuperuser`.

## Configuration

Tout est facultatif en local. Copiez `abayas-backend/.env.example` en `.env` pour :
- **PostgreSQL** : `DATABASE_URL`
- **Images sur Cloudinary** : `CLOUDINARY_URL` (indispensable sur Render, dont le disque est effacé à chaque déploiement)
- **E-mails** : `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (sinon ils s'affichent dans la console)
- **Paiement CIB / Edahabia** : `CHARGILY_SECRET_KEY` et `CHARGILY_MODE` ([Chargily Pay](https://chargily.com)). Sans clé, le paiement par carte est masqué.

## Déploiement sur Render

- Root directory : `abayas-backend` — Build command : `./build.sh` — Start command : `gunicorn abayas_backend.wsgi`
- Variables : `SECRET_KEY`, `DATABASE_URL`, `CLOUDINARY_URL`, `FRONTEND_URL`, `BACKEND_URL`, `ALLOWED_HOSTS`,
  `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `SEED_CATALOGUE`
- **Base de données** : sans `DATABASE_URL`, Django utilise un fichier SQLite effacé à chaque redéploiement.
  Créez une base PostgreSQL (par exemple gratuite sur [Neon](https://neon.com)) et collez son adresse
  de connexion dans `DATABASE_URL`.
- Après chaque `migrate` (donc aussi avec la commande de build classique de Render), si `ADMIN_EMAIL` ou
  `SEED_CATALOGUE` est défini, la boutique est préparée automatiquement.
- `./build.sh` applique les migrations, ajoute tailles, couleurs, catégories et wilayas, puis crée
  l'administrateur défini par `ADMIN_EMAIL` / `ADMIN_PASSWORD` s'il n'existe pas encore (aucun shell nécessaire).
- Avec `SEED_CATALOGUE=1`, une boutique vide reçoit une seule fois le catalogue de départ : 11 abayas réparties
  dans les 4 catégories, avec leurs images, tailles, couleurs et stocks (aucun compte de démonstration).
- Sans Cloudinary, Django sert lui-même les images ; celles ajoutées depuis l'administration sont alors perdues
  au prochain redéploiement (le disque de Render est effacé) : définissez `CLOUDINARY_URL` pour les conserver.

## Fonctionnalités

- Catalogue : recherche, filtres, variantes taille / couleur avec stock propre, avis clients, favoris
- Commandes : contrôle du stock dans une transaction (pas de survente), livraison selon la wilaya (58 wilayas,
  tarifs modifiables), codes promo, historique et transitions de statut, e-mails, paiement Chargily
- Administration : statistiques exactes par période, alerte de stock bas, export CSV, envoi de plusieurs images,
  gestion des catégories, couleurs, tailles, codes promo, tarifs de livraison et avis

## Tests

```bash
cd abayas-backend && python manage.py test
```
