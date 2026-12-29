"""Rafraîchit donnees/competences_epci.json.gz depuis BANATIC (export d'environ 80 Mo).

    python outils/maj_competences.py
"""
import datetime
import gzip
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import seance

with tempfile.TemporaryDirectory() as dossier:
    export = os.path.join(dossier, "banatic.xlsx")
    seance.telecharger(seance.BANATIC, export)
    groupements = seance.index_competences(export)

if len(groupements) < 1000:
    sys.exit(f"Seulement {len(groupements)} intercommunalités lues : fichier conservé tel quel.")
os.makedirs(os.path.dirname(seance.COMPETENCES), exist_ok=True)
with gzip.open(seance.COMPETENCES, "wt", encoding="utf-8") as f:
    json.dump({"date": datetime.date.today().isoformat(), "groupements": groupements}, f, ensure_ascii=False)
print(f"{len(groupements)} intercommunalités écrites dans {seance.COMPETENCES}")
