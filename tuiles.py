"""Tuiles emploi, logement et déplacements, calculées depuis le recensement (API Melodi).

Chaque tuile est une part (%) : le territoire, son département et la France au même millésime.
Une cellule absente donne « non disponible », jamais une estimation.
"""
import time

import requests

from ui import escape, nombre

MELODI = "https://api.insee.fr/melodi/data"
FRANCE = "FRANCE-F"  # France hors Mayotte, comme le dossier complet de l'INSEE
PREFIXES = {"communes": "COM", "EPCI": "EPCI", "intercommunalites": "EPCI",
            "departements": "DEP", "regions": "REG"}

_LOGEMENT_TOTAL = {d: "_T" for d in ("CARS", "BUILD_END", "NRG_SRC", "TDW", "CARPARK", "NOR", "L_STAY")}
JEUX = {
    "emploi": ("DS_RP_EMPLOI_LR_PRINC", {"SEX": "_T", "EDUC": "_T", "AGE": "Y15T64"}),
    "logement": ("DS_RP_LOGEMENT_PRINC", {**_LOGEMENT_TOTAL, "RP_MEASURE": "DWELLINGS"}),
    "trajets": ("DS_RP_NAVETTES_PRINC", {"AGE": "Y_GE15"}),
}


def _emploi(statut):
    return {"EMPSTA_ENQ": statut}


def _logement(occupation="_T", statut="_T"):
    return {"OCS": occupation, "TSH": statut}


def _trajet(transport="_T", lieu="_T"):
    return {"TRANS": transport, "WORK_AREA": lieu}


# (jeu, titre, population de référence, numérateur, dénominateur)
TUILES = (
    ("emploi", "Taux de chômage", "des actifs de 15 à 64 ans", _emploi("2"), _emploi("1T2")),
    ("emploi", "Taux d'activité", "des 15 à 64 ans", _emploi("1T2"), _emploi("_T")),
    ("emploi", "Taux d'emploi", "des 15 à 64 ans", _emploi("1"), _emploi("_T")),
    ("logement", "Ménages propriétaires", "des résidences principales",
     _logement("DW_MAIN", "100"), _logement("DW_MAIN")),
    ("logement", "Logements vacants", "des logements", _logement("DW_VAC"), _logement()),
    ("logement", "Résidences secondaires", "des logements (occasionnels compris)",
     _logement("DW_SEC_DW_OCC"), _logement()),
    ("trajets", "En voiture au travail", "des actifs occupés", _trajet("5"), _trajet()),
    ("trajets", "En transports en commun", "des actifs occupés", _trajet("6"), _trajet()),
    ("trajets", "Travaillent hors de leur commune", "des actifs occupés",
     _trajet(lieu="20_30"), _trajet()),
)


def zones(code, kind, departement=None):
    """[(désignation affichée, code Melodi)] : le territoire puis ses repères."""
    liste = [("Ce territoire", f"{PREFIXES[kind]}-{code}")]
    if departement:
        liste.append((f"Département {departement}", f"DEP-{departement}"))
    liste.append(("France", FRANCE))
    return liste


def charger(jeu, geos, cle_insee=None):
    """Observations d'un jeu du recensement pour ces territoires."""
    identifiant, filtres = JEUX[jeu]
    return interroger(identifiant, geos, list(filtres.items()), cle_insee)


def interroger(identifiant, geos, filtres, cle_insee=None):
    """Observations d'un jeu Melodi. Lève une erreur si l'API ne répond pas."""
    entetes = {"Accept": "application/json"}
    if cle_insee:
        entetes["Authorization"] = f"Bearer {cle_insee}"
    params = [("GEO", g) for g in geos] + filtres + [("maxResult", "10000")]
    for essai in range(3):
        r = requests.get(f"{MELODI}/{identifiant}", params=params, headers=entetes, timeout=30)
        if r.status_code != 429 or essai == 2:
            break
        time.sleep(5)  # quota d'appels par minute
    r.raise_for_status()
    return r.json().get("observations", [])


def _valeur(observations, geo, annee, cellule):
    for o in observations:
        d = o["dimensions"]
        if (d.get("TIME_PERIOD") == annee and d.get("GEO", "").split("-", 1)[-1] == geo
                and all(d.get(k) == v for k, v in cellule.items())):
            return o.get("measures", {}).get("OBS_VALUE_NIVEAU", {}).get("value")
    return None


def calculer(observations, geos):
    """[{titre, base, annee, valeurs}] pour {jeu: observations} ; valeurs dans l'ordre de geos."""
    resultat = []
    for jeu, titre, base, numerateur, denominateur in TUILES:
        lignes = observations.get(jeu) or []
        annee = max((o["dimensions"].get("TIME_PERIOD", "") for o in lignes), default="")
        valeurs = []
        for geo in geos:
            haut = _valeur(lignes, geo, annee, numerateur)
            bas = _valeur(lignes, geo, annee, denominateur)
            valeurs.append(100 * haut / bas if haut is not None and bas else None)
        resultat.append({"titre": titre, "base": base, "annee": annee, "valeurs": valeurs})
    return resultat


def _pourcent(v):
    return "non disponible" if v is None else f"{nombre(v, 1)} %"


def _ici(t):
    """Grand chiffre d'une tuile : le sien s'il est fourni, sinon la part du territoire."""
    if t.get("chiffre") is not None:
        return t["chiffre"]
    return t.get("format", _pourcent)(t["valeurs"][0])


def html(tuiles, noms):
    cartes = []
    for t in tuiles:
        ici, *reperes = t["valeurs"]
        forme = t.get("format", _pourcent)
        lignes = "".join(f"<li><span>{escape(n)}</span><b>{forme(v)}</b></li>"
                         for n, v in zip(noms[1:], reperes))
        connu = ici is not None or t.get("chiffre") is not None
        chiffre = (f'<p class="tuile-chiffre">{_ici(t)}</p>' if connu
                   else '<p class="note-missing">Non disponible</p>')
        legende = escape(" · ".join(x for x in (t["base"], t["annee"]) if x))
        cartes.append(f'<article class="tuile"><h4>{escape(t["titre"])}</h4>{chiffre}'
                      f"<small>{legende}</small><ul>{lignes}</ul></article>")
    return f'<div class="tuiles">{"".join(cartes)}</div>'


def disponibles(tuiles):
    """Les tuiles renseignées pour le territoire lui-même."""
    return [t for t in tuiles if t["valeurs"][0] is not None]


def pour_contexte(tuiles, noms):
    """{libellé: valeur et repères} pour les données transmises à l'assistant."""
    contexte = {}
    for t in disponibles(tuiles):
        forme = t.get("format", _pourcent)
        repere = " ; ".join(f"{n} : {forme(v)}" for n, v in zip(noms[1:], t["valeurs"][1:]))
        if "nature" in t:  # indicateur qui n'est ni une part ni une densité
            cle = f"{t['nature']} {t['annee']} - {t['titre']} ({t['base']})"  # année ou « au JJ/MM/AAAA »
            detail = repere
        elif "format" in t:  # densité : un nombre, comparé pour 10 000 habitants
            cle = f"Équipements {t['annee']} - {t['titre']} (nombre)"
            detail = f"{t['base']} ; {repere}" if repere else t["base"]
        else:
            cle = f"Recensement {t['annee']} - {t['titre']} (% {t['base']})"
            detail = repere
        contexte[cle] = _ici(t) + (f" ({detail})" if detail else "")
    return contexte


def tableau(tuiles, noms, libelle="Recensement"):
    """(en-têtes, lignes) pour le PDF. Un nombre fourni précède la densité du territoire."""
    entetes = [f"{libelle} {max((t['annee'] for t in tuiles), default='')}".strip(), *noms]
    lignes = []
    for t in disponibles(tuiles):
        forme = t.get("format", _pourcent)
        ici = forme(t["valeurs"][0])
        if t.get("chiffre") is not None:
            ici = f"{t['chiffre']} ({ici})"
        lignes.append([t["titre"], ici, *(forme(v) for v in t["valeurs"][1:])])
    return entetes, lignes
