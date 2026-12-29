"""Onglet « Corpus » : les documents d'une collectivité, interrogeables et exportables."""
import requests
import streamlit as st

import corpus
import onglet_seance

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


def _contenu(dossier, territoire, titre, documents):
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
    st.download_button("Exporter le corpus (.zip)", corpus.exporter(documents, titre),
                       file_name=f"corpus_{territoire}.zip", mime="application/zip")
    st.caption("Gardez cet export : il se réimporte ci-dessus si l'hébergement efface son disque.")


def _questions(territoire, titre, documents, interroger):
    st.markdown("#### Interroger le corpus")
    confies = [d for d in documents if d["confie"]]
    inclure = bool(confies) and st.checkbox(
        f"Inclure les {len(confies)} document(s) confié(s) : leurs extraits partiront vers le modèle "
        "(OpenRouter)", value=False, key=f"confies_{territoire}")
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
        _questions(territoire, titre, documents, interroger)
        _contenu(dossier, territoire, titre, documents)
    else:
        st.caption("Aucun document pour ce territoire. Collectez les documents publics ou déposez les vôtres.")
    _collecte(dossier, territoire, code, kind, communes, cle_exa, {d["url"] for d in documents if d["url"]})
    _depot(dossier, territoire)
