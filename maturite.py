"""Maturité numérique et IA d'une collectivité, à partir de ce qui est publié.

Une absence dans ces sources ne prouve pas que la collectivité n'a rien fait : elle indique
seulement ce qu'il faut lui demander.
"""
import re
import unicodedata

import requests

import corpus
import rapports
import web

DATAGOUV = "https://www.data.gouv.fr/api/1/datasets"
TABULAIRE = "https://tabular-api.data.gouv.fr/api/resources"
JEU_DPO = "5c926a7a634f410578005c68"        # CNIL, organismes ayant désigné un délégué
JEU_MEDIATION = "639746c0730f76495fd6c94e"  # Cartographie nationale de la médiation numérique

OBLIGATION_ALGORITHMES = (
    "Le code des relations entre le public et l'administration impose de publier les règles des "
    "principaux traitements algorithmiques qui fondent des décisions individuelles (art. L312-1-3, "
    "au-dessus d'un seuil d'effectif) et d'en informer les personnes concernées (art. L311-3-1).")

_SUJET = re.compile(r"algorithm|intelligence artificielle", re.I)


def _json(url, params=None):
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def ressource_csv(jeu):
    """Fichier CSV courant d'un jeu de données : son identifiant change d'une publication à l'autre."""
    ressources = [r for r in _json(f"{DATAGOUV}/{jeu}/")["resources"] if r.get("format") == "csv"]
    completes = [r for r in ressources if "hors-coop" not in r.get("title", "")]
    if not ressources:
        raise ValueError("aucun fichier CSV dans le jeu de données")
    return (completes or ressources)[0]["id"]


def delegue(siren):
    """Désignation d'un délégué à la protection des données déclarée à la CNIL, ou None."""
    lignes = _json(f"{TABULAIRE}/{ressource_csv(JEU_DPO)}/data/",
                   {"SIREN organisme désignant__exact": siren, "page_size": 10}).get("data", [])
    if not lignes:
        return None
    x = max(lignes, key=lambda l: str(l.get("Date de la désignation") or ""))
    return {"date": str(x.get("Date de la désignation") or "")[:10],
            "type": x.get("Type de DPO") or "",
            "organisme": x.get("Nom organisme désigné") or "",
            "contact": x.get("Moyen contact DPO email") or x.get("Moyen contact DPO url") or ""}


def codes_communes(code, kind, communes):
    """Codes INSEE des communes du territoire ; liste vide à l'échelle d'une région."""
    if kind == "communes":
        return [code]
    if communes is None:
        return []
    if kind in ("EPCI", "intercommunalites"):
        choix = communes["codes_siren_des_epci"].astype(str).str.contains(code, regex=False)
    elif kind == "departements":
        choix = communes["code_insee_du_departement"].astype(str) == code
    else:
        return []
    return sorted(communes[choix]["code_insee"].astype(str))


def _cle(texte):
    simple = unicodedata.normalize("NFKD", str(texte).lower()).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", simple))


def regrouper_lieux(lignes):
    """Un lieu par nom et commune (les sources se recoupent)."""
    lieux = {}
    for x in lignes:
        lieux.setdefault((_cle(x.get("nom")), x.get("code_insee")), {
            "nom": x.get("nom") or "", "commune": x.get("commune") or "",
            "services": [s for s in str(x.get("services") or "").split("|") if s],
            "maj": str(x.get("date_maj") or "")[:10]})
    return sorted(lieux.values(), key=lambda l: (l["commune"], l["nom"]))


def mediation(codes):
    """Lieux d'accompagnement au numérique situés dans ces communes."""
    if not codes:
        return []
    ressource = ressource_csv(JEU_MEDIATION)
    lignes = []
    for debut in range(0, len(codes), 100):
        url = f"{TABULAIRE}/{ressource}/data/"
        params = {"code_insee__in": ",".join(codes[debut:debut + 100]), "page_size": 50}
        for _ in range(40):  # 2 000 lieux au plus par paquet de communes
            page = _json(url, params)
            lignes += page.get("data", [])
            url, params = (page.get("links") or {}).get("next"), None
            if not url:
                break
    return regrouper_lieux(lignes)


def algorithmes(cle, nom, site):
    """Pages du site officiel qui parlent d'algorithmes ou d'intelligence artificielle."""
    hote = rapports.domaine(site)
    if not hote:
        return []
    pages = web.rechercher(cle, f"registre des algorithmes publics, intelligence artificielle {nom}",
                           8, [hote], 3000)
    return [{**p, "titre": corpus.titre_lisible("" if p["titre"] == p["url"] else p["titre"], p["url"])}
            for p in pages if _SUJET.search(f"{p['titre']} {p['texte']}")]
