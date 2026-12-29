"""Jetons de la charte : la seule définition des couleurs et des polices.

L'écran, les cartes et le PDF lisent ce fichier. `.streamlit/config.toml` en recopie les
valeurs (Streamlit ne sait pas les importer) ; un test vérifie qu'elles restent identiques.
"""
BLEU = "#043145"
ORANGE = "#f68428"
GRIS = "#9dadb5"
GRIS_CLAIR = "#dae0e3"
FOND = "#ffffff"
# Gris de texte secondaire : le gris de la charte est trop pâle pour être lu sur blanc
TEXTE_DOUX = "#4f6570"

POLICE = "Manrope"


def rvb(couleur):
    """'#043145' -> (4, 49, 69), pour fpdf2."""
    return tuple(int(couleur[i:i + 2], 16) for i in (1, 3, 5))
