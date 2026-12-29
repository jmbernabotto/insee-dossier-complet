"""Indicateurs de la carte des communes, calculés à partir de l'API Melodi (dernier millésime).

Chaque indicateur désigne un jeu de données et les modalités du numérateur et du dénominateur.
"""

# Toutes les dimensions de chaque jeu, avec la modalité qui vaut « ensemble »
JEUX = {
    "DS_FILOSOFI_CC": {},
    "DS_RP_POPULATION_PRINC": {"SEX": "_T", "AGE": "_T"},
    "DS_RP_LOGEMENT_PRINC": {
        "RP_MEASURE": "DWELLINGS", "OCS": "DW_MAIN", "TSH": "_T", "TDW": "_T", "NOR": "_T", "CARS": "_T",
        "BUILD_END": "_T", "NRG_SRC": "_T", "CARPARK": "_T", "L_STAY": "_T"},
    "DS_RP_FAMILLE_COMP": {"TFN": "_T", "NCH": "_T"},
    "DS_RP_NAVETTES_PRINC": {"TRANS": "_T", "WORK_AREA": "_T", "EMPSTA_ENQ": "1", "AGE": "Y_GE15"},
    "DS_RP_EMPLOI_LR_PRINC": {"EMPSTA_ENQ": "_T", "SEX": "_T", "EDUC": "_T", "AGE": "Y15T64"},
    "DS_RP_TD_NAT_AGESEX_PRINC": {"NATIONALITY_TYPE": "_T", "SEX": "_T", "AGE": "_T"},
    "DS_RP_TD_IMMI_AGESEXEMPSTA_PRINC": {"IMMI": "_T", "SEX": "_T", "AGE": "_T", "EMPSTA_ENQ": "_T"},
    "DS_RP_TD_MENAGES_NOC_COMP": {"NOC": "_T", "SEX": "_T", "AGE": "_T", "OCS": "DW_MAIN"},
}


def _part(jeu, denominateur=None, **numerateur):
    """Pourcentage : les modalités listées, rapportées à l'ensemble."""
    return {"jeu": jeu, "num": numerateur, "den": denominateur or {}, "facteur": 100}


def _valeur(jeu, **modalites):
    return {"jeu": jeu, "num": modalites, "den": None, "facteur": 1}


_POP = "DS_RP_POPULATION_PRINC"
_LOG = "DS_RP_LOGEMENT_PRINC"

INDICATEURS = {
    "Niveau de vie médian (€)": _valeur("DS_FILOSOFI_CC", FILOSOFI_MEASURE="MED_SL"),
    "Taux de pauvreté (%)": _valeur("DS_FILOSOFI_CC", FILOSOFI_MEASURE="PR_MD60"),
    "Population": _valeur(_POP),
    "Population (femmes)": _valeur(_POP, SEX="F"),
    "Population (hommes)": _valeur(_POP, SEX="M"),
    "Part des moins de 15 ans (%)": _part(_POP, AGE="Y_LT15"),
    "Part des 65 ans ou plus (%)": _part(_POP, AGE="Y_GE65"),
    "Indice de jeunesse (moins de 20 ans / 65 ans ou plus)": {
        "jeu": _POP, "num": {"AGE": "Y_LT20"}, "den": {"AGE": "Y_GE65"}, "facteur": 1},
    "Part de la population étrangère (%)": _part("DS_RP_TD_NAT_AGESEX_PRINC", NATIONALITY_TYPE="100"),
    "Part de la population immigrée (%)": _part("DS_RP_TD_IMMI_AGESEXEMPSTA_PRINC", IMMI="1"),
    "Part des résidences principales (%)": _part(_LOG, denominateur={"OCS": "_T"}),
    "Part des appartements parmi les résidences principales (%)": _part(_LOG, TDW="2"),
    "Part des propriétaires (%)": _part(_LOG, TSH="100"),
    "Part des locataires HLM (%)": _part(_LOG, TSH="221"),
    "Nombre moyen de pièces par résidence principale": {
        "jeu": _LOG, "num": {"RP_MEASURE": "DWELLINGS_ROOMS"}, "den": {}, "facteur": 1},
    "Part des ménages d'une personne (%)": _part("DS_RP_TD_MENAGES_NOC_COMP", NOC="P1"),
    "Part des ménages de 5 personnes ou plus (%)": _part("DS_RP_TD_MENAGES_NOC_COMP", NOC=("P5", "P_GE6")),
    "Part des familles monoparentales (%)": _part("DS_RP_FAMILLE_COMP", TFN="1"),
    "Part des couples avec enfants (%)": _part("DS_RP_FAMILLE_COMP", TFN="22"),
    "Taux d'activité des femmes de 15 à 64 ans (%)": _part(
        "DS_RP_EMPLOI_LR_PRINC", denominateur={"SEX": "F"}, SEX="F", EMPSTA_ENQ="1T2"),
    "Taux d'activité des hommes de 15 à 64 ans (%)": _part(
        "DS_RP_EMPLOI_LR_PRINC", denominateur={"SEX": "M"}, SEX="M", EMPSTA_ENQ="1T2"),
    "Part des actifs occupés allant au travail à pied ou à vélo (%)": _part(
        "DS_RP_NAVETTES_PRINC", TRANS=("2", "3")),
    "Part des actifs occupés allant au travail en transports en commun (%)": _part(
        "DS_RP_NAVETTES_PRINC", TRANS="6"),
}

CATEGORIES = {
    "Revenus et pauvreté": list(INDICATEURS)[:2],
    "Population": ["Densité (hab/km²)"] + list(INDICATEURS)[2:10],
    "Logement et ménages": list(INDICATEURS)[10:19],
    "Activité et déplacements": list(INDICATEURS)[19:],
}


def _codes(valeur):
    return valeur if isinstance(valeur, tuple) else (valeur,)


def _cellules(indicateur, modalites):
    """Toutes les combinaisons de modalités à additionner."""
    cellules = [{}]
    for dimension, valeur in {**JEUX[indicateur["jeu"]], **modalites}.items():
        cellules = [{**c, dimension: code} for c in cellules for code in _codes(valeur)]
    return cellules


def parametres(nom):
    """Filtres de la requête Melodi : uniquement les modalités utiles au calcul."""
    indicateur = INDICATEURS[nom]
    voulues = {}
    for modalites in (indicateur["num"], indicateur["den"]):
        if modalites is None:
            continue
        for dimension, valeur in {**JEUX[indicateur["jeu"]], **modalites}.items():
            voulues.setdefault(dimension, set()).update(_codes(valeur))
    return [(d, code) for d, codes in voulues.items() for code in sorted(codes)]


def valeurs(nom, observations):
    """{code commune: valeur} à partir des observations Melodi, au dernier millésime.

    Une commune à laquelle il manque une modalité (secret statistique) est écartée.
    Renvoie aussi le millésime.
    """
    indicateur = INDICATEURS[nom]
    periodes = [o["dimensions"].get("TIME_PERIOD", "") for o in observations]
    millesime = max(periodes, default="")
    par_commune = {}
    for obs in observations:
        dimensions = obs["dimensions"]
        valeur = obs.get("measures", {}).get("OBS_VALUE_NIVEAU", {}).get("value")
        if valeur is None or dimensions.get("TIME_PERIOD", "") != millesime:
            continue
        code = dimensions.get("GEO", "").split("COM-")[-1]
        par_commune.setdefault(code, []).append((dimensions, valeur))

    def somme(lignes, modalites):
        total = 0
        for cellule in _cellules(indicateur, modalites):
            trouvees = [v for d, v in lignes if all(d.get(k) == c for k, c in cellule.items())]
            if not trouvees:
                return None
            total += trouvees[0]
        return total

    resultat = {}
    for code, lignes in par_commune.items():
        numerateur = somme(lignes, indicateur["num"])
        if numerateur is None:
            continue
        if indicateur["den"] is None:
            resultat[code] = numerateur
            continue
        denominateur = somme(lignes, indicateur["den"])
        if denominateur:
            resultat[code] = indicateur["facteur"] * numerateur / denominateur
    return resultat, millesime
