"""Données ouvertes pour préparer une séance avec une collectivité.

Lecture et mise en forme uniquement : aucune interface ici. Chaque fonction laisse remonter
les erreurs réseau, que l'onglet affiche rubrique par rubrique.
"""
import gzip
import json
import os
import re
import zipfile
from xml.etree import ElementTree

import requests

ANNUAIRE = ("https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/datasets/"
            "api-lannuaire-administration/records")
OFGL = "https://data.ofgl.fr/api/explore/v2.1/catalog/datasets"
CAISSE = "https://opendata.caissedesdepots.fr/api/explore/v2.1/catalog/datasets"
TABULAIRE = "https://tabular-api.data.gouv.fr/api/resources"
DATAGOUV = "https://www.data.gouv.fr/api/1"
BANATIC = "https://www.banatic.interieur.gouv.fr/consultation/api/export/pregenere/telecharger/France"
COMPETENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donnees", "competences_epci.json.gz")
NATURES_EPCI = ("CC", "CA", "CU", "METRO", "MET69")
DECP = ("https://www.data.gouv.fr/api/1/datasets/r/11cea8e8-df3e-4ed1-932b-781e2635e432")

FONDS_VERT = {
    2025: "b5d38c64-3ab9-4d88-acc3-d0a5fd651132",
    2024: "1fdc94e1-0f50-4d39-8be3-40ab381ee9c4",
    2023: "ac2da594-aea2-4b87-973f-03f406ec4cfd",
}
EPCI = ("EPCI", "intercommunalites")


def _json(url, params=None):
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


# --- Coordonnées ---------------------------------------------------------------

def filtre_annuaire(code, kind):
    """Clause de l'annuaire pour la mairie ou le siège de la collectivité ; None si sans objet."""
    if kind in EPCI:
        return f'siren="{code}" and pivot like "epci"'
    if kind == "communes":
        return f'code_insee_commune="{code}" and pivot like "mairie"'
    if kind == "departements":
        return f'pivot like "cg" and startswith(code_insee_commune,"{code}")'
    if kind == "regions":
        return f'pivot like "cr"'
    return None


def _liste(brut):
    try:
        return json.loads(brut) if brut else []
    except ValueError:
        return []


def lire_fiche(fiche):
    adresses = _liste(fiche.get("adresse"))
    adresse = ""
    if adresses:
        a = adresses[0]
        adresse = " ".join(x for x in (a.get("numero_voie"), a.get("code_postal"), a.get("nom_commune")) if x)
    return {
        "nom": fiche.get("nom", ""),
        "siren": fiche.get("siren") or "",
        "site": next((s.get("valeur") for s in _liste(fiche.get("site_internet")) if s.get("valeur")), ""),
        "telephone": next((t.get("valeur") for t in _liste(fiche.get("telephone")) if t.get("valeur")), ""),
        "courriel": fiche.get("adresse_courriel") or "",
        "adresse": adresse,
    }


def annuaire(code, kind, communes_region=()):
    """Fiche de l'annuaire de l'administration, ou None."""
    filtre = filtre_annuaire(code, kind)
    if filtre is None:
        return None
    if kind == "regions":
        if not communes_region:
            return None
        prefixes = " or ".join(f'startswith(code_insee_commune,"{d}")' for d in sorted(communes_region))
        filtre = f"{filtre} and ({prefixes})"
    resultats = _json(ANNUAIRE, {"where": filtre, "limit": 1}).get("results", [])
    return lire_fiche(resultats[0]) if resultats else None


# --- Finances (OFGL) -------------------------------------------------------------

AGREGATS = ["Recettes de fonctionnement", "Dépenses de fonctionnement", "Frais de personnel",
            "Epargne brute", "Dépenses d'équipement", "Encours de dette"]


def requete_ofgl(code, kind):
    """(jeu, filtre) des comptes consolidés de la collectivité ; None si sans objet."""
    if kind == "communes":
        return "ofgl-base-communes-consolidee", f'com_code="{code}"'
    if kind in EPCI:
        return "ofgl-base-gfp-consolidee", f'siren="{code}"'
    if kind == "departements":
        return "ofgl-base-departements-consolidee", f'dep_code="{code}"'
    if kind == "regions":
        return "ofgl-base-regions-consolidee", f'reg_code="{code}"'
    return None


def tableau_finances(lignes, exercices=4):
    """{agrégat: {exercice: (montant, euros par habitant)}} sur les derniers exercices."""
    annees = sorted({str(x["exer"]) for x in lignes})[-exercices:]
    table = {a: {} for a in AGREGATS}
    for x in lignes:
        if x["agregat"] in table and str(x["exer"]) in annees:
            table[x["agregat"]][str(x["exer"])] = (x.get("montant"), x.get("euros_par_habitant"))
    return annees, {a: v for a, v in table.items() if v}


def desendettement(table, annee):
    """Années d'épargne brute nécessaires pour rembourser la dette ; None si incalculable."""
    dette = table.get("Encours de dette", {}).get(annee, (None, None))[0]
    epargne = table.get("Epargne brute", {}).get(annee, (None, None))[0]
    return dette / epargne if dette is not None and epargne and epargne > 0 else None


def finances(code, kind):
    requete = requete_ofgl(code, kind)
    if requete is None:
        return [], {}
    jeu, filtre = requete
    agregats = ",".join(f'"{a}"' for a in AGREGATS)
    lignes, debut = [], 0
    while True:
        page = _json(f"{OFGL}/{jeu}/records", {
            "where": f"{filtre} and agregat in ({agregats})", "order_by": "exer desc",
            "select": "exer,agregat,montant,euros_par_habitant", "limit": 100, "offset": debut})
        lignes += page.get("results", [])
        debut += 100
        if debut >= min(page.get("total_count", 0), 300):
            break
    return tableau_finances(lignes)


# --- Compétences (BANATIC) -------------------------------------------------------

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _colonne(reference):
    """'AB12' -> 27 (indice à partir de zéro)."""
    n = 0
    for lettre in reference:
        if not lettre.isalpha():
            break
        n = n * 26 + ord(lettre.upper()) - 64
    return n - 1


def _lignes_xlsx(chemin):
    """Lignes de la première feuille, lues en flux : openpyxl est trop lent, calamine trop gourmand."""
    with zipfile.ZipFile(chemin) as archive:
        partages = []
        if "xl/sharedStrings.xml" in archive.namelist():
            with archive.open("xl/sharedStrings.xml") as f:
                for _, el in ElementTree.iterparse(f):
                    if el.tag == f"{_NS}si":
                        partages.append("".join(t.text or "" for t in el.iter(f"{_NS}t")))
                        el.clear()
        feuille = min(n for n in archive.namelist() if n.startswith("xl/worksheets/") and n.endswith(".xml"))
        with archive.open(feuille) as f:
            for _, el in ElementTree.iterparse(f):
                if el.tag != f"{_NS}row":
                    continue
                ligne = {}
                for i, c in enumerate(el.findall(f"{_NS}c")):
                    colonne = _colonne(c.get("r", "")) if c.get("r") else i
                    if c.get("t") == "inlineStr":
                        ligne[colonne] = "".join(t.text or "" for t in c.iter(f"{_NS}t"))
                    else:
                        v = c.findtext(f"{_NS}v")
                        if v is not None:
                            ligne[colonne] = partages[int(v)] if c.get("t") == "s" else v
                el.clear()
                yield ligne


def index_competences(chemin):
    """{siren: compétences exercées} des intercommunalités à fiscalité propre de l'export BANATIC."""
    lignes = _lignes_xlsx(chemin)
    entetes = next(lignes)
    positions = {nom: i for i, nom in entetes.items()}
    debut, fin = positions["Nombre de compétences exercées"], positions["Adhésion siren"]
    index = {}
    for ligne in lignes:
        siren = str(ligne.get(positions["N° SIREN"], "")).split(".")[0]
        nature = str(ligne.get(positions["Nature juridique"], ""))
        if siren in index or nature not in NATURES_EPCI:
            continue
        exercees = []
        for i in range(debut + 1, fin):
            valeur = str(ligne.get(i, "")).strip()
            if valeur and valeur.upper() != "NON":
                exercees.append([entetes[i].strip(), "" if valeur.upper() == "OUI" else valeur])
        index[siren] = {"nom": ligne.get(positions["Nom du groupement"], ""), "competences": exercees}
    return index


def lire_competences(siren, fichier=COMPETENCES):
    """(groupement, date de l'export) ; groupement vaut None s'il n'est pas à fiscalité propre."""
    with gzip.open(fichier, "rt", encoding="utf-8") as f:
        donnees = json.load(f)
    return donnees["groupements"].get(siren), donnees["date"]


def telecharger(url, chemin):
    """Télécharge un gros fichier par morceaux, sans le charger en mémoire."""
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(f"{chemin}.partiel", "wb") as f:
            for bloc in r.iter_content(1 << 20):
                f.write(bloc)
    os.replace(f"{chemin}.partiel", chemin)


# --- Marchés publics (DECP) ------------------------------------------------------

# Codes CPV du numérique : matériel informatique (302), réseaux (32), logiciels (48),
# télécommunications (642) et services informatiques (72). Copieurs et courrier sont exclus.
CPV_NUMERIQUE = ("302", "32", "48", "642", "72")
COLONNES_DECP = ["uid", "objet", "montant", "dateNotification", "titulaire_nom", "codeCPV", "donneesActuelles"]


def regrouper_marches(lignes):
    """Une entrée par marché (le fichier répète un marché par titulaire et par modification)."""
    marches = {}
    for x in lignes:
        if x.get("donneesActuelles") is False:
            continue
        m = marches.setdefault(x["uid"], {
            "date": str(x.get("dateNotification") or "")[:10], "objet": x.get("objet") or "",
            "montant": x.get("montant"), "titulaires": [],
            "numerique": str(x.get("codeCPV") or "").startswith(CPV_NUMERIQUE)})
        nom = x.get("titulaire_nom")
        if nom and nom not in m["titulaires"]:
            m["titulaires"].append(nom)
    return sorted(marches.values(), key=lambda m: m["date"], reverse=True)


def marches(chemin, siren):
    """Marchés dont l'acheteur porte ce SIREN, quel que soit l'établissement."""
    import pyarrow.parquet as pq
    table = pq.read_table(chemin, columns=COLONNES_DECP + ["acheteur_id"],
                          filters=[("acheteur_id", ">=", siren), ("acheteur_id", "<", siren + "~")])
    return regrouper_marches(table.to_pylist())


# --- Projets financés et programmes ---------------------------------------------

def filtre_fonds_vert(code, kind, siren):
    if kind == "communes":
        return {"code_commune__exact": code}
    if kind == "departements":
        return {"code_departement__exact": code}
    if kind in EPCI:
        return {"siret_beneficiaire__contains" if siren else "siren__exact": siren}
    return None


def fonds_vert(code, kind):
    """Projets lauréats par année, du plus récent au plus ancien."""
    projets = []
    for annee, ressource in FONDS_VERT.items():
        if kind in EPCI:
            # Le millésime 2023 publie le SIREN, les suivants le SIRET
            filtre = {"siren__exact": code} if annee == 2023 else {"siret_beneficiaire__contains": code}
        else:
            filtre = filtre_fonds_vert(code, kind, code)
        if filtre is None:
            return []
        lignes = _json(f"{TABULAIRE}/{ressource}/data/", {**filtre, "page_size": 50}).get("data", [])
        projets += [{"annee": annee,
                     # Certains dossiers sont publiés sans intitulé
                     "nom": str(x.get("nom_du_projet") or "").strip() or "Projet sans intitulé publié",
                     "montant": x.get("montant_engage"), "demarche": x.get("demarche") or x.get("nom_demarche_ds") or "",
                     "beneficiaire": x.get("raison_sociale_beneficiaire") or x.get("nom_beneficiaire_principal") or ""}
                    for x in lignes]
    return projets


PROGRAMMES = (
    ("Petites villes de demain", "programme-petites-villes-de-demain-liste-des-villes-beneficiaires"),
    ("Action cœur de ville", "villes_action_coeurdeville"),
)
_CHAMPS_PROGRAMME = {"communes": "insee_com", "EPCI": "epci_code", "intercommunalites": "epci_code",
                     "departements": "dep_code", "regions": "reg_code"}


def programmes(code, kind):
    """[(programme, [communes bénéficiaires du territoire])]."""
    champ = _CHAMPS_PROGRAMME.get(kind)
    if not champ:
        return []
    resultat = []
    for nom, jeu in PROGRAMMES:
        page = _json(f"{CAISSE}/{jeu}/records", {
            "where": f'{champ}="{code}"', "select": "lib_com", "limit": 100})
        resultat.append((nom, sorted(x["lib_com"] for x in page.get("results", []))))
    return resultat


# --- Données publiées par la collectivité -----------------------------------------

def publications(siren, nom):
    """Organisation data.gouv.fr portant ce SIREN et ses derniers jeux de données, ou None."""
    if not siren:
        return None
    mots = re.sub(r"\(.*?\)", "", nom)
    mots = re.sub(r"(?i)^(mairie|conseil départemental|conseil régional|communauté \S+)\s*(-|de la|de l'|des|du|de)?\s*", "", mots)
    trouvees = _json(f"{DATAGOUV}/organizations/", {"q": mots.strip(" -") or nom, "page_size": 20}).get("data", [])
    organisation = next((o for o in trouvees
                         if str(o.get("business_number_id") or "").startswith(siren)), None)
    if organisation is None:
        return None
    jeux = _json(f"{DATAGOUV}/datasets/", {"organization": organisation["id"], "page_size": 8,
                                          "sort": "-last_update"})
    return {"nom": organisation["name"], "url": organisation.get("page", ""), "total": jeux.get("total", 0),
            "jeux": [(d["title"], d.get("page", ""), str(d.get("last_update", ""))[:10])
                     for d in jeux.get("data", [])]}
