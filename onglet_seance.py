"""Onglet « Préparer la séance » : ce que l'open data dit de la collectivité."""
import datetime
import os
import tempfile
import time

import pandas as pd
import requests
import streamlit as st

import fiche
import maturite
import questions_ia
import rapports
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


_delegue = st.cache_data(ttl=JOUR, show_spinner=False)(maturite.delegue)
_mediation = st.cache_data(ttl=JOUR, show_spinner=False)(maturite.mediation)


@st.cache_data(ttl=JOUR, show_spinner=False)
def _algorithmes(_cle, nom, site):
    return maturite.algorithmes(_cle, nom, site)


@st.cache_data(ttl=JOUR, show_spinner=False)
def _rapports(_cle, nom, site):
    return rapports.chercher(_cle, nom, site)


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


def _date(iso):
    return "/".join(reversed(iso.split("-"))) if iso else "date inconnue"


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


def _questions(messages, interroger):
    """Une seule demande par jeu de données : le bouton de téléchargement relance la page."""
    memoire = st.session_state.setdefault("seance_questions", {})
    cle = (st.session_state.get("llm_model"), messages[-1]["content"])
    if cle not in memoire:
        lues = questions_ia.lire(interroger(messages))
        if not lues:
            raise ValueError("réponse inexploitable")
        memoire[cle] = lues
    return memoire[cle]


def _essayer(fonction, defaut=None):
    """Pour la fiche : une source en panne laisse sa case vide."""
    try:
        return fonction()
    except ERREURS as e:
        print(f"Erreur fiche de séance : {e}")
        return defaut


def _siren_epci(code, kind, communes):
    if kind in seance.EPCI:
        return code
    if kind == "communes" and communes is not None:
        membre = communes[communes["code_insee"] == code]["codes_siren_des_epci"].dropna()
        return str(membre.iloc[0]) if not membre.empty else ""
    return ""


def _departements_region(code, kind, communes):
    if kind != "regions" or communes is None:
        return ()
    membres = communes[communes["code_insee_de_la_region"] == code]
    return tuple(sorted(membres["code_insee_du_departement"].dropna().unique()))


def _auteurs_rapports(code, kind, communes, contact):
    """[(nom, site)] : la collectivité et, pour une commune, son intercommunalité."""
    auteurs = [(contact["nom"], contact["site"])] if contact and contact["site"] else []
    siren = _siren_epci(code, kind, communes) if kind == "communes" else ""
    if siren:
        epci = _essayer(lambda: _annuaire(siren, "EPCI", ()))
        if epci and epci["site"]:
            auteurs.append((epci["nom"], epci["site"]))
    return auteurs


def donnees_fiche(code, kind, titre, type_label, communes, indicators, note, get_elus, siren_marches, cle_exa=None):
    """Rassemble ce que la fiche affiche ; les lectures sont celles, en cache, du dossier."""
    contact = _essayer(lambda: _annuaire(code, kind, _departements_region(code, kind, communes)))
    siren = code if kind in seance.EPCI else (contact or {}).get("siren", "")
    finances = _essayer(lambda: _finances(code, kind), ([], {}))
    siren_epci = _siren_epci(code, kind, communes)
    groupement = _essayer(lambda: seance.lire_competences(siren_epci)[0]) if siren_epci else None

    tableau = get_elus(code, kind)[0]
    executif = []
    if tableau is not None:
        executif = [(f"{e['Prénom']} {e['Nom']}", e["Fonction"])
                    for _, e in tableau[tableau["Fonction"] != ""].iterrows()]

    chiffres = []
    population = indicators.get("Population")
    if population:
        chiffres.append(("Population", ui.nombre(population), "habitants"))
    for ligne in note["lignes"]:
        if ligne["texte"] is None:
            continue
        repere = " · ".join(f"{nom} {valeur}" for nom, _, valeur in ligne["reperes"][:1])
        unite = {"niveau-de-vie": " €", "pauvrete": " %"}.get(ligne["ancre"], "")
        chiffres.append((ligne["titre"], ligne["texte"] + unite, repere or ligne["legende"]))
    constats = [f"{l['titre']} : {l['constat']}" for l in note["lignes"] if l["constat"]]
    if note["constat_age"]:
        constats.append(note["constat_age"])

    rapport = None
    if cle_exa:
        for nom, site in _auteurs_rapports(code, kind, communes, contact):
            trouves = _essayer(lambda: _rapports(cle_exa, nom, site))
            if trouves and trouves["activite"]:
                dernier = trouves["activite"][0]
                rapport = {"auteur": nom, "annee": dernier["annee"], "url": dernier["url"],
                           "passages": trouves["passages"]}
                break

    numerique = {}
    if siren:
        trouve = _essayer(lambda: (_delegue(siren),))  # None en cas de panne, (None,) si non déclaré
        if trouve:
            numerique["delegue"] = trouve[0]
    codes = maturite.codes_communes(code, kind, communes)
    if codes:
        lieux = _essayer(lambda: _mediation(codes))
        if lieux is not None:
            numerique["lieux"] = len(lieux)

    projets = _essayer(lambda: _fonds_vert(code, kind), [])
    marches = None
    if siren and siren == siren_marches:
        marches = _essayer(lambda: _marches(siren))
    return {
        "titre": titre, "type": type_label, "contact": contact, "chiffres": chiffres,
        "constats": constats, "elus": executif, "finances": finances,
        "desendettement": seance.desendettement(finances[1], finances[0][-1]) if finances[0] else None,
        "groupement": groupement,
        "programmes": _essayer(lambda: _programmes(code, kind), []),
        "projets": sorted(projets, key=lambda p: (p["annee"], p["montant"] or 0), reverse=True),
        "marches": marches, "rapport": rapport, "numerique": numerique,
    }


def afficher(code, kind, titre, type_label, communes, cle_exa, indicators, note, get_elus, interroger=None):
    if kind not in ("communes", "EPCI", "intercommunalites", "departements", "regions"):
        st.info("Le dossier de séance concerne les communes, intercommunalités, départements et régions.")
        return
    if st.button("Ouvrir le dossier de séance", type="primary"):
        st.session_state.seance = code
    if st.session_state.get("seance") != code:
        st.caption("Contacts, finances, compétences, marchés publics, projets financés et documents, "
                   "tirés de sources ouvertes.")
        return

    zone_fiche = st.container()
    departements = _departements_region(code, kind, communes)
    contact = None
    siren = code if kind in seance.EPCI else ""

    def contacts():
        nonlocal contact, siren
        contact = _annuaire(code, kind, departements)
        if not contact:
            st.write("Aucune fiche trouvée dans l'annuaire de l'administration.")
            return
        siren = siren or contact["siren"]
        lignes = [_lien("Site officiel", contact["site"]) if contact["site"] else "",
                  _texte(contact["adresse"]), _texte(contact["telephone"]), _texte(contact["courriel"])]
        st.markdown(f"**{_texte(contact['nom'])}**  \n" + "  \n".join(x for x in lignes if x))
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
        st.dataframe(pd.DataFrame(lignes), hide_index=True, width="stretch")
        duree = seance.desendettement(table, derniere)
        if duree is not None:
            st.markdown(f"**Capacité de désendettement {derniere} : {ui.nombre(duree, 1)} années** "
                        "(encours de dette rapporté à l'épargne brute).")
        st.caption("Source : Observatoire des finances et de la gestion publique locales, comptes consolidés.")

    def competences():
        siren_epci = _siren_epci(code, kind, communes)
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

    def maturite_numerique():
        st.markdown("**Délégué à la protection des données**")
        if not siren:
            st.write("SIREN inconnu : la désignation ne peut pas être vérifiée.")
        else:
            designation = _delegue(siren)
            if designation:
                suite = " ; ".join(_texte(x) for x in (designation["type"].lower(), designation["organisme"],
                                                       designation["contact"]) if x)
                st.write(f"Désignation déclarée à la CNIL le {_date(designation['date'])} ({suite}).")
            else:
                st.write("Aucune désignation trouvée sous ce SIREN dans la liste de la CNIL. À confirmer : "
                         "un organisme public doit en désigner un.")

        st.markdown("**Algorithmes et intelligence artificielle**")
        st.caption(maturite.OBLIGATION_ALGORITHMES)
        if not contact or not contact["site"]:
            st.write("Site officiel inconnu.")
        elif not cle_exa:
            st.write("Avec une clé Exa, le site officiel est fouillé ici.")
        else:
            pages = _algorithmes(cle_exa, contact["nom"], contact["site"])
            if pages:
                st.markdown("Pages du site officiel qui abordent le sujet, à lire pour savoir s'il s'agit "
                            "d'un registre :\n\n" + "\n".join(f"- {_lien(p['titre'], p['url'])}" for p in pages))
            else:
                st.write("Aucune page trouvée sur le site officiel à ce sujet.")

        st.markdown("**Médiation numérique sur le territoire**")
        codes = maturite.codes_communes(code, kind, communes)
        if not codes:
            st.write("Non détaillée à cette échelle.")
            return
        lieux = _mediation(codes)
        if not lieux:
            st.write("Aucun lieu recensé par la cartographie nationale.")
            return
        st.write(f"{len(lieux)} lieux recensés dans {len({l['commune'] for l in lieux})} commune(s).")
        st.dataframe(pd.DataFrame(
            [{"Commune": l["commune"], "Lieu": l["nom"], "Services": ", ".join(l["services"]),
              "Mis à jour": l["maj"]} for l in lieux]), hide_index=True, width="stretch")
        st.caption("Sources : CNIL et Cartographie nationale des lieux de médiation numérique (data.gouv.fr).")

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
                hide_index=True, width="stretch")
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
                hide_index=True, width="stretch",
                column_config={"Projet": st.column_config.TextColumn(width="large")})
        st.caption("Sources : Fonds vert 2023 à 2025 (50 projets au plus par année) et Caisse des Dépôts.")

    def publications():
        organisation = _publications(siren, contact["nom"] if contact else titre)
        if not organisation:
            st.write("Aucune organisation portant ce SIREN trouvée sur data.gouv.fr.")
            return
        st.markdown(f"{_lien(organisation['nom'], organisation['url'])} : "
                    f"{organisation['total']} jeux de données publiés.")
        st.markdown("\n".join(f"- {_lien(t, u)} ({d})" for t, u, d in organisation["jeux"]))

    def annuels():
        if not contact or not contact["site"]:
            st.write("Site officiel inconnu : les rapports ne peuvent pas être cherchés.")
            return
        if not cle_exa:
            st.markdown(f"Ils sont publiés sur le {_lien('site officiel', contact['site'])}. Avec une clé Exa, "
                        "ils sont cherchés et listés ici.")
            return
        for nom, site in _auteurs_rapports(code, kind, communes, contact):
            trouves = _rapports(cle_exa, nom, site)
            st.markdown(f"**{_texte(nom)}**")
            documents_trouves = trouves["activite"] + trouves["services"]
            if documents_trouves:
                st.markdown("\n".join(
                    f"- {_lien(d['titre'], d['url'])}{' (' + d['annee'] + ')' if d['annee'] else ''}"
                    for d in documents_trouves))
            else:
                st.write("Aucun rapport annuel trouvé sur son site.")
            if trouves["index"]:
                st.markdown(_lien("Page des rapports d'activité", trouves["index"]))
            if trouves["passages"]:
                with st.expander(f"Numérique et données dans le rapport {trouves['activite'][0]['annee']}"):
                    st.markdown("\n".join(f"- {_texte(p)}" for p in trouves["passages"]))
        st.caption("Recherche Exa limitée aux sites officiels ; la liste peut être incomplète.")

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
                          ("Maturité numérique et IA", maturite_numerique),
                          ("Marchés publics", marches), ("Projets et programmes", projets),
                          ("Données publiées par la collectivité", publications),
                          ("Rapports d'activité et rapports annuels", annuels),
                          ("Documents à consulter", documents)):
        _rubrique(nom, fonction)

    # Rempli en dernier pour reprendre les marchés s'ils viennent d'être cherchés
    with zone_fiche:
        avec_ia = interroger is not None and st.checkbox(
            "Faire rédiger les questions par l'IA", value=True, key="seance_ia")
        if st.button("Préparer la fiche d'une page (PDF)"):
            st.session_state.seance_fiche = code
        if st.session_state.get("seance_fiche") == code:
            with st.spinner("Mise en page de la fiche..."):
                donnees = donnees_fiche(code, kind, titre, type_label, communes, indicators, note, get_elus,
                                        st.session_state.get("seance_marches"), cle_exa)
            if avec_ia:
                with st.spinner("Rédaction des questions par l'IA..."):
                    try:
                        donnees["questions_ia"] = _questions(questions_ia.messages(donnees), interroger)
                    except ERREURS + (RuntimeError,) as e:
                        print(f"Erreur questions IA : {e}")
                        st.warning(f"L'IA n'a pas répondu ({e}). La fiche reprend les questions "
                                   "tirées des chiffres.")
            pdf = fiche.generer(donnees)
            st.download_button("Télécharger la fiche", pdf, file_name=f"fiche_seance_{code}.pdf",
                               mime="application/pdf", type="primary")
            if donnees["marches"] is None:
                st.caption("Pour inclure les marchés publics, lancez leur recherche plus bas.")
            if donnees.get("questions_ia"):
                st.markdown("**Questions suggérées par l'IA, à relire avant la séance**\n\n" + "\n".join(
                    f"{i}. {_texte(q)}" for i, q in enumerate(donnees["questions_ia"], 1)))
