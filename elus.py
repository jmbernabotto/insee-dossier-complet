"""Élus d'une collectivité, d'après le Répertoire national des élus (RNE).

Source : https://www.data.gouv.fr/datasets/repertoire-national-des-elus-1
Les URL des fichiers changent à chaque mise à jour du jeu de données : elles sont
donc relues dans l'API data.gouv.fr plutôt qu'écrites en dur.
"""
import io
import re

import pandas as pd
import requests
from unidecode import unidecode

DATASET_API = "https://www.data.gouv.fr/api/1/datasets/repertoire-national-des-elus-1/"
DATASET_PAGE = "https://www.data.gouv.fr/datasets/repertoire-national-des-elus-1"

# Fragment qui identifie chaque fichier du jeu de données
FICHIERS = {
    "municipaux": "conseillers-municipaux",
    "communautaires": "conseillers-communautaires",
    "arrondissements": "conseillers-darrondissement",
    "departementaux": "conseillers-departementaux",
    "regionaux": "conseillers-regionaux",
    "assemblees": "membres-assemblee",  # collectivités à statut particulier
    "maires": "elus-maires",
}

# Code INSEE du territoire -> code de la collectivité dans le fichier des assemblées
DEPARTEMENTS_A_ASSEMBLEE = {"2A": "94", "2B": "94", "972": "972", "973": "973"}
REGIONS_A_ASSEMBLEE = {"94": "94", "02": "972", "03": "973"}
METROPOLE_DE_LYON = "200046977"
ALSACE = "6AE"  # Collectivité européenne d'Alsace (départements 67 et 68)

# Secteur électoral de chaque arrondissement de Marseille
SECTEURS_MARSEILLE = {1: 1, 7: 1, 2: 2, 3: 2, 4: 3, 5: 3, 6: 4, 8: 4,
                      9: 5, 10: 5, 11: 6, 12: 6, 13: 7, 14: 7, 15: 8, 16: 8}

# Testés dans cet ordre : « 1er adjoint au maire » contient « maire » et
# « vice-président » contient « président », le plus précis passe donc d'abord.
RANGS_FONCTIONS = (("president-de-commission", 5), ("vice-president", 2), ("adjoint", 4), ("maire-delegue", 3),
                   ("maire", 0), ("president", 1))


def _norm(texte):
    return unidecode(str(texte)).lower().replace("'", "").replace("_", "-").replace(" ", "-")


def trouver_ressource(ressources, fragment):
    """Renvoie l'URL du CSV le plus récent dont le titre ou l'URL contient `fragment`."""
    candidats = [
        r for r in ressources
        if str(r.get("url", "")).lower().endswith(".csv")
        and (fragment in _norm(r.get("title", "")) or fragment in _norm(r.get("url", "")))
    ]
    if not candidats:
        raise LookupError(f"Fichier « {fragment} » introuvable dans le jeu de données RNE.")
    return max(candidats, key=lambda r: r.get("last_modified", ""))


def charger_fichier(categorie):
    """Télécharge un fichier du RNE. Renvoie (DataFrame de chaînes, date de mise à jour)."""
    meta = requests.get(DATASET_API, timeout=20)
    meta.raise_for_status()
    ressource = trouver_ressource(meta.json()["resources"], FICHIERS[categorie])

    fichier = requests.get(ressource["url"], timeout=120)
    fichier.raise_for_status()
    df = pd.read_csv(io.BytesIO(fichier.content), sep=";", dtype=str,
                     encoding="utf-8-sig", keep_default_na=False)
    return df, str(ressource.get("last_modified", ""))[:10]


def _colonne(df, *fragments):
    """Colonne dont le nom normalisé contient tous les fragments.

    Celle qui commence par le premier fragment est prioritaire : « prenom-de-lelu »
    contient aussi « nom-de-lelu ».
    """
    noms = [n for n in df.columns if all(f in _norm(n) for f in fragments)]
    if not noms:
        raise KeyError(f"Colonne {fragments} absente du fichier RNE : {list(df.columns)}")
    return next((n for n in noms if _norm(n).startswith(fragments[0])), noms[0])


def _filtre_code(code, largeur, *fragments):
    def filtre(df):
        valeurs = df[_colonne(df, *fragments)].str.strip().str.zfill(largeur)
        return df[valeurs == code.zfill(largeur)]
    return filtre


def _assemblee(code):
    return "assemblees", _filtre_code(code, 2, "code", "collectivite-a-statut-particulier")


def secteur_arrondissement(code):
    """(ville, secteur électoral) d'un arrondissement de Paris, Lyon ou Marseille."""
    code = str(code).strip()
    if not code.isdigit() or len(code) != 5:
        return None
    n = int(code)
    if 75101 <= n <= 75120:
        arrondissement = n - 75100
        # Les quatre premiers arrondissements de Paris forment un seul secteur
        return "paris", 1 if arrondissement <= 4 else arrondissement
    if 69381 <= n <= 69389:
        return "lyon", n - 69380
    if 13201 <= n <= 13216:
        return "marseille", SECTEURS_MARSEILLE[n - 13200]
    return None


def _filtre_secteur(ville, secteur):
    # Libellés du RNE : « Paris 1Er Secteur », « Lyon 3Eme Secteur », « Marseille Secteur 4 »
    motif = (rf"^marseille-secteur-{secteur}$" if ville == "marseille"
             else rf"^{ville}-{secteur}(er|eme)-secteur$")

    def filtre(df):
        libelles = df[_colonne(df, "libelle", "secteur")].map(lambda v: _norm(v.strip()))
        return df[libelles.str.match(motif)]
    return filtre


def categorie_et_filtre(code, kind):
    """Associe un territoire de l'application à un fichier RNE et à sa fonction de filtre.

    Renvoie None quand le territoire n'a pas d'assemblée élue répertoriée.
    """
    code = str(code).strip()
    if kind == "communes":
        return "municipaux", _filtre_code(code, 5, "code", "commune")
    if kind in ("EPCI", "intercommunalites"):
        if code == METROPOLE_DE_LYON:
            return _assemblee("69M")
        return "communautaires", _filtre_code(code, 9, "siren")
    if kind == "arrondissementsMunicipaux":
        secteur = secteur_arrondissement(code)
        return ("arrondissements", _filtre_secteur(*secteur)) if secteur else None
    if kind == "departements":
        if code == "75":  # le Conseil de Paris est à la fois municipal et départemental
            return "municipaux", _filtre_code("75056", 5, "code", "commune")
        if code in DEPARTEMENTS_A_ASSEMBLEE:
            return _assemblee(DEPARTEMENTS_A_ASSEMBLEE[code])
        if code in ("67", "68"):
            code = ALSACE
        return "departementaux", _filtre_code(code, 2, "code", "departement")
    if kind == "regions":
        if code in REGIONS_A_ASSEMBLEE:
            return _assemblee(REGIONS_A_ASSEMBLEE[code])
        if code == "06":  # Mayotte : le conseil départemental exerce les compétences régionales
            return "departementaux", _filtre_code("976", 3, "code", "departement")
        return "regionaux", _filtre_code(code, 2, "code", "region")
    return None


def precision(code, kind):
    """Avertissement à afficher quand l'assemblée ne recouvre pas exactement le territoire."""
    if kind == "departements":
        if code in ("2A", "2B"):
            return "La Corse a une assemblée unique pour ses deux départements."
        if code in ("67", "68"):
            return "Ces élus siègent à la Collectivité européenne d'Alsace (Bas-Rhin et Haut-Rhin)."
        if code == "69":
            return "Conseil départemental du Rhône, hors Métropole de Lyon."
    if kind == "arrondissementsMunicipaux" and secteur_arrondissement(code):
        return "Les conseils d'arrondissement sont élus par secteur, qui peut couvrir plusieurs arrondissements."
    return None


def _rang(fonction):
    """Clé de tri : rang de la fonction, puis son numéro (1er, 2ème… adjoint)."""
    f = _norm(fonction.strip())
    if not f:
        return 6, 0
    rang = next((r for motif, r in RANGS_FONCTIONS if motif in f), 5)
    numero = re.match(r"\d+", f)
    return rang, int(numero.group()) if numero else 0


def _cles_personnes(df):
    """Nom, prénom et date de naissance : identifient une personne d'un fichier à l'autre."""
    colonnes = [_colonne(df, "nom-de-lelu"), _colonne(df, "prenom-de-lelu"),
                _colonne(df, "date-de-naissance")]
    return list(zip(*(df[c].str.strip() for c in colonnes)))


def ajouter_mairies(extrait, maires):
    """Ajoute la colonne « Maire de » : la commune dont chaque élu est maire, sinon vide."""
    cles = set(_cles_personnes(extrait))
    communes = maires[_colonne(maires, "libelle", "commune")].str.strip()
    mairies = {cle: commune for cle, commune in zip(_cles_personnes(maires), communes) if cle in cles}
    return extrait.assign(**{"Maire de": [mairies.get(c, "") for c in _cles_personnes(extrait)]})


def mettre_en_forme(df):
    """Réduit un extrait RNE aux colonnes affichées, exécutif en tête puis ordre alphabétique."""
    colonnes = {
        "Nom": _colonne(df, "nom-de-lelu"),
        "Prénom": _colonne(df, "prenom-de-lelu"),
    }
    optionnelles = {
        "Fonction": ("libelle-de-la-fonction",),
        "Sexe": ("code-sexe",),
        "Profession": ("libelle", "socio-professionnelle"),
        "Début du mandat": ("date-de-debut-du-mandat",),
        "Commune": ("libelle", "commune"),
        "Secteur": ("libelle", "secteur"),
        "Canton": ("libelle", "canton"),
        "Maire de": ("maire-de",),
    }
    for titre, fragments in optionnelles.items():
        try:
            colonnes[titre] = _colonne(df, *fragments)
        except KeyError:
            continue

    res = pd.DataFrame({titre: df[source].str.strip() for titre, source in colonnes.items()})
    if "Fonction" not in res.columns:
        res.insert(0, "Fonction", "")
    # La date de naissance distingue les homonymes ; elle n'est pas affichée
    try:
        res["_naissance"] = df[_colonne(df, "date-de-naissance")]
    except KeyError:
        res["_naissance"] = ""
    res["_rang"] = res["Fonction"].map(_rang)
    res = res.sort_values(["_rang", "Nom", "Prénom"])

    # Le RNE peut répéter une personne, une ligne par fonction : on les réunit
    personne = ["Nom", "Prénom", "_naissance"]
    fonctions = res.groupby(personne, sort=False)["Fonction"].agg(
        lambda s: " ; ".join(dict.fromkeys(f for f in s if f)))
    res = res.drop_duplicates(personne).copy()
    res["Fonction"] = fonctions.to_numpy()
    res = res.drop(columns=["_rang", "_naissance"])
    ordre = ["Fonction", "Nom", "Prénom"]
    return res[ordre + [c for c in res.columns if c not in ordre]].reset_index(drop=True)


def contexte_llm(tableau, date_maj, note=None):
    """Liste des élus sous forme de texte pour le contexte de l'assistant IA.

    Les élus exerçant une fonction sont détaillés ; les autres sont listés par leur nom.
    """
    # La commune n'est précisée que si elle varie d'un élu à l'autre (cas d'un EPCI)
    plusieurs_communes = "Commune" in tableau.columns and tableau["Commune"].nunique() > 1

    def nom(ligne, avec_commune=False):
        details = []
        if avec_commune and plusieurs_communes:
            details.append(f"commune de rattachement : {ligne['Commune']}")
        if ligne.get("Maire de"):
            details.append(f"maire de {ligne['Maire de']}")
        suite = f" ({' ; '.join(details)})" if details else ""
        return f"{ligne['Prénom']} {ligne['Nom']}".strip() + suite

    lignes = [f"Élus de la collectivité — Répertoire national des élus, fichier du {date_maj} :"]
    if note:
        lignes.append(note)
    total = f"Nombre d'élus : {len(tableau)}"
    if "Sexe" in tableau.columns:
        sexes = tableau["Sexe"].value_counts()
        total += f" ({sexes.get('F', 0)} femmes, {sexes.get('M', 0)} hommes)"
    lignes.append(total + ".")
    if "Maire de" in tableau.columns:
        lignes.append("Un élu sans mention « maire de » n'est pas maire d'après le répertoire.")

    avec_fonction = tableau[tableau["Fonction"] != ""]
    lignes += [f"- {e['Fonction']} : {nom(e, avec_commune=True)}" for _, e in avec_fonction.iterrows()]
    autres = [nom(e) for _, e in tableau[tableau["Fonction"] == ""].iterrows()]
    if autres:
        lignes.append("Élus sans fonction particulière : " + ", ".join(autres) + ".")
    return "\n".join(lignes)
