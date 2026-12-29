"""Situe un territoire par rapport à son département et à la France, et rédige les constats.

Les phrases sont produites par des règles, jamais par le modèle de langage.
"""
from ui import nombre

NIVEAU_DE_VIE = "Niveau de vie Médian (€)"
PAUVRETE = "Taux de pauvreté (%)"
DENSITE = "Densité (hab/km²)"

# Tranches disjointes du recensement : les autres codes d'âge les recoupent
TRANCHES_AGE = ("Y_LT15", "Y15T24", "Y25T39", "Y40T54", "Y55T64", "Y65T79", "Y_GE80")


def tranches_disjointes(lignes):
    """Ne garde que les tranches disjointes quand elles sont toutes là."""
    if all(c in lignes for c in TRANCHES_AGE):
        return {c: lignes[c] for c in TRANCHES_AGE}
    return lignes


def departement_principal(communes, code, kind):
    """Département de comparaison : celui de la commune, ou le plus peuplé de l'EPCI."""
    colonne = {"communes": "code_insee", "EPCI": "codes_siren_des_epci",
               "intercommunalites": "codes_siren_des_epci"}.get(kind)
    if not colonne:
        return None
    membres = communes[communes[colonne] == code]
    if membres.empty:
        return None
    totaux = membres.groupby("code_insee_du_departement")["population"].sum()
    return None if totaux.empty else totaux.idxmax()


def densite(communes, departement=None):
    """Habitants au km² d'un département, ou de la France métropolitaine (surfaces en ha)."""
    if "surface" not in communes:
        return None
    codes = communes["code_insee_du_departement"].astype(str)
    zone = communes[codes == departement] if departement else communes[codes.str.len() == 2]
    zone = zone.dropna(subset=["population", "surface"])
    surface = zone["surface"].sum()
    return round(zone["population"].sum() / (surface / 100), 1) if surface else None


def parts_age(structure):
    """{libellé de tranche: part en %} ; {} si la structure manque."""
    tranches = [t for t in (structure or {}).get("tranches", []) if t["T"] is not None]
    total = sum(t["T"] for t in tranches)
    return {t["label"]: 100 * t["T"] / total for t in tranches} if total else {}


def part_65_et_plus(structure):
    tranches = [t for t in (structure or {}).get("tranches", []) if t["T"] is not None]
    total = sum(t["T"] for t in tranches)
    if not total or not any(t["ordre"] == 65 for t in tranches):
        return None
    return 100 * sum(t["T"] for t in tranches if t["ordre"] >= 65) / total


def _manquant(valeur):
    return valeur is None or valeur != valeur  # NaN


def _ecart_points(valeur, repere, a_qui):
    ecart = valeur - repere
    if abs(ecart) < 0.5:
        return f"Au même niveau que {a_qui}."
    sens = "au-dessus" if ecart > 0 else "en dessous"
    unite = "point" if abs(ecart) < 2 else "points"
    complement = "de " + a_qui
    complement = complement.replace("de le ", "du ")
    return f"{nombre(abs(ecart), 1)} {unite} {sens} {complement}."


def _ecart_relatif(valeur, repere, a_qui, plus, moins):
    if not repere:
        return ""
    ecart = 100 * (valeur - repere) / repere
    if abs(ecart) < 2:
        return f"Comparable à {a_qui}.".replace("à le ", "au ")
    return f"{nombre(abs(ecart))} % {plus if ecart > 0 else moins} que {a_qui}."


def constat(indicateur, valeur, references):
    """Phrase de comparaison avec le premier repère renseigné.

    references : [(désignation dans la phrase, valeur), …] du plus proche au plus large.
    """
    if _manquant(valeur):
        return ""
    for a_qui, repere in references:
        if _manquant(repere):
            continue
        if indicateur in ("pauvrete", "age"):
            return _ecart_points(valeur, repere, a_qui)
        if indicateur == "niveau_de_vie":
            return _ecart_relatif(valeur, repere, a_qui, "plus élevé", "plus bas")
        # Au-delà du double, un rapport se lit mieux qu'un pourcentage
        if repere and valeur >= 2 * repere:
            return f"{nombre(valeur / repere, 1)} fois plus dense que {a_qui}."
        return _ecart_relatif(valeur, repere, a_qui, "plus dense", "moins dense")
    return ""
