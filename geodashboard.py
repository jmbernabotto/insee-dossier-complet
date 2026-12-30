"""Liens vers les tableaux de bord publics de geodashboard.fr pour un territoire.

Simples liens : aucune donnée n'est extraite du site (son API est réservée à ses abonnés).
"""
ADRESSE = "https://geodashboard.fr/dashboard?theme={theme}&echelle={echelle}&territoire={code}"

ECHELLES = {"communes": "com", "EPCI": "epci", "intercommunalites": "epci",
            "departements": "dep", "regions": "reg"}

# Identifiants repris du plan du site
THEMES = (
    ("Portrait", "portrait-territorial"), ("Emploi", "emploi"), ("Habitat", "habitat"),
    ("Santé", "sante"), ("Social", "social"), ("Éducation", "education"),
    ("Mobilité", "mobilite"), ("Équipements", "equipements"), ("Économie", "tissu-eco"),
    ("Finances", "finances-locales"), ("Sécurité", "securite"), ("Environnement", "environnement"),
    ("Risques", "risques"), ("Élections", "elections"),
)

_REGIONS_OUTRE_MER = {"01", "02", "03", "04", "06"}


def couvert(code, kind):
    """Le site ne couvre que la France métropolitaine."""
    if kind == "regions":
        return str(code) not in _REGIONS_OUTRE_MER
    return not str(code).startswith(("97", "98"))


def liens(code, kind):
    """[(thème, adresse)], vide si le territoire n'est pas couvert."""
    if kind not in ECHELLES or not couvert(code, kind):
        return []
    return [(nom, ADRESSE.format(theme=theme, echelle=ECHELLES[kind], code=code)) for nom, theme in THEMES]


def markdown(code, kind):
    return " · ".join(f"[{nom}]({url})" for nom, url in liens(code, kind))
