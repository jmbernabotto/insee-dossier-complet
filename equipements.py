"""Tuiles équipements et services, depuis la base permanente des équipements (API Melodi).

Grand chiffre : le nombre dans le territoire. Comparaison : la densité pour 10 000 habitants,
dans le territoire, son département et la France.
"""
import tuiles
from ui import nombre

# (titre, codes d'équipement additionnés)
TYPES = (
    ("Médecins généralistes", ("D265",)),
    ("Chirurgiens-dentistes", ("D277",)),
    ("Pharmacies", ("D307",)),
    ("Maisons de santé", ("D113",)),
    ("France services", ("A128",)),
    ("Écoles", ("C107", "C108", "C109")),
    ("Collèges", ("C201",)),
    ("Crèches et accueil du jeune enfant", ("D502",)),
    ("Bibliothèques", ("F307",)),
)
FILTRES = [("FACILITY_TYPE", c) for c in sorted({c for _, codes in TYPES for c in codes} | {"_T"})]

_COLONNES = {"COM": "code_insee", "EPCI": "codes_siren_des_epci",
             "DEP": "code_insee_du_departement", "REG": "code_insee_de_la_region"}


def population(communes, geo):
    """Habitants d'une zone Melodi (« DEP-81 »), la France étant prise hors Mayotte."""
    if geo == tuiles.FRANCE:
        zone = communes[communes["code_insee_du_departement"].astype(str) != "976"]
    else:
        prefixe, code = geo.split("-", 1)
        zone = communes[communes[_COLONNES[prefixe]].astype(str) == code]
    total = zone["population"].sum()
    return float(total) if total else None


def _densite(v):
    return "non disponible" if v is None else nombre(v, 1)


def calculer(observations, geos, populations):
    """Tuiles au même format que celles du recensement. Un type absent d'une zone connue vaut zéro."""
    annee = max((o["dimensions"].get("TIME_PERIOD", "") for o in observations), default="")
    comptes = {}
    for o in observations:
        d = o["dimensions"]
        if d.get("TIME_PERIOD") != annee:
            continue
        geo = d.get("GEO", "").split("-", 1)[-1]
        valeur = o.get("measures", {}).get("OBS_VALUE_NIVEAU", {}).get("value")
        if valeur is not None:
            comptes.setdefault(geo, {})[d.get("FACILITY_TYPE")] = valeur

    resultat = []
    for titre, codes in TYPES:
        valeurs, ici = [], None
        for rang, (geo, habitants) in enumerate(zip(geos, populations)):
            nombres = comptes.get(geo)
            total = None if nombres is None else sum(nombres.get(c, 0) for c in codes)
            if rang == 0:
                ici = total
            valeurs.append(10000 * total / habitants if total is not None and habitants else None)
        densite = "densité inconnue" if valeurs[0] is None else f"{_densite(valeurs[0])} pour 10 000 habitants"
        resultat.append({"titre": titre, "base": densite, "annee": annee, "valeurs": valeurs,
                         "chiffre": None if ici is None else nombre(ici), "format": _densite})
    return resultat
