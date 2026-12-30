"""La note de territoire : une colonne de lecture, les repères en marge.

Tous les textes venus des API sont échappés avant d'être insérés dans le HTML.
"""
from html import escape

import charte


def nombre(valeur, decimales=0):
    """Nombre à la française : espaces fines pour les milliers, virgule décimale."""
    return f"{valeur:,.{decimales}f}".replace(",", "\u202f").replace(".", ",")


def _largeur(valeur, maximum):
    return f"{max(0, min(valeur / maximum, 1)):.1%}" if maximum else "0%"


def entete(titre, sous_titre, sources):
    """sources : (nom, disponible, détail) ; le dossier est complet si toutes le sont."""
    manquantes = [nom for nom, ok, _ in sources if not ok]
    etat = "partial" if manquantes else "done"
    statut = f"Dossier partiel : il manque {', '.join(manquantes).lower()}." if manquantes else "Dossier complet."
    return (f'<header class="note-head" data-state="{etat}"><h2>{escape(titre)}</h2>'
            f'<p>{escape(sous_titre)}</p><p class="note-status">{escape(statut)}</p></header>')


def sommaire(entrees):
    """entrees : (ancre, libellé)."""
    liens = "".join(f'<a href="#{escape(a)}" target="_self">{escape(t)}</a>' for a, t in entrees)
    return f'<nav class="note-nav" aria-label="Sommaire">{liens}</nav>'


def rubrique(ancre, titre, texte, legende, constat="", reperes=(), valeur=None):
    """Un indicateur : constat et chiffre à gauche, territoires de comparaison en marge.

    `texte` vaut None quand la donnée manque. reperes : (nom, valeur, texte affiché) ;
    `valeur` et celles des repères servent à dessiner les barres à la même échelle.
    """
    if texte is None:
        corps = '<p class="note-missing">Donnée non disponible pour ce territoire.</p>'
        marge = ""
    else:
        phrase = f'<p class="note-finding">{escape(constat)}</p>' if constat else ""
        corps = (f'{phrase}<p class="note-figure"><b>{escape(texte)}</b> '
                 f'<span>{escape(legende)}</span></p>')
        marge = ""
        connus = [(n, v, t) for n, v, t in reperes if v is not None and v == v]
        if connus and valeur is not None:
            maximum = max([valeur] + [v for _, v, _ in connus])
            lignes = "".join(
                f'<li{classe}><span>{escape(n)}</span><b>{escape(t)}</b>'
                f'<i aria-hidden="true" style="width:{_largeur(v, maximum)}"></i></li>'
                for classe, n, v, t in [(' class="note-here"', "Ce territoire", valeur, texte)]
                + [("", n, v, t) for n, v, t in connus]
            )
            marge = f'<ul class="note-marks">{lignes}</ul>'
    return (f'<section class="note-row" id="{escape(ancre)}"><div><h3>{escape(titre)}</h3>{corps}</div>'
            f'<aside>{marge}</aside></section>')


def ages(ancre, parts, nom_repere="", parts_repere=None, constat=""):
    """Une ligne par tranche d'âge ; le trait vertical marque le territoire de comparaison."""
    parts_repere = parts_repere or {}
    maximum = max(list(parts.values()) + list(parts_repere.values()), default=0)
    lignes = ""
    for libelle, part in parts.items():
        repere = parts_repere.get(libelle)
        trait, detail = "", ""
        if repere is not None:
            trait = f'<u style="left:{_largeur(repere, maximum)}"></u>'
            detail = f'<small>{escape(nombre(repere, 1))} %</small>'
        lignes += (f'<li><span>{escape(libelle)}</span><em aria-hidden="true">'
                   f'<i style="width:{_largeur(part, maximum)}"></i>{trait}</em>'
                   f'<b>{escape(nombre(part, 1))} %</b>{detail}</li>')
    legende = (f'<p class="note-caption">Barre : ce territoire. Trait et second chiffre : '
               f'{escape(nom_repere)}.</p>' if parts_repere else "")
    phrase = f'<p class="note-finding">{escape(constat)}</p>' if constat else ""
    return (f'<section class="note-block" id="{escape(ancre)}"><h3>Population par âge</h3>{phrase}'
            f'<ul class="note-ages">{lignes}</ul>{legende}</section>')


def elus(ancre, total, femmes, hommes):
    lignes = "".join(
        f'<li><span>{nom}</span><em aria-hidden="true"><i style="width:{_largeur(v, total)}"></i></em>'
        f'<b>{nombre(v)} · {round(100 * v / total) if total else 0} %</b></li>'
        for nom, v in (("Femmes", femmes), ("Hommes", hommes))
    )
    return (f'<section class="note-block" id="{escape(ancre)}"><h3>Élus</h3>'
            f'<p class="note-finding">{nombre(total)} élus recensés.</p>'
            f'<ul class="note-ages">{lignes}</ul></section>')


def liste_sources(sources):
    lignes = "".join(
        f'<li data-ok="{"oui" if ok else "non"}"><b>{escape(nom)}</b> : '
        f'{escape(detail if ok else "donnée absente. " + detail)}</li>'
        for nom, ok, detail in sources
    )
    return f'<section class="note-block"><h3>Sources</h3><ul class="note-sources">{lignes}</ul></section>'


def chargement(libelle):
    """Petites barres qui montent et descendent, à la place de la roue."""
    return (f'<div class="note-loader" role="status"><span aria-hidden="true">{"<i></i>" * 5}</span>'
            f'<p>{escape(libelle)}</p></div>')


CSS = f"""<style>
.stApp {{ --blue:{charte.BLEU}; --orange:{charte.ORANGE}; --grey:{charte.GRIS};
  --light:{charte.GRIS_CLAIR}; --soft:{charte.TEXTE_DOUX}; font-variant-numeric:tabular-nums; }}
.stMainBlockContainer {{ max-width:960px; }}
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {{ color:var(--blue); font-weight:700; letter-spacing:-.01em; }}
.note-head {{ border-bottom:3px solid var(--orange); padding-bottom:14px; }}
.note-head h2 {{ font-size:2.2rem; line-height:1.15; padding:0 0 6px; }}
.note-head p {{ margin:0; color:var(--soft); }}
.note-head .note-status {{ font-size:.875rem; }}
.note-head[data-state="partial"] .note-status {{ color:var(--blue); font-weight:700; }}
.note-nav {{ display:flex; flex-wrap:wrap; gap:4px 20px; padding:4px 0; }}
.note-nav a {{ color:var(--blue) !important; font-size:.9rem; font-weight:500; }}
.note-row {{ display:grid; grid-template-columns:minmax(0,3fr) minmax(0,2fr); gap:32px;
  padding:22px 0; border-bottom:1px solid var(--light); scroll-margin-top:70px; }}
.note-block {{ padding:22px 0; border-bottom:1px solid var(--light); scroll-margin-top:70px; }}
.note-row h3, .note-block h3 {{ font-size:.95rem; color:var(--soft); font-weight:500; padding:0 0 6px; }}
.stApp .note-finding {{ font-size:1.35rem; line-height:1.35; font-weight:700; color:var(--blue); margin:0 0 8px; }}
.note-figure {{ margin:0; color:var(--soft); }}
.note-figure b {{ font-size:2.4rem; font-weight:400; color:var(--blue); margin-right:6px; white-space:nowrap; }}
.note-missing {{ color:var(--soft); margin:0; }}
.stApp ul.note-marks, .stApp ul.note-ages, .stApp ul.note-sources {{ list-style:none; margin:0; padding:0; }}
.stApp .note-marks li, .stApp .note-ages li {{ margin:0; padding:0; }}
.stApp .note-marks li {{ display:grid; grid-template-columns:1fr auto; column-gap:12px; font-size:.875rem; margin-bottom:10px; }}
.note-marks b {{ font-weight:500; }}
.note-marks i {{ grid-column:1 / -1; height:5px; background:var(--grey); border-radius:2px; margin-top:3px; }}
.note-marks .note-here i {{ background:var(--blue); }}
.note-marks .note-here span {{ font-weight:700; }}
.stApp .note-ages li {{ display:grid; grid-template-columns:9.5rem minmax(0,1fr) 4.2rem auto; gap:12px;
  align-items:center; font-size:.875rem; margin-bottom:8px; }}
.note-ages em {{ position:relative; display:block; height:12px; background:#f2f4f5; }}
.note-ages i {{ display:block; height:100%; background:var(--blue); }}
.note-ages u {{ position:absolute; top:-3px; bottom:-3px; width:3px; margin-left:-1px; background:var(--orange); }}
.note-ages b {{ font-weight:700; text-align:right; white-space:nowrap; }}
.note-ages small {{ font-size:.8rem; color:var(--soft); min-width:3.4rem; text-align:right; }}
.note-caption {{ font-size:.8rem; color:var(--soft); margin:10px 0 0; }}
.stApp .note-sources li {{ margin:0 0 4px; font-size:.875rem; }}
.tuiles {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(200px,1fr)); gap:14px; }}
.tuile {{ border:1px solid var(--light); border-top:3px solid var(--blue); border-radius:4px; padding:14px; }}
.stApp .tuile h4 {{ font-size:.9rem; font-weight:700; color:var(--blue); padding:0; margin:0; }}
.stApp .tuile p {{ margin:6px 0 0; }}
.stApp .tuile .tuile-chiffre {{ font-size:2rem; color:var(--blue); line-height:1.2; }}
.tuile small {{ display:block; color:var(--soft); }}
.stApp .tuile ul {{ list-style:none; margin:10px 0 0; padding:8px 0 0; border-top:1px solid var(--light); }}
.stApp .tuile li {{ display:flex; justify-content:space-between; gap:8px; margin:0; padding:0; font-size:.85rem; }}
@media (max-width:720px) {{
  .note-row {{ grid-template-columns:minmax(0,1fr); gap:14px; }}
  .note-head h2 {{ font-size:1.7rem; }}
  .stApp .note-ages li {{ grid-template-columns:6.5rem minmax(0,1fr) 3.6rem auto; gap:8px; }}
}}
.note-loader {{ display:flex; flex-direction:column; align-items:center; gap:8px; padding:8px; }}
.note-loader span {{ display:flex; align-items:flex-end; gap:3px; height:14px; }}
.note-loader i {{ width:3px; height:100%; background:var(--orange); transform-origin:bottom; animation:note-eq .9s ease-in-out infinite alternate; }}
.note-loader i:nth-child(2) {{ animation-delay:-.6s; }} .note-loader i:nth-child(3) {{ animation-delay:-.2s; }}
.note-loader i:nth-child(4) {{ animation-delay:-.75s; }} .note-loader i:nth-child(5) {{ animation-delay:-.4s; }}
.note-loader p {{ margin:0; font-size:.875rem; }}
@keyframes note-eq {{ from {{ transform:scaleY(.25); }} to {{ transform:scaleY(1); }} }}
@media (prefers-reduced-motion:reduce) {{ .note-loader i {{ animation:none; }} }}
</style>"""
