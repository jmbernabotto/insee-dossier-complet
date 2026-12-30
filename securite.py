"""Délinquance enregistrée par la police et la gendarmerie (SSMSI), embarquée (donnees/).

Grand chiffre : le nombre de faits. Comparaison : le taux pour 1 000 habitants (logements
pour les cambriolages), dans le territoire, son département et la France.
"""
import functools
import gzip
import json
import re
from pathlib import Path

import tuiles
from ui import nombre

FICHIER = Path(__file__).resolve().parent / "donnees" / "delinquance.json.gz"
_ARRONDISSEMENT = re.compile(r"751\d\d|132\d\d|6938\d")


@functools.lru_cache(maxsize=1)
def donnees():
    with gzip.open(FICHIER, "rt", encoding="utf-8") as f:
        return json.load(f)


def _codes_epci(communes, siren):
    return communes[communes["codes_siren_des_epci"].astype(str) == siren]["code_insee"].astype(str)


def zone(source, communes, geo, rang):
    """(faits, habitants, logements, part des habitants estimée) ; faits vaut None si inconnu."""
    inconnu = (None, 0, 0, 0.0)
    if geo == tuiles.FRANCE:
        pop, log, faits = source["france"]
        return faits[rang], pop, log, 0.0
    prefixe, code = geo.split("-", 1)
    if prefixe in ("DEP", "REG"):
        ligne = source["departements" if prefixe == "DEP" else "regions"].get(code)
        return (ligne[2][rang], ligne[0], ligne[1], 0.0) if ligne else inconnu
    if prefixe == "COM":
        ligne = source["communes"].get(code)
        if not ligne or ligne[3] >> rang & 1:  # non diffusé : ni zéro, ni moyenne
            return inconnu
        return ligne[2][rang], ligne[0], ligne[1], 0.0
    # EPCI : somme des communes, les non diffusées comptées à leur moyenne départementale
    lignes = [source["communes"][c] for c in _codes_epci(communes, code)
              if c in source["communes"] and not _ARRONDISSEMENT.fullmatch(c)]
    lignes = [l for l in lignes if l[2][rang] is not None]
    habitants = sum(l[0] for l in lignes)
    if not habitants:
        return inconnu
    estimes = sum(l[0] for l in lignes if l[3] >> rang & 1)
    return (sum(l[2][rang] for l in lignes), habitants, sum(l[1] for l in lignes), estimes / habitants)


def _taux(v):
    return "non disponible" if v is None else nombre(v, 1)


def calculer(communes, geos):
    """Tuiles au même format que celles du recensement."""
    source = donnees()
    resultat = []
    for rang, titre in enumerate(source["indicateurs"]):
        logements = titre.startswith("Cambriolages")
        unite = "logements" if logements else "habitants"
        valeurs, faits_ici, part = [], None, 0.0
        for position, geo in enumerate(geos):
            faits, habitants, parc, estimee = zone(source, communes, geo, rang)
            base = parc if logements else habitants
            valeurs.append(1000 * faits / base if faits is not None and base else None)
            if position == 0:
                faits_ici, part = faits, estimee
        chiffre = None
        if valeurs[0] is None:
            legende = "non diffusé par le SSMSI (trop peu de faits)"
        else:
            chiffre = ("env. " if part else "") + nombre(round(faits_ici))
            legende = f"{_taux(valeurs[0])} pour 1 000 {unite}"
            if part:
                legende += f", estimation ({nombre(100 * part)} % des habitants non diffusés)"
        resultat.append({"titre": titre, "base": legende, "annee": source["annee"], "valeurs": valeurs,
                         "chiffre": chiffre, "format": _taux, "nature": "Délinquance enregistrée"})
    return resultat


def non_diffuses(calcul):
    """Intitulés sans valeur pour le territoire : à signaler, ce ne sont pas des zéros."""
    return [t["titre"] for t in calcul if t["valeurs"][0] is None]
