"""Fiche de séance d'une page (PDF) : l'essentiel du dossier à garder sous les yeux.

Mise en page seulement : les données sont collectées par `onglet_seance`. Les questions viennent
du modèle d'IA (`questions_ia`) quand elles sont fournies, sinon de règles appliquées aux chiffres.
"""
import datetime
import os
import re

import charte
import ui

FONTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "fonts")
MARGE, LARGEUR, GOUTTIERE, BAS = 12, 186, 6, 282
COLONNE = (LARGEUR - GOUTTIERE) / 2

# (mot cherché dans l'intitulé BANATIC, libellé court)
THEMES = (
    ("eau (production", "eau"), ("assainissement collectif", "assainissement"),
    ("collecte des déchets", "déchets"), ("organisation de services réguliers", "mobilités"),
    ("plan local d'urbanisme", "PLU"), ("cohérence territoriale", "SCOT"),
    ("programme local de l'habitat", "habitat"), ("développement économique", "économie"),
    ("zones d'activité", "zones d'activité"), ("tourisme", "tourisme"), ("gemapi", "GEMAPI"),
    ("climat-air-énergie", "plan climat"), ("jeune enfant", "petite enfance"),
    ("activités sportives", "sport"), ("culturel", "culture"), ("voirie", "voirie"),
)


def propre(texte):
    """Retire ce que la police Manrope latin ne sait pas dessiner."""
    texte = str(texte).replace("\u202f", "\u00a0").replace("\u2192", "->")
    return "".join(c for c in texte if ord(c) < 0x2500)


def couper(texte, taille):
    texte = " ".join(str(texte).split())
    return texte if len(texte) <= taille else texte[:taille].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"


def euros(montant):
    if montant is None:
        return "n.d."
    if abs(montant) >= 1e6:
        return f"{ui.nombre(montant / 1e6, 1)} M€"
    return f"{ui.nombre(montant)} €"


def pourcentage(variation):
    """Variation signée, sans « -0 % »."""
    arrondi = round(variation)
    signe = "+" if arrondi > 0 else "-" if arrondi < 0 else ""
    return f"{signe}{ui.nombre(abs(arrondi))} %"


def themes(competences):
    noms = [c.lower() for c, _ in competences]
    return [libelle for mot, libelle in THEMES if any(mot in n for n in noms)]


def evolution(table, agregat, annees):
    """Variation en % entre le premier et le dernier exercice ; None si incalculable."""
    valeurs = table.get(agregat, {})
    debut = valeurs.get(annees[0], (None,))[0] if annees else None
    fin = valeurs.get(annees[-1], (None,))[0] if annees else None
    return (fin - debut) / debut * 100 if debut and fin is not None else None


def questions(donnees, maximum=4):
    """Questions d'ouverture, de la plus liée au numérique à la plus générale."""
    liste = ["Quels outils d'IA vos services utilisent-ils déjà, et avec quelles règles ?"]
    annees, table = donnees.get("finances") or ([], {})
    marches = [m for m in donnees.get("marches") or [] if m["numerique"]]
    if marches:
        liste.append(f"Le marché « {couper(marches[0]['objet'], 70)} » ({marches[0]['date'][:4]}) "
                     "répond-il à vos besoins, et quand sera-t-il renouvelé ?")
    if annees:
        personnel = table.get("Frais de personnel", {}).get(annees[-1], (None,))[0]
        depenses = table.get("Dépenses de fonctionnement", {}).get(annees[-1], (None,))[0]
        if personnel and depenses:
            liste.append(f"Le personnel représente {ui.nombre(personnel / depenses * 100)} % du "
                         "fonctionnement : quelles tâches répétitives alléger en premier ?")
        epargne = evolution(table, "Epargne brute", annees)
        dette = evolution(table, "Encours de dette", annees)
        if epargne is not None and epargne <= -10:
            liste.append(f"L'épargne brute a reculé de {ui.nombre(-epargne)} % depuis {annees[0]} : "
                         "quelles dépenses cherchez-vous à contenir ?")
        elif dette is not None and dette >= 20:
            liste.append(f"La dette a augmenté de {ui.nombre(dette)} % depuis {annees[0]} : "
                         "quelle marge reste pour de nouveaux projets ?")
    projets = donnees.get("projets") or []
    if projets:
        liste.append(f"Où en est le projet « {couper(projets[0]['nom'], 70)} » "
                     f"(Fonds vert {projets[0]['annee']}) ?")
    liste.append("Quelle décision, aujourd'hui, manque le plus de données pour être prise ?")
    return liste[:maximum]


def _titre(pdf, x, y, largeur, texte):
    pdf.set_xy(x, y)
    pdf.set_font(charte.POLICE, "B", 10.5)
    pdf.set_text_color(*charte.rvb(charte.BLEU))
    pdf.cell(largeur, 5.5, propre(texte))
    pdf.set_draw_color(*charte.rvb(charte.ORANGE))
    pdf.set_line_width(0.6)
    pdf.line(x, y + 6.2, x + 14, y + 6.2)
    pdf.set_line_width(0.2)
    return y + 8


def _texte(pdf, x, y, largeur, texte, taille=8.5, gras=False, doux=False, puce=""):
    pdf.set_font(charte.POLICE, "B" if gras else "", taille)
    pdf.set_text_color(*charte.rvb(charte.TEXTE_DOUX if doux else charte.BLEU))
    retrait = 3 if puce else 0
    if puce:
        pdf.set_xy(x, y)
        pdf.cell(retrait, taille * 0.48, puce)
    pdf.set_xy(x + retrait, y)
    pdf.multi_cell(largeur - retrait, taille * 0.48, propre(texte), align="L",
                   new_x="LMARGIN", new_y="NEXT")
    return pdf.get_y() + 0.6


def _chiffres(pdf, y, chiffres):
    """Bandeau de quatre chiffres clés, chacun avec son repère."""
    largeur = (LARGEUR - 3 * 3) / 4
    for i, (libelle, valeur, repere) in enumerate(chiffres[:4]):
        x = MARGE + i * (largeur + 3)
        pdf.set_fill_color(*charte.rvb(charte.GRIS_CLAIR))
        pdf.rect(x, y, largeur, 18, "F")
        _texte(pdf, x + 2, y + 1.5, largeur - 3, libelle, 7, doux=True)
        _texte(pdf, x + 2, y + 6, largeur - 3, valeur, 14, gras=True)
        _texte(pdf, x + 2, y + 13, largeur - 3, couper(repere, 34), 6.5, doux=True)
    return y + 22


def _mettre_en_page(donnees, densite):
    """Une version de la fiche ; `densite` réduit les listes quand la page déborde."""
    from fpdf import FPDF

    nb_elus, nb_projets, nb_marches, longueur = (
        (9, 4, 3, 120), (7, 3, 2, 90), (5, 2, 1, 70))[densite]
    pdf = FPDF(format="A4")
    for style, graisse in (("", 400), ("B", 700)):
        pdf.add_font(charte.POLICE, style, os.path.join(FONTES, f"manrope-latin-{graisse}.ttf"))
    pdf.set_auto_page_break(False)
    pdf.set_margins(MARGE, MARGE, MARGE)
    pdf.c_margin = 0
    pdf.add_page()
    droite = MARGE + COLONNE + GOUTTIERE

    y = _texte(pdf, MARGE, 10, LARGEUR, couper(donnees["titre"], 90), 17, gras=True)
    y = _texte(pdf, MARGE, y, LARGEUR,
               f"{donnees['type']} · préparé le {donnees['date']} · document interne Public IA", 8, doux=True)
    contact = donnees.get("contact") or {}
    ligne = " · ".join(x for x in (contact.get("adresse"), contact.get("telephone"),
                                   contact.get("courriel"), contact.get("site")) if x)
    if ligne:
        y = _texte(pdf, MARGE, y, LARGEUR, couper(ligne, 170), 8)
    y = _chiffres(pdf, y + 1.5, donnees.get("chiffres") or [])

    # Exécutif et constats
    gauche = _titre(pdf, MARGE, y, COLONNE, "Exécutif")
    elus = donnees.get("elus") or []
    if not elus:
        gauche = _texte(pdf, MARGE, gauche, COLONNE, "Non disponible dans le Répertoire national des élus.",
                        doux=True)
    for nom, fonction in elus[:nb_elus]:
        fonction = re.sub(r" du conseil (communautaire|municipal|départemental|régional|métropolitain)", "",
                          fonction, flags=re.IGNORECASE)
        gauche = _texte(pdf, MARGE, gauche, COLONNE, couper(f"{nom}, {fonction}", 62), 8)
    if len(elus) > nb_elus:
        gauche = _texte(pdf, MARGE, gauche, COLONNE, f"et {len(elus) - nb_elus} autres avec une fonction.",
                        7.5, doux=True)
    bas_droite = _titre(pdf, droite, y, COLONNE, "Constats")
    for constat in donnees.get("constats") or ["Aucun constat calculable."]:
        bas_droite = _texte(pdf, droite, bas_droite, COLONNE, constat, 8, puce="•")
    y = max(gauche, bas_droite) + 3

    # Finances et compétences
    annees, table = donnees.get("finances") or ([], {})
    gauche = _titre(pdf, MARGE, y, COLONNE, f"Finances {annees[-1]}" if annees else "Finances")
    if not annees:
        gauche = _texte(pdf, MARGE, gauche, COLONNE, "Comptes non disponibles.", doux=True)
    for agregat, valeurs in table.items():
        montant = valeurs.get(annees[-1], (None,))[0]
        variation = evolution(table, agregat, annees)
        pdf.set_font(charte.POLICE, "", 8)
        pdf.set_text_color(*charte.rvb(charte.BLEU))
        pdf.set_xy(MARGE, gauche)
        pdf.cell(48, 4.2, propre(agregat.replace("Epargne", "Épargne")))
        pdf.set_font(charte.POLICE, "B", 8)
        pdf.cell(21, 4.2, propre(euros(montant)), align="R")
        pdf.set_font(charte.POLICE, "", 7)
        pdf.set_text_color(*charte.rvb(charte.TEXTE_DOUX))
        pdf.cell(COLONNE - 69, 4.2, "" if variation is None else pourcentage(variation), align="R")
        gauche += 4.4
    if annees:
        duree = donnees.get("desendettement")
        note = f"Évolution depuis {annees[0]}, comptes consolidés (OFGL)."
        if duree is not None:
            gauche = _texte(pdf, MARGE, gauche + 0.5, COLONNE,
                            f"Désendettement : {ui.nombre(duree, 1)} années", 8, gras=True)
        gauche = _texte(pdf, MARGE, gauche, COLONNE, note, 7, doux=True)

    bas_droite = _titre(pdf, droite, y, COLONNE, "Compétences intercommunales")
    groupement = donnees.get("groupement")
    if not groupement:
        bas_droite = _texte(pdf, droite, bas_droite, COLONNE, "Sans objet ou non disponibles.", doux=True)
    else:
        competences = groupement["competences"]
        bas_droite = _texte(pdf, droite, bas_droite, COLONNE,
                            f"{couper(groupement['nom'], 60)} : {len(competences)} compétences.", 8, gras=True)
        bas_droite = _texte(pdf, droite, bas_droite, COLONNE, ", ".join(themes(competences)) + ".", 8)
        numerique = [c for c, _ in competences
                     if any(m in c.lower() for m in ("communications électroniques", "information", "numérique"))]
        if numerique:
            bas_droite = _texte(pdf, droite, bas_droite, COLONNE,
                                "Numérique : " + couper(" ; ".join(numerique), longueur), 8)
    numerique = donnees.get("numerique") or {}
    faits = []
    if "delegue" in numerique:
        designation = numerique["delegue"]
        faits.append(f"délégué à la protection des données déclaré ({designation['date'][:4]})" if designation
                     else "délégué à la protection des données non trouvé")
    if "lieux" in numerique:
        faits.append(f"{numerique['lieux']} lieux de médiation numérique")
    if faits:
        bas_droite = _texte(pdf, droite, bas_droite, COLONNE, "Maturité : " + ", ".join(faits) + ".", 8)
    y = max(gauche, bas_droite) + 3

    # Projets, programmes et marchés
    y = _titre(pdf, MARGE, y, LARGEUR, "Projets, programmes et marchés")
    for nom, villes in donnees.get("programmes") or []:
        if villes:
            y = _texte(pdf, MARGE, y, LARGEUR, couper(f"{nom} : {', '.join(villes)}.", longueur), 8, puce="•")
    for p in (donnees.get("projets") or [])[:nb_projets]:
        y = _texte(pdf, MARGE, y, LARGEUR,
                   f"Fonds vert {p['annee']} : {couper(p['nom'], longueur)} ({euros(p['montant'])})", 8, puce="•")
    rapport = donnees.get("rapport")
    if rapport:
        ligne = f"Rapport d'activité {rapport['annee']} : {couper(rapport['auteur'], 70)} (lien)"
        debut = y
        y = _texte(pdf, MARGE, y, LARGEUR, ligne, 8, puce="•")
        pdf.link(MARGE, debut, LARGEUR, y - debut, rapport["url"])
    marches = donnees.get("marches")
    if marches is None:
        y = _texte(pdf, MARGE, y, LARGEUR, "Marchés publics non consultés.", 7.5, doux=True)
    else:
        numeriques = [m for m in marches if m["numerique"]]
        y = _texte(pdf, MARGE, y, LARGEUR,
                   f"Marchés publiés : {len(marches)}, dont {len(numeriques)} dans le numérique "
                   "(publication incomplète).", 8, puce="•")
        for m in numeriques[:nb_marches]:
            y = _texte(pdf, MARGE, y, LARGEUR,
                       f"{m['date'][:4]} : {couper(m['objet'], longueur)} ({euros(m['montant'])})", 7.5, doux=True)
    y += 3

    suggerees = donnees.get("questions_ia")
    y = _titre(pdf, MARGE, y, LARGEUR,
               "Questions à poser (suggestions de l'IA, à relire)" if suggerees else "Questions à poser")
    for i, question in enumerate(suggerees or questions(donnees), 1):
        y = _texte(pdf, MARGE, y, LARGEUR, question, 9, puce=f"{i}.")

    # Le reste de la page sert aux notes prises en séance
    if y + 18 < BAS - 6:
        y = _titre(pdf, MARGE, y + 3, LARGEUR, "Notes")
        pdf.set_draw_color(*charte.rvb(charte.GRIS_CLAIR))
        ligne_y = y + 5
        while ligne_y < BAS - 4:
            pdf.line(MARGE, ligne_y, MARGE + LARGEUR, ligne_y)
            ligne_y += 7

    _texte(pdf, MARGE, BAS + 3, LARGEUR,
           "Sources : INSEE, annuaire de l'administration, Répertoire national des élus, OFGL, BANATIC, "
           "Fonds vert, Caisse des Dépôts, DECP, CNIL, médiation numérique, sites officiels. Données ouvertes à vérifier avant la séance.", 6.5, doux=True)
    return pdf, y


def generer(donnees):
    """Octets du PDF, toujours sur une page."""
    donnees = {**donnees, "date": donnees.get("date") or datetime.date.today().strftime("%d/%m/%Y")}
    for densite in range(3):
        pdf, bas = _mettre_en_page(donnees, densite)
        if bas <= BAS:
            break
    return bytes(pdf.output())
