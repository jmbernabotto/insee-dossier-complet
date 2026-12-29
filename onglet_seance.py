"""Onglet « Préparer la séance » : ce que l'open data dit de la collectivité."""
import datetime
import os
import tempfile
import time

import pandas as pd
import requests
import streamlit as st

import seance
import ui
import web

ERREURS = (requests.exceptions.RequestException, ValueError, KeyError, OSError)
JOUR = 86400

_annuaire = st.cache_data(ttl=JOUR, show_spinner=False)(seance.annuaire)
_finances = st.cache_data(ttl=JOUR, show_spinner=False)(seance.finances)
_fonds_vert = st.cache_data(ttl=JOUR, show_spinner=False)(seance.fonds_vert)
_programmes = st.cache_data(ttl=JOUR, show_spinner=False)(seance.programmes)
_publications = st.cache_data(ttl=JOUR, show_spinner=False)(seance.publications)


@st.cache_data(ttl=JOUR, show_spinner=False)
def _marches(siren):
    chemin = os.path.join(tempfile.gettempdir(), "decp.parquet")
    if not os.path.exists(chemin) or time.time() - os.path.getmtime(chemin) > JOUR:
        seance.telecharger(seance.DECP, chemin)
    return seance.marches(chemin, siren)


def _rubrique(titre, fonction):
    """Affiche une rubrique ; une source en panne n'empêche pas de lire les autres."""
    st.markdown(f"#### {titre}")
    try:
        with st.spinner("Lecture de la source..."):
            fonction()
    except ERREURS as e:
        print(f"Erreur séance ({titre}) : {e}")
        st.warning("Source momentanément indisponible. Rouvrez le dossier pour réessayer.")


def _euros(montant):
    if montant is None:
        return "n.d."
    if abs(montant) >= 1e6:
        return f"{ui.nombre(montant / 1e6, 1)} M€"
    return f"{ui.nombre(montant)} €"


def _texte(valeur):
    """Texte venu d'une source ouverte, sans mise en forme Markdown."""
    return "".join("\\" + c if c in "\\`*_[]<>#|$" else c for c in str(valeur))


def _lien(libelle, url):
    if str(url).startswith(("https://", "http://")):
        return f"[{_texte(libelle)}]({str(url).replace(' ', '%20').replace(')', '%29')})"
    return _texte(libelle)


def afficher(code, kind, titre, type_label, communes, cle_exa):
    if kind not in ("communes", "EPCI", "intercommunalites", "departements", "regions"):
        st.info("Le dossier de séance concerne les communes, intercommunalités, départements et régions.")
        return
    if st.button("Ouvrir le dossier de séance", type="primary"):
        st.session_state.seance = code
    if st.session_state.get("seance") != code:
        st.caption("Contacts, finances, compétences, marchés publics, projets financés et documents, "
                   "tirés de sources ouvertes.")
        return

    departements = ()
    if kind == "regions" and communes is not None:
        membres = communes[communes["code_insee_de_la_region"] == code]
        departements = tuple(sorted(membres["code_insee_du_departement"].dropna().unique()))
    fiche = None
    siren = code if kind in seance.EPCI else ""

    def contacts():
        nonlocal fiche, siren
        fiche = _annuaire(code, kind, departements)
        if not fiche:
            st.write("Aucune fiche trouvée dans l'annuaire de l'administration.")
            return
        siren = siren or fiche["siren"]
        lignes = [_lien("Site officiel", fiche["site"]) if fiche["site"] else "",
                  _texte(fiche["adresse"]), _texte(fiche["telephone"]), _texte(fiche["courriel"])]
        st.markdown(f"**{_texte(fiche['nom'])}**  \n" + "  \n".join(x for x in lignes if x))
        st.caption("Source : annuaire de l'administration (DILA). Les élus sont dans l'onglet « Liste des élus ».")

    def finances():
        annees, table = _finances(code, kind)
        if not annees:
            st.write("Aucun compte publié par l'OFGL pour cette collectivité.")
            return
        derniere = annees[-1]
        lignes = []
        for agregat, valeurs in table.items():
            ligne = {"Agrégat": agregat.replace("Epargne", "Épargne")}
            for annee in annees:
                ligne[annee] = _euros(valeurs.get(annee, (None, None))[0])
            par_habitant = valeurs.get(derniere, (None, None))[1]
            ligne[f"€ par habitant {derniere}"] = "n.d." if par_habitant is None else ui.nombre(par_habitant)
            lignes.append(ligne)
        st.dataframe(pd.DataFrame(lignes), hide_index=True, use_container_width=True)
        duree = seance.desendettement(table, derniere)
        if duree is not None:
            st.markdown(f"**Capacité de désendettement {derniere} : {ui.nombre(duree, 1)} années** "
                        "(encours de dette rapporté à l'épargne brute).")
        st.caption("Source : Observatoire des finances et de la gestion publique locales, comptes consolidés.")

    def competences():
        siren_epci = siren if kind in seance.EPCI else ""
        if kind == "communes" and communes is not None:
            membre = communes[communes["code_insee"] == code]["codes_siren_des_epci"].dropna()
            siren_epci = str(membre.iloc[0]) if not membre.empty else ""
        if not siren_epci:
            st.write("BANATIC décrit les compétences des intercommunalités, pas celles de ce type de collectivité.")
            return
        groupement, date = seance.lire_competences(siren_epci)
        if not groupement:
            st.write("Aucune intercommunalité à fiscalité propre trouvée pour ce territoire.")
            return
        if kind == "communes":
            st.markdown(f"La commune appartient à : **{_texte(groupement['nom'])}**.")
        mots = ("communications électroniques", "information", "numérique")
        numerique = [c for c, _ in groupement["competences"] if any(m in c.lower() for m in mots)]
        if numerique:
            st.markdown("**Numérique :** " + " ; ".join(_texte(c) for c in numerique))
        with st.expander(f"{len(groupement['competences'])} compétences exercées par l'intercommunalité"):
            st.markdown("\n".join(f"- {_texte(c)}{f' ({_texte(p)})' if p else ''}"
                                  for c, p in groupement["competences"]))
        st.caption(f"Source : BANATIC (ministère de l'Intérieur), export du {date}.")

    def marches():
        if not siren:
            st.write("SIREN inconnu : les marchés ne peuvent pas être recherchés.")
            return
        if st.button("Chercher les marchés (fichier d'environ 280 Mo, une fois par jour)"):
            st.session_state.seance_marches = siren
        if st.session_state.get("seance_marches") != siren:
            return
        tous = _marches(siren)
        if not tous:
            st.write("Aucun marché publié sous ce SIREN.")
        else:
            seuls = st.checkbox("Numérique seulement (logiciels, informatique, télécoms)", key="seance_num")
            retenus = [m for m in tous if m["numerique"] or not seuls]
            st.write(f"{len(tous)} marchés publiés, dont {sum(m['numerique'] for m in tous)} dans le numérique.")
            st.dataframe(pd.DataFrame(
                [{"Notifié le": m["date"], "Objet": m["objet"], "Montant (€ HT)": m["montant"],
                  "Titulaires": ", ".join(m["titulaires"])} for m in retenus]),
                hide_index=True, use_container_width=True)
        st.caption("Source : données essentielles de la commande publique, consolidées par Colmo sur "
                   "data.gouv.fr. La publication par les acheteurs est incomplète.")

    def projets():
        for nom, villes in _programmes(code, kind):
            if villes:
                st.markdown(f"**{nom}** : {_texte(', '.join(villes))}.")
            else:
                st.markdown(f"**{nom}** : aucune commune de ce territoire dans la liste.")
        if kind == "regions":
            st.write("Le Fonds vert n'est pas détaillé à l'échelle d'une région ici.")
            return
        laureats = _fonds_vert(code, kind)
        if not laureats:
            st.write("Aucun projet du Fonds vert trouvé.")
        else:
            st.dataframe(pd.DataFrame(
                [{"Année": p["annee"], "Projet": p["nom"], "Montant engagé (€)": p["montant"],
                  "Bénéficiaire": p["beneficiaire"], "Mesure": p["demarche"]} for p in laureats]),
                hide_index=True, use_container_width=True,
                column_config={"Projet": st.column_config.TextColumn(width="large")})
        st.caption("Sources : Fonds vert 2023 à 2025 (50 projets au plus par année) et Caisse des Dépôts.")

    def publications():
        organisation = _publications(siren, fiche["nom"] if fiche else titre)
        if not organisation:
            st.write("Aucune organisation portant ce SIREN trouvée sur data.gouv.fr.")
            return
        st.markdown(f"{_lien(organisation['nom'], organisation['url'])} : "
                    f"{organisation['total']} jeux de données publiés.")
        st.markdown("\n".join(f"- {_lien(t, u)} ({d})" for t, u, d in organisation["jeux"]))

    def documents():
        liens = [("Dossier complet INSEE", "https://www.insee.fr/fr/statistiques/2011101?geo="
                  f"{ {'communes': 'COM', 'departements': 'DEP', 'regions': 'REG'}.get(kind, 'EPCI')}-{code}"),
                 ("Comptes détaillés (OFGL)", "https://data.ofgl.fr"),
                 ("Fiche intercommunale (BANATIC)", "https://www.banatic.interieur.gouv.fr"),
                 ("Rapports des chambres régionales des comptes", "https://www.ccomptes.fr/fr/publications")]
        if siren:
            liens.append(("Marchés de l'acheteur sur decp.info", f"https://decp.info/acheteurs/{siren}"))
        st.markdown("\n".join(f"- {_lien(t, u)}" for t, u in liens))
        if not cle_exa:
            st.caption("Avec une clé Exa, les rapports, délibérations et projets de territoire sont cherchés ici.")
            return
        if st.button("Chercher les documents sur le web (Exa)"):
            st.session_state.seance_web = code
        if st.session_state.get("seance_web") != code:
            return
        for sujet, requete in (("Chambre des comptes", "rapport d'observations chambre régionale des comptes"),
                               ("Projet de territoire", "projet de territoire ou projet de mandat"),
                               ("Numérique et IA", "schéma directeur numérique, intelligence artificielle"),
                               ("Délibérations récentes", "délibérations du dernier conseil")):
            pages = web.rechercher(cle_exa, f"{titre} ({type_label}) : {requete}")
            st.markdown(f"**{sujet}**\n\n" + ("\n".join(
                f"- {_lien(p['titre'], p['url'])} {p['date']}" for p in pages) or "Rien trouvé."))
        st.caption("Résultats de recherche à vérifier avant de s'en servir.")

    st.caption(f"Dossier consulté le {datetime.date.today().strftime('%d/%m/%Y')}. Sources ouvertes, à vérifier "
               "avant la séance.")
    for nom, fonction in (("Contacts", contacts), ("Finances", finances), ("Compétences", competences),
                          ("Marchés publics", marches), ("Projets et programmes", projets),
                          ("Données publiées par la collectivité", publications),
                          ("Documents à consulter", documents)):
        _rubrique(nom, fonction)
