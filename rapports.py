"""Rapports annuels d'une collectivité, cherchés avec Exa sur son seul site officiel.

Il n'existe pas de base nationale de ces documents : chaque collectivité les publie chez elle.
"""
import re
from urllib.parse import unquote, urlparse

import web

_SERVICES = re.compile(r"prix et (la |le )?qualit|rpqs|développement[ -]durable|developpement-durable", re.I)
_ACTIVITE = re.compile(r"rapports? d.activit|rapport-d-activite|rapport annuel 20|\bra20\d\d", re.I)
# Comptes rendus et ordres du jour citent les rapports sans les contenir
_ECARTES = re.compile(r"compte.rendu|d[ée]lib[ée]ration|ordre.du.jour|conseil municipal|archives", re.I)
_MOTS_NUMERIQUES = re.compile(
    r"num[ée]rique|intelligence artificielle|\bIA\b|donn[ée]es|d[ée]mat[ée]rialis|logiciel|cyber|"
    r"syst[èe]me d.information", re.I)


def domaine(site):
    hote = urlparse(str(site)).hostname or ""
    return hote.removeprefix("www.")


def _annee(titre, url):
    """Année du titre, sinon du nom de fichier (le dossier de dépôt ne dit rien de l'exercice)."""
    for texte in (titre, unquote(url.rstrip("/").rsplit("/", 1)[-1])):
        annees = re.findall(r"20[12]\d", texte)
        if annees:
            return max(annees)
    return ""


def classer(pages):
    """(rapports d'activité, autres rapports annuels, page qui les liste)."""
    activite, services, index = {}, {}, ""
    for p in pages:
        repere = f"{p['titre']} {unquote(p['url'])}"
        if _ECARTES.search(repere):
            continue
        annee = _annee(p["titre"], p["url"])
        document = {**p, "annee": annee}
        # « Rapport d'activité et de développement durable » est un rapport d'activité
        est_activite = _ACTIVITE.search(repere) and not re.search(r"prix et (la |le )?qualit|rpqs", repere, re.I)
        if est_activite:
            if not annee:
                index = index or p["url"]
            elif annee not in activite or p["url"].lower().endswith(".pdf"):
                activite[annee] = document
        elif _SERVICES.search(repere):
            services.setdefault(p["url"], document)
    return (sorted(activite.values(), key=lambda d: d["annee"], reverse=True),
            sorted(services.values(), key=lambda d: d["annee"], reverse=True)[:6], index)


def passages_numeriques(texte, maximum=6):
    """Phrases du rapport qui parlent de numérique ou de données."""
    texte = re.sub(r"-\n(?=[a-zà-ÿ])", "", str(texte))
    phrases = re.split(r"(?<=[.!?])\s+|\n\s*\n|»", texte)
    retenues = []
    for phrase in phrases:
        phrase = " ".join(phrase.replace("#", " ").replace("*", "").split()).strip(" .-")
        if 50 <= len(phrase) <= 400 and _MOTS_NUMERIQUES.search(phrase) and phrase not in retenues:
            retenues.append(phrase)
    return retenues[:maximum]


def chercher(cle, nom, site):
    """Rapports publiés sur le site officiel : {'activite', 'services', 'index', 'passages'}."""
    hote = domaine(site)
    if not hote:
        return None
    pages = web.rechercher(cle, f"rapport d'activité annuel {nom}", 10, [hote], 300)
    pages += web.rechercher(
        cle, f"rapport développement durable, rapport sur le prix et la qualité du service eau "
             f"assainissement déchets {nom}", 10, [hote], 300)
    activite, services, index = classer(pages)
    passages = []
    if activite:
        entier = web.lire(cle, activite[0]["url"])
        passages = passages_numeriques(entier)
    return {"activite": activite[:4], "services": services, "index": index, "passages": passages}
