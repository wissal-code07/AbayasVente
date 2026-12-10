"""Ajoute les 58 wilayas avec des tarifs de livraison par défaut (modifiables par l'admin)."""

from django.db import migrations

# code, nom, nom arabe, zone
WILAYAS = [
    (1, "Adrar", "أدرار", "grand_sud"), (2, "Chlef", "الشلف", "nord"), (3, "Laghouat", "الأغواط", "sud"),
    (4, "Oum El Bouaghi", "أم البواقي", "hauts_plateaux"), (5, "Batna", "باتنة", "hauts_plateaux"),
    (6, "Béjaïa", "بجاية", "nord"), (7, "Biskra", "بسكرة", "sud"), (8, "Béchar", "بشار", "grand_sud"),
    (9, "Blida", "البليدة", "centre"), (10, "Bouira", "البويرة", "nord"), (11, "Tamanrasset", "تمنراست", "grand_sud"),
    (12, "Tébessa", "تبسة", "hauts_plateaux"), (13, "Tlemcen", "تلمسان", "nord"), (14, "Tiaret", "تيارت", "hauts_plateaux"),
    (15, "Tizi Ouzou", "تيزي وزو", "nord"), (16, "Alger", "الجزائر", "centre"), (17, "Djelfa", "الجلفة", "hauts_plateaux"),
    (18, "Jijel", "جيجل", "nord"), (19, "Sétif", "سطيف", "hauts_plateaux"), (20, "Saïda", "سعيدة", "hauts_plateaux"),
    (21, "Skikda", "سكيكدة", "nord"), (22, "Sidi Bel Abbès", "سيدي بلعباس", "nord"), (23, "Annaba", "عنابة", "nord"),
    (24, "Guelma", "قالمة", "nord"), (25, "Constantine", "قسنطينة", "nord"), (26, "Médéa", "المدية", "nord"),
    (27, "Mostaganem", "مستغانم", "nord"), (28, "M'Sila", "المسيلة", "hauts_plateaux"), (29, "Mascara", "معسكر", "nord"),
    (30, "Ouargla", "ورقلة", "sud"), (31, "Oran", "وهران", "nord"), (32, "El Bayadh", "البيض", "sud"),
    (33, "Illizi", "إليزي", "grand_sud"), (34, "Bordj Bou Arréridj", "برج بوعريريج", "hauts_plateaux"),
    (35, "Boumerdès", "بومرداس", "centre"), (36, "El Tarf", "الطارف", "nord"), (37, "Tindouf", "تندوف", "grand_sud"),
    (38, "Tissemsilt", "تيسمسيلت", "hauts_plateaux"), (39, "El Oued", "الوادي", "sud"), (40, "Khenchela", "خنشلة", "hauts_plateaux"),
    (41, "Souk Ahras", "سوق أهراس", "nord"), (42, "Tipaza", "تيبازة", "centre"), (43, "Mila", "ميلة", "nord"),
    (44, "Aïn Defla", "عين الدفلى", "nord"), (45, "Naâma", "النعامة", "sud"), (46, "Aïn Témouchent", "عين تموشنت", "nord"),
    (47, "Ghardaïa", "غرداية", "sud"), (48, "Relizane", "غليزان", "nord"), (49, "Timimoun", "تيميمون", "grand_sud"),
    (50, "Bordj Badji Mokhtar", "برج باجي مختار", "grand_sud"), (51, "Ouled Djellal", "أولاد جلال", "sud"),
    (52, "Béni Abbès", "بني عباس", "grand_sud"), (53, "In Salah", "عين صالح", "grand_sud"),
    (54, "In Guezzam", "عين قزام", "grand_sud"), (55, "Touggourt", "تقرت", "sud"), (56, "Djanet", "جانت", "grand_sud"),
    (57, "El M'Ghair", "المغير", "sud"), (58, "El Meniaa", "المنيعة", "sud"),
]

# domicile, express, bureau/relais, délai
TARIFS = {
    "centre": (400, 700, 300, "24-48 h"),
    "nord": (600, 900, 400, "2-3 jours"),
    "hauts_plateaux": (700, 1000, 450, "2-4 jours"),
    "sud": (900, 1300, 600, "3-5 jours"),
    "grand_sud": (1200, 1700, 800, "4-7 jours"),
}


def ajouter(apps, schema_editor):
    Wilaya = apps.get_model("orders", "Wilaya")
    for code, nom, nom_ar, zone in WILAYAS:
        dom, exp, relais, delai = TARIFS[zone]
        Wilaya.objects.update_or_create(code=code, defaults=dict(
            name=nom, name_ar=nom_ar, standard_price=dom, express_price=exp,
            relay_price=relais, delay_days=delai,
        ))


class Migration(migrations.Migration):
    dependencies = [("orders", "0002_wilayas_coupons_paiement_historique")]
    operations = [migrations.RunPython(ajouter, migrations.RunPython.noop)]
