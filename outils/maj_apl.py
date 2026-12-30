"""Régénère donnees/apl_generalistes.json.gz depuis le classeur de la DREES.

    pip install openpyxl
    python outils/maj_apl.py [classeur.xlsx]

Sans argument, le classeur est téléchargé. Le dernier millésime est retenu.
"""
import gzip
import io
import json
import re
import sys
from pathlib import Path

import openpyxl
import requests

ADRESSE = ("https://data.drees.solidarites-sante.gouv.fr/api/explore/v2.1/catalog/datasets/"
           "530_l-accessibilite-potentielle-localisee-apl/attachments/"
           "indicateur_d_apl_aux_medecins_generalistes_xlsx")
SORTIE = Path(__file__).resolve().parents[1] / "donnees" / "apl_generalistes.json.gz"


def ville(code):
    """Les arrondissements de Paris, Marseille et Lyon sont rattachés à leur commune."""
    for debut, commune in (("751", "75056"), ("132", "13055"), ("6938", "69123")):
        if code.startswith(debut):
            return commune
    return code


def lire(classeur):
    annee = max(int(n.split()[-1]) for n in classeur.sheetnames if re.fullmatch(r"APL \d{4}", n))
    lignes = classeur[f"APL {annee}"].iter_rows(values_only=True)
    for ligne in lignes:
        if ligne[0] == "Code commune INSEE":
            entetes = [str(c or "").strip() for c in ligne]
            break
    else:
        raise ValueError("en-têtes introuvables")
    if "65 ans" not in entetes[3] or "standardisée" not in entetes[6]:
        raise ValueError(f"colonnes inattendues : {entetes}")

    communes = {}
    for ligne in lignes:
        code, tous, moins65, poids = str(ligne[0] or ""), ligne[2], ligne[3], ligne[6]
        if len(code) != 5 or not all(isinstance(v, (int, float)) for v in (tous, moins65, poids)):
            continue
        # [somme pondérée tous âges, somme pondérée ≤ 65 ans, population standardisée]
        cumul = communes.setdefault(ville(code), [0, 0, 0])
        cumul[0] += tous * poids
        cumul[1] += moins65 * poids
        cumul[2] += poids
    return {"annee": str(annee),
            "communes": {c: [round(a / p, 3), round(b / p, 3), round(p, 1)]
                         for c, (a, b, p) in sorted(communes.items()) if p}}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        source = sys.argv[1]
    else:
        r = requests.get(ADRESSE, timeout=180)
        r.raise_for_status()
        source = io.BytesIO(r.content)
    donnees = lire(openpyxl.load_workbook(source, read_only=True, data_only=True))
    with gzip.open(SORTIE, "wt", encoding="utf-8") as f:
        json.dump(donnees, f, separators=(",", ":"))
    print(f"{len(donnees['communes'])} communes, millésime {donnees['annee']}, "
          f"{SORTIE.stat().st_size // 1024} Ko")
