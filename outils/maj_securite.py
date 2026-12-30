"""Régénère donnees/delinquance.json.gz depuis les bases du SSMSI (data.gouv.fr).

    pip install pandas pyarrow
    python outils/maj_securite.py [dossier contenant com.parquet, dep.csv, reg.csv]

Sans argument, les trois fichiers sont téléchargés. La dernière année est retenue.
"""
import gzip
import io
import json
import sys
from pathlib import Path

import pandas as pd
import requests

RESSOURCES = {"com.parquet": "604d71b8-337d-4869-9226-49e01bae87df",
              "dep.csv": "2b27a675-e3bf-41ef-a852-5fb9ab483967",
              "reg.csv": "75753852-aca0-4c53-bfd4-a29513358d2f"}
SORTIE = Path(__file__).resolve().parents[1] / "donnees" / "delinquance.json.gz"

# Dans l'ordre d'affichage ; le premier est rapporté aux logements, les autres aux habitants.
INDICATEURS = (
    "Cambriolages de logement",
    "Destructions et dégradations volontaires",
    "Vols de véhicule",
    "Vols dans les véhicules",
    "Vols sans violence contre des personnes",
    "Violences physiques intrafamiliales",
    "Violences physiques hors cadre familial",
    "Violences sexuelles",
    "Escroqueries et fraudes aux moyens de paiement",
)


def zones(table, colonne):
    """{code: [habitants, logements, [faits par indicateur]]} pour les départements et régions."""
    resultat = {}
    for code, lignes in table.groupby(colonne):
        par_nom = lignes.set_index("indicateur")
        resultat[str(code)] = [int(lignes["insee_pop"].iloc[0]), int(lignes["insee_log"].iloc[0]),
                               [int(par_nom.at[i, "nombre"]) for i in INDICATEURS]]
    return resultat


def communes(table):
    """{code: [habitants, logements, [faits], non_diffuses]}.

    Pour un indicateur non diffusé, la valeur est la moyenne des communes non diffusées du
    département (publiée par le SSMSI) et le bit correspondant de non_diffuses vaut 1.
    """
    resultat = {}
    for ligne in table.itertuples():
        if ligne.indicateur not in INDICATEURS:
            continue
        rang = INDICATEURS.index(ligne.indicateur)
        e = resultat.setdefault(ligne.CODGEO_2026, [int(ligne.insee_pop), int(ligne.insee_log),
                                                    [None] * len(INDICATEURS), 0])
        if ligne.est_diffuse == "diff":
            e[2][rang] = int(ligne.nombre)
        else:
            moyenne = ligne.complement_info_nombre
            e[2][rang] = None if pd.isna(moyenne) else round(float(moyenne), 2)
            e[3] |= 1 << rang
    return resultat


def lire(dossier=None):
    sources = {}
    for nom, identifiant in RESSOURCES.items():
        if dossier:
            sources[nom] = Path(dossier) / nom
        else:
            r = requests.get(f"https://www.data.gouv.fr/api/1/datasets/r/{identifiant}", timeout=600)
            r.raise_for_status()
            sources[nom] = io.BytesIO(r.content)
    com = pd.read_parquet(sources["com.parquet"])
    options = dict(sep=";", decimal=",", dtype={"Code_departement": str, "Code_region": str})
    dep, reg = pd.read_csv(sources["dep.csv"], **options), pd.read_csv(sources["reg.csv"], **options)
    annee = int(com["annee"].max())
    dep, reg = dep[dep["annee"] == annee], reg[reg["annee"] == annee]
    departements = zones(dep, "Code_departement")
    france = [sum(d[0] for d in departements.values()), sum(d[1] for d in departements.values()),
              [sum(d[2][i] for d in departements.values()) for i in range(len(INDICATEURS))]]
    return {"annee": str(annee), "indicateurs": list(INDICATEURS), "france": france,
            "departements": departements, "regions": zones(reg, "Code_region"),
            "communes": communes(com[com["annee"] == annee])}


if __name__ == "__main__":
    donnees = lire(sys.argv[1] if len(sys.argv) > 1 else None)
    with gzip.open(SORTIE, "wt", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(donnees['communes'])} communes, {len(donnees['departements'])} départements, "
          f"année {donnees['annee']}, {SORTIE.stat().st_size // 1024} Ko")
