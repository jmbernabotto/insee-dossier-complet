"""Régénère donnees/catnat.json.gz : arrêtés de catastrophe naturelle par commune.

Source : base GASPAR, dans la copie publiée par l'ADEME (TACCT) sur data.gouv.fr.

    pip install pandas
    python outils/maj_catnat.py [catnat.csv]

Sans argument, la dernière version du fichier est téléchargée.
"""
import gzip
import io
import json
import sys
from pathlib import Path

import pandas as pd
import requests

JEU = "https://www.data.gouv.fr/api/1/datasets/6a5e184acb4c14a07ce07f65/"
SORTIE = Path(__file__).resolve().parents[1] / "donnees" / "catnat.json.gz"
# Colonnes du fichier, qui n'a pas de ligne d'en-têtes
CODE, PERIL, ARRETE = 1, 12, 15
FAMILLES = (("Inondations",), ("Sécheresse", "Retrait-gonflement des argiles"), ("Mouvements de terrain",))


def ville(code):
    """Les arrondissements de Paris, Marseille et Lyon sont rattachés à leur commune."""
    for debut, commune in (("751", "75056"), ("132", "13055"), ("6938", "69123")):
        if code.startswith(debut):
            return commune
    return code


def lire(source, depuis=2016):
    table = pd.read_csv(source, sep=";", header=None, dtype=str)
    if table.shape[1] != 16 or not table[ARRETE].str.match(r"\d{4}-\d\d-\d\d").all():
        raise ValueError("format inattendu du fichier")
    table[CODE] = table[CODE].map(ville)
    table = table.sort_values(ARRETE)
    communes = {}
    for code, lignes in table.groupby(CODE):
        derniere = lignes.iloc[-1]
        communes[code] = [len(lignes), int((lignes[ARRETE] >= str(depuis)).sum()),
                          *(int(lignes[PERIL].isin(f).sum()) for f in FAMILLES),
                          derniere[ARRETE][:10], derniere[PERIL]]
    return {"jusqua": table[ARRETE].max()[:10], "depuis": depuis, "communes": communes}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        source = sys.argv[1]
    else:
        ressources = requests.get(JEU, timeout=60).json()["resources"]
        adresse = next(r["url"] for r in ressources if r["title"] == "catnat.csv")
        r = requests.get(adresse, timeout=600)
        r.raise_for_status()
        source = io.BytesIO(r.content)
    donnees = lire(source)
    with gzip.open(SORTIE, "wt", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(donnees['communes'])} communes, arrêtés jusqu'au {donnees['jusqua']}, "
          f"{SORTIE.stat().st_size // 1024} Ko")
