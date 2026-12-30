"""Arrêtés de catastrophe naturelle (GASPAR, copie ADEME), embarqués dans donnees/.

Grand chiffre : le nombre de reconnaissances dans le territoire. Comparaison : la moyenne par
commune, dans le territoire, son département et la France.
"""
import functools
import gzip
import json
from pathlib import Path

import tuiles
from ui import nombre

FICHIER = Path(__file__).resolve().parent / "donnees" / "catnat.json.gz"
_COLONNES = {"COM": "code_insee", "EPCI": "codes_siren_des_epci",
             "DEP": "code_insee_du_departement", "REG": "code_insee_de_la_region"}


@functools.lru_cache(maxsize=1)
def donnees():
    with gzip.open(FICHIER, "rt", encoding="utf-8") as f:
        return json.load(f)


def _francaise(date):
    annee, mois, jour = date.split("-")
    return f"{jour}/{mois}/{annee}"


def codes(communes, geo):
    """Codes de toutes les communes d'une zone : celles sans arrêté comptent dans la moyenne."""
    if geo == tuiles.FRANCE:
        return communes["code_insee"].astype(str).tolist()
    prefixe, code = geo.split("-", 1)
    return communes[communes[_COLONNES[prefixe]].astype(str) == code]["code_insee"].astype(str).tolist()


def calculer(communes, geos):
    """Tuiles au même format que celles du recensement."""
    source = donnees()
    selections = [codes(communes, geo) for geo in geos]
    depuis, jusqua = source["depuis"], source["jusqua"]
    series = (("Catastrophes naturelles depuis 1982", 0), (f"Catastrophes naturelles depuis {depuis}", 1),
              ("Inondations", 2), ("Sécheresse et argiles", 3), ("Mouvements de terrain", 4))
    resultat = []
    for titre, rang in series:
        totaux = [sum(source["communes"].get(c, [0] * 5)[rang] for c in s) if s else None
                  for s in selections]
        valeurs = [t / len(s) if s else None for t, s in zip(totaux, selections)]
        seule = geos[0].startswith("COM-")
        legende = "arrêtés" if seule else f"reconnaissances communales, {_moyenne(valeurs[0])} par commune"
        resultat.append({"titre": titre, "base": legende, "annee": f"au {_francaise(jusqua)}",
                         "valeurs": valeurs, "format": _moyenne, "nature": "Arrêtés CatNat",
                         "chiffre": None if totaux[0] is None else nombre(totaux[0])})
    return resultat


def _moyenne(v):
    return "non disponible" if v is None else nombre(v, 1)


def dernier(communes, geo):
    """Phrase sur l'arrêté le plus récent du territoire, ou chaîne vide."""
    source = donnees()["communes"]
    lignes = [source[c] for c in codes(communes, geo) if c in source]
    if not lignes:
        return ""
    ligne = max(lignes, key=lambda l: l[5])
    return f"Dernier arrêté : {ligne[6].lower()}, publié le {_francaise(ligne[5])}."
