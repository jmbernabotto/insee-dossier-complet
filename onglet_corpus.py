"""Onglet « Corpus » : les documents d'une collectivité, interrogeables et exportables."""
import datetime

import requests
import streamlit as st

import corpus
import exploitation
import fiche
import onglet_seance
import seance

ERREURS = (requests.exceptions.RequestException, ValueError, KeyError, OSError, RuntimeError)
_texte, _lien = onglet_seance._texte, onglet_seance._lien


def _auteurs(code, kind, communes):
    """La collectivité et, pour une commune, son intercommunalité, avec leurs sites officiels."""
    departements = onglet_seance._departements_region(code, kind, communes)
    contact = onglet_seance._essayer(lambda: onglet_seance._annuaire(code, kind, departements))
    return onglet_seance._auteurs_rapports(code, kind, communes, contact)


def _collecte(dossier, territoire, code, kind, communes, cle_exa, presents):
    st.markdown("#### Collecter les documents publics")
    if not cle_exa:
        st.info("La recherche sur les sites officiels demande une clé Exa (`EXA_API_KEY`). "
                "Vous pouvez déposer des fichiers ci-dessous.")
        return
    cle_etat = f"corpus_propositions_{territoire}"
    if st.button("Chercher les documents sur les sites officiels"):
        with st.spinner("Recherche..."):
            auteurs = _auteurs(code, kind, communes)
            if not auteurs:
                st.warning("Aucun site officiel trouvé dans l'annuaire pour ce territoire.")
                return
            st.session_state[cle_etat] = corpus.proposer(cle_exa, auteurs)
    propositions = st.session_state.get(cle_etat)
    if propositions is None:
        return
    restantes = [p for p in propositions if p["url"] not in presents]
    if not restantes:
        st.write("Aucun nouveau document à proposer.")
        return
    with st.form(f"choix_{territoire}"):
        st.caption("Cochez ce qui vaut la peine d'être gardé : la recherche ramène aussi des pages sans intérêt.")
        choisies = []
        for categorie, _ in corpus.CATEGORIES:
            groupe = [p for p in restantes if p["categorie"] == categorie]
            if not groupe:
                continue
            st.markdown(f"**{categorie}**")
            for p in groupe:
                annee = f" ({p['annee']})" if p["annee"] else ""
                coche = st.checkbox(f"{_texte(p['titre'] or p['url'])}{annee}",
                                    key=f"doc_{territoire}_{p['url']}")
                st.caption(_lien(p["url"], p["url"]))
                if coche:
                    choisies.append(p)
        valide = st.form_submit_button("Ajouter au corpus", type="primary")
    if valide and choisies:
        echecs = []
        barre = st.progress(0.0, "Lecture des documents...")
        for i, p in enumerate(choisies, 1):
            try:
                pages = corpus.lire_document(cle_exa, p)
                if not pages:
                    raise ValueError("aucun texte")
                corpus.enregistrer(dossier, territoire, corpus.document(
                    p["titre"] or p["url"], pages, p["categorie"], p["url"], p["annee"]))
            except ERREURS as e:
                print(f"Erreur corpus ({p['url']}) : {e}")
                echecs.append(p["titre"] or p["url"])
            barre.progress(i / len(choisies), "Lecture des documents...")
        st.session_state[f"corpus_message_{territoire}"] = (len(choisies) - len(echecs), echecs)
        st.rerun()


def _depot(dossier, territoire):
    st.markdown("#### Déposer vos fichiers")
    with st.form(f"depot_{territoire}", clear_on_submit=True):
        fichiers = st.file_uploader("PDF, texte ou Markdown, ou un export de corpus (.zip)",
                                    type=["pdf", "txt", "md", "zip"], accept_multiple_files=True)
        confie = st.checkbox("Documents confiés par la collectivité (ne pas envoyer au modèle d'IA "
                             "sans mon accord)", value=True)
        if not st.form_submit_button("Ajouter les fichiers") or not fichiers:
            return
    ajoutes, echecs = 0, []
    for fichier in fichiers:
        try:
            if fichier.name.lower().endswith(".zip"):
                documents = corpus.reprendre(fichier.getvalue())
                exploitation.fusionner(dossier, territoire, corpus.reprendre_suivi(fichier.getvalue()))
            else:
                pages = corpus.pages_fichier(fichier.name, fichier.getvalue())
                if not pages:
                    raise ValueError("aucun texte (PDF scanné ?)")
                documents = [corpus.document(fichier.name, pages, confie=confie)]
            for doc in documents:
                corpus.enregistrer(dossier, territoire, doc)
                ajoutes += 1
        except ERREURS as e:
            echecs.append(f"{fichier.name} : {e}")
    st.session_state[f"corpus_message_{territoire}"] = (ajoutes, echecs)
    st.rerun()


def _inclure_confies(territoire, documents, cle):
    confies = [d for d in documents if d["confie"]]
    return bool(confies) and st.checkbox(
        f"Inclure les {len(confies)} document(s) confié(s) : leurs extraits partiront vers le modèle "
        "(OpenRouter)", value=False, key=f"{cle}_{territoire}")


def _competences(code, kind, communes):
    siren = onglet_seance._siren_epci(code, kind, communes)
    groupement = onglet_seance._essayer(lambda: seance.lire_competences(siren)[0]) if siren else None
    return fiche.themes(groupement["competences"]) if groupement else []


def _preparer(dossier, territoire, code, kind, titre, communes, documents, interroger):
    st.markdown("#### Préparer la formation")
    if not interroger:
        st.info("La synthèse et les exercices demandent une clé OpenRouter (`OPENROUTER_API_KEY`).")
        return
    inclure = _inclure_confies(territoire, documents, "confies_preparer")
    consultes = [d for d in documents if inclure or not d["confie"]]
    public = st.radio("Public de la formation", exploitation.PUBLICS, horizontal=True, key=f"public_{territoire}")
    gauche, droite = st.columns(2)
    demande = None
    if gauche.button("Rédiger la synthèse avant formation", width="stretch"):
        demande = "Synthèse avant formation"
    if droite.button("Proposer des exercices", width="stretch"):
        demande = f"Exercices pour les {public.lower()}"
    if demande:
        extraits = exploitation.passages(consultes)
        if not extraits:
            st.warning("Aucun passage exploitable dans les documents retenus.")
        else:
            messages = (exploitation.messages_synthese(extraits, titre) if demande.startswith("Synthèse")
                        else exploitation.messages_exercices(extraits, titre, public,
                                                             _competences(code, kind, communes)))
            try:
                with st.spinner("Rédaction à partir du corpus (une à deux minutes)..."):
                    texte = interroger(messages)
                douteuses = exploitation.citations_inconnues(texte, len(extraits))
                if douteuses:
                    texte = (f"> À vérifier : la réponse cite des extraits qui n'existent pas "
                             f"({', '.join(map(str, douteuses))}).\n\n{texte}")
                texte += "\n\n## Sources\n\n" + "\n".join(f"- {s}" for s in exploitation.sources(extraits))
                exploitation.garder_production(dossier, territoire, demande, texte)
            except ERREURS as e:
                st.warning(f"Le modèle n'a pas répondu : {e}")

    for nom, production in exploitation.charger(dossier, territoire)["productions"].items():
        with st.expander(f"{nom} (rédigé le {onglet_seance._date(production['date'])})",
                         expanded=nom == demande):
            st.markdown(production["texte"].replace("$", "\\$"))
            st.download_button("Télécharger", production["texte"], mime="text/markdown",
                               file_name=f"{'-'.join(corpus.mots(nom))}_{territoire}.md",
                               key=f"dl_{territoire}_{nom}")
    st.caption("Textes rédigés par l'IA : relisez-les et vérifiez les citations avant de les utiliser.")


def _notes(dossier, territoire):
    st.markdown("#### Notes de séance")
    notes = exploitation.charger(dossier, territoire)["notes"]
    if notes and notes[0]["a_reprendre"]:
        st.info(f"À reprendre depuis le {onglet_seance._date(notes[0]['date'])} : "
                f"{_texte(notes[0]['a_reprendre'])}")
    with st.form(f"note_{territoire}", clear_on_submit=True):
        jour = st.date_input("Date de la séance", value=datetime.date.today(), format="DD/MM/YYYY")
        public = st.radio("Public", exploitation.PUBLICS, horizontal=True)
        texte = st.text_area("Ce qui s'est dit, les questions posées, les réactions")
        suite = st.text_input("À reprendre la prochaine fois")
        if st.form_submit_button("Enregistrer la note") and (texte.strip() or suite.strip()):
            exploitation.ajouter_note(dossier, territoire, jour.isoformat(), public, texte, suite)
            st.rerun()
    if notes:
        with st.expander(f"{len(notes)} note(s) enregistrée(s)"):
            for n in notes:
                st.markdown(f"**{onglet_seance._date(n['date'])}** ({n['public'].lower()})  \n{_texte(n['notes'])}")
                if n["a_reprendre"]:
                    st.caption(f"À reprendre : {_texte(n['a_reprendre'])}")
    st.caption("Vos notes restent dans le corpus et son export ; elles ne sont pas envoyées au modèle.")


def _export(dossier, territoire, titre, documents):
    suivi = exploitation.charger(dossier, territoire)
    if not documents and not suivi["notes"]:
        return
    st.download_button("Exporter le corpus (.zip)",
                       corpus.exporter(documents, titre, suivi, exploitation.fichiers_export(suivi)),
                       file_name=f"corpus_{territoire}.zip", mime="application/zip")
    st.caption("Documents, synthèses et notes. Gardez cet export : il se réimporte ci-dessous si "
               "l'hébergement efface son disque.")


def _contenu(dossier, territoire, documents):
    st.markdown(f"#### Corpus : {len(documents)} document(s)")
    for doc in documents:
        ligne, bouton = st.columns([6, 1])
        nom = _lien(doc["titre"], doc["url"]) if doc["url"] else _texte(doc["titre"])
        pages = sum(1 for p in doc["pages"] if p["page"])
        details = [doc["categorie"], doc["annee"], f"{pages} pages" if pages else "sans pagination",
                   "confié" if doc["confie"] else "",
                   # Une page qui ne fait que pointer vers le document n'apporte rien au corpus
                   "texte très court, à vérifier" if sum(len(p["texte"]) for p in doc["pages"]) < 1000 else ""]
        ligne.markdown(f"{nom}  \n{' · '.join(d for d in details if d)}")
        if bouton.button("Retirer", key=f"retirer_{territoire}_{doc['id']}"):
            corpus.supprimer(dossier, territoire, doc["id"])
            st.rerun()


def _questions(territoire, titre, documents, interroger):
    st.markdown("#### Interroger le corpus")
    inclure = _inclure_confies(territoire, documents, "confies")
    with st.form(f"question_{territoire}"):
        question = st.text_input("Votre question",
                                 placeholder="Quelles sont les priorités numériques de la collectivité ?")
        envoyee = st.form_submit_button("Demander", type="primary")
    cle_etat = f"corpus_reponse_{territoire}"
    if envoyee and question.strip():
        consultes = [d for d in documents if inclure or not d["confie"]]
        extraits = corpus.chercher(consultes, question)
        reponse = ""
        if extraits and interroger:
            try:
                with st.spinner("Lecture des extraits..."):
                    reponse = interroger(corpus.messages(question, extraits, titre))
            except ERREURS as e:
                st.warning(f"Le modèle n'a pas répondu : {e}")
        st.session_state[cle_etat] = (question, reponse, [
            (corpus.reference(e), e["doc"]["url"], e["texte"]) for e in extraits])
    if cle_etat not in st.session_state:
        return
    question, reponse, sources = st.session_state[cle_etat]
    st.markdown(f"**{_texte(question)}**")
    if not sources:
        st.write("Aucun passage du corpus ne correspond à cette question.")
        return
    if reponse:
        st.markdown(reponse.replace("$", "\\$"))
    elif not interroger:
        st.caption("Sans clé OpenRouter, seuls les passages les plus proches sont affichés.")
    for i, (reference, url, texte) in enumerate(sources, 1):
        with st.expander(f"[{i}] {_texte(reference)}"):
            st.write(_texte(texte))
            if url:
                st.markdown(_lien("Ouvrir le document", url))


def afficher(code, kind, titre, communes, cle_exa, interroger, dossier):
    if kind not in ("communes", "EPCI", "intercommunalites", "departements", "regions"):
        st.info("Le corpus concerne les communes, intercommunalités, départements et régions.")
        return
    territoire = f"{kind}_{code}"
    ajoutes, echecs = st.session_state.pop(f"corpus_message_{territoire}", (None, []))
    if ajoutes:
        st.success(f"{ajoutes} document(s) ajouté(s).")
    if echecs:
        st.warning("Non ajoutés : " + " ; ".join(_texte(e) for e in echecs))
    documents = corpus.lister(dossier, territoire)
    if documents:
        _preparer(dossier, territoire, code, kind, titre, communes, documents, interroger)
        _questions(territoire, titre, documents, interroger)
        _contenu(dossier, territoire, documents)
    else:
        st.caption("Aucun document pour ce territoire. Collectez les documents publics ou déposez les vôtres.")
    _notes(dossier, territoire)
    _export(dossier, territoire, titre, documents)
    _collecte(dossier, territoire, code, kind, communes, cle_exa, {d["url"] for d in documents if d["url"]})
    _depot(dossier, territoire)
