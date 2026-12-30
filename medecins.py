"""Accès aux médecins généralistes : indicateur APL de la DREES, embarqué (donnees/).

L'APL d'un territoire est la moyenne de ses communes pondérée par la population standardisée,
comme le demande la DREES.
"""
import functools
import gzip
import json
from pathlib import Path

import tuiles
from ui import nombre

FICHIER = Path(__file__).resolve().parent / "donnees" / "apl_generalistes.json.gz"
_COLONNES = {"COM": "code_insee", "EPCI": "codes_siren_des_epci",
             "DEP": "code_insee_du_departement", "REG": "code_insee_de_la_region"}
_SERIES = (("Accès aux médecins généralistes", "consultations par habitant et par an, médecins de 65 ans ou moins", 1),
           ("Accès, tous âges de médecins", "consultations par habitant et par an", 0))


@functools.lru_cache(maxsize=1)
def donnees():
    with gzip.open(FICHIER, "rt", encoding="utf-8") as f:
        return json.load(f)


def codes(communes, geo):
    """Codes des communes d'une zone ; None pour la France entière."""
    if geo == tuiles.FRANCE:
        return None
    prefixe, code = geo.split("-", 1)
    if prefixe == "COM":
        return [code]
    return communes[communes[_COLONNES[prefixe]].astype(str) == code]["code_insee"].astype(str).tolist()


def moyenne(valeurs, selection, serie):
    """Moyenne pondérée ; None si aucune commune de la sélection n'est renseignée."""
    lignes = valeurs.values() if selection is None else [valeurs[c] for c in selection if c in valeurs]
    poids = sum(v[2] for v in lignes)
    return sum(v[serie] * v[2] for v in lignes) / poids if poids else None


def _un_chiffre(v):
    return "non disponible" if v is None else nombre(v, 1)


def calculer(communes, geos):
    """Deux tuiles au même format que celles du recensement."""
    source = donnees()
    selections = [codes(communes, geo) for geo in geos]
    resultat = []
    for titre, base, serie in _SERIES:
        valeurs = [moyenne(source["communes"], s, serie) for s in selections]
        resultat.append({"titre": titre, "base": base, "annee": source["annee"], "valeurs": valeurs,
                         "format": _un_chiffre, "nature": "Médecins (APL DREES)"})
    return resultat
