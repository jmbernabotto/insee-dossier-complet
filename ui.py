"""Habillage « Quiet paper » : papier gris chaud, cartes blanches, chiffres fins, un seul accent.

Tous les textes venus des API sont échappés avant d'être insérés dans le HTML.
"""
from html import escape


def nombre(valeur, decimales=0):
    """Nombre à la française : espaces fines pour les milliers, virgule décimale."""
    return f"{valeur:,.{decimales}f}".replace(",", "\u202f").replace(".", ",")


def _carte(libelle, corps, classe=""):
    return (f'<div class="qp-card {classe}"><div class="qp-label"><i aria-hidden="true"></i>'
            f'{escape(libelle)}</div>{corps}</div>')


def _piste(part, accent=False):
    classe = ' class="qp-accent"' if accent else ""
    return (f'<span class="qp-track" aria-hidden="true">'
            f'<i{classe} style="width:{max(0, min(part, 1)):.0%}"></i></span>')


def tuile(libelle, texte, legende="", part=None):
    """Carte d'indicateur. `texte` vaut None quand la donnée manque ; `part` va de 0 à 1."""
    if texte is None:
        return _carte(libelle, '<div class="qp-nd">Non disponible</div>')
    corps = f'<div class="qp-number">{escape(texte)}</div><div class="qp-caption">{escape(legende)}</div>'
    if part is not None:
        corps += _piste(part, accent=True)
    return _carte(libelle, corps)


def colonnes(titre, lignes):
    """Histogramme en colonnes ; la plus haute prend l'accent. lignes : (libellé, valeur)."""
    maximum = max((v for _, v in lignes), default=0) or 1
    elements = []
    for libelle, valeur in lignes:
        classe = ' class="qp-accent"' if valeur == maximum else ""
        elements.append(
            f'<li><b>{escape(nombre(valeur))}</b><span class="qp-column" aria-hidden="true">'
            f'<i{classe} style="height:{valeur / maximum:.0%}"></i></span>'
            f'<small>{escape(libelle)}</small></li>'
        )
    return _carte(titre, f'<ul class="qp-columns">{"".join(elements)}</ul>', "qp-wide")


def jauges(titre, lignes):
    """Parts d'un total, une piste par ligne. lignes : (libellé, valeur)."""
    total = sum(v for _, v in lignes) or 1
    corps = "".join(
        f'<li><div><span>{escape(libelle)}</span><b>{escape(nombre(v))} · {v / total:.0%}</b></div>'
        f'{_piste(v / total)}</li>'
        for libelle, v in lignes
    )
    return _carte(titre, f'<ul class="qp-gauges">{corps}</ul>')


def tableau_de_bord(titre, sous_titre, tuiles, blocs, sources):
    """Le dossier d'un territoire.

    blocs : cartes issues de `colonnes` ou `jauges`.
    sources : (nom, disponible, détail) ; le dossier est complet si toutes le sont.
    """
    complet = all(ok for _, ok, _ in sources)
    etat, pastille = ("done", "Dossier complet") if complet else ("partial", "Dossier partiel")
    lignes = "".join(
        f'<li data-ok="{"oui" if ok else "non"}"><i aria-hidden="true"></i><div>{escape(nom)}'
        f'<small>{escape(detail)}</small></div><span>{"lu" if ok else "absent"}</span></li>'
        for nom, ok, detail in sources
    )
    lues = sum(ok for _, ok, _ in sources)
    carte_sources = _carte(f"Sources · {lues}/{len(sources)}", f'<ul class="qp-sources">{lignes}</ul>')
    return (f'<div class="qp-board" data-state="{etat}"><div class="qp-head"><div>'
            f'<div class="qp-title">{escape(titre)}</div><div class="qp-caption">{escape(sous_titre)}</div></div>'
            f'<span class="qp-chip">{pastille}</span></div>'
            f'<div class="qp-grid">{"".join(tuiles)}</div>'
            f'<div class="qp-grid qp-details">{"".join(blocs)}{carte_sources}</div></div>')


def chargement(libelle):
    """Petites barres qui montent et descendent, à la place de la roue."""
    return (f'<div class="qp-loader" role="status"><span aria-hidden="true">{"<i></i>" * 5}</span>'
            f'<p>{escape(libelle)}</p></div>')


CSS = """<style>
.stApp { --tile:#f8f7f4; --ink:#141416; --muted:#6d6a63; --accent:#f68428;
  --track:rgba(20,20,22,.07); --line:rgba(20,20,22,.08);
  --shadow:0 0 0 1px rgba(20,20,22,.05), inset 0 1px 0 #fff, 0 22px 38px -30px rgba(40,34,20,.35), 0 2px 4px rgba(40,34,20,.04);
  --mono:'Geist Mono',monospace; font-variant-numeric:tabular-nums; }
.stApp h1 { font-weight:300; letter-spacing:-.04em; }
[data-testid="stTabs"] [role="tablist"] { gap:4px; background:var(--tile); border-radius:99px; padding:4px; width:fit-content; max-width:100%; box-shadow:var(--shadow); }
[data-testid="stTab"] { height:36px; border-radius:99px; padding:0 16px; }
[data-testid="stTab"][aria-selected="true"] { background:var(--ink); }
[data-testid="stTab"][aria-selected="true"] p { color:#fff !important; }
[data-testid="stTabs"] .react-aria-SelectionIndicator { display:none; }

.qp-board { display:flex; flex-direction:column; gap:14px; color:var(--ink); }
.qp-head { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:flex-end; gap:10px; padding:4px 2px; }
.qp-title { font-size:2rem; font-weight:300; letter-spacing:-.03em; line-height:1.15; }
.qp-caption { font-family:var(--mono); font-size:.7rem; color:var(--muted); }
.qp-chip { font-family:var(--mono); font-size:.7rem; font-weight:500; padding:5px 10px; border-radius:99px; background:var(--ink); color:#fff; }
.qp-board[data-state="partial"] .qp-chip { background:var(--accent); color:var(--ink); }
.qp-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:14px; }
.qp-details { grid-template-columns:repeat(2,minmax(0,1fr)); align-items:start; }
.qp-card { min-width:0; background:var(--tile); border-radius:24px; padding:18px 20px; box-shadow:var(--shadow); }
.qp-wide { grid-column:1 / -1; }
@media (max-width:720px) { .qp-details { grid-template-columns:minmax(0,1fr); } .qp-columns { gap:6px; } .stApp .qp-columns small { min-height:4em; } }
.qp-label { display:flex; align-items:center; gap:8px; font-size:.82rem; color:var(--muted); margin-bottom:10px; }
.qp-label i { width:6px; height:6px; border-radius:50%; background:var(--accent); }
.qp-number { font-size:clamp(2rem,3.4vw,2.7rem); font-weight:300; letter-spacing:-.04em; line-height:1; margin-bottom:6px; white-space:nowrap; }
.qp-nd { font-size:.9rem; color:var(--muted); padding:8px 0; }
.qp-track { display:block; height:6px; border-radius:99px; background:var(--track); overflow:hidden; margin-top:10px; }
.qp-track i { display:block; height:100%; border-radius:99px; background:var(--ink); }
.qp-track i.qp-accent, .qp-column i.qp-accent { background:var(--accent); }
.qp-board ul { list-style:none; margin:0 !important; padding:0 !important; }
.qp-board li { margin:0 !important; padding:0 !important; }
.qp-columns { display:flex; gap:10px; align-items:flex-end; }
.qp-columns li { flex:1; min-width:0; display:flex; flex-direction:column; align-items:center; gap:6px; }
.qp-columns b { font-family:var(--mono); font-size:.7rem; font-weight:400; }
.qp-columns small { font-family:var(--mono); font-size:.62rem; color:var(--muted); text-align:center; line-height:1.3; min-height:2.6em; }
.qp-column { display:flex; align-items:flex-end; width:100%; max-width:42px; height:110px; border-radius:8px; background:rgba(20,20,22,.05); overflow:hidden; }
.qp-column i { display:block; width:100%; border-radius:8px; background:var(--ink); }
.qp-gauges { display:flex; flex-direction:column; gap:14px; }
.qp-gauges li > div { display:flex; justify-content:space-between; font-size:.85rem; }
.qp-gauges b { font-family:var(--mono); font-size:.75rem; font-weight:400; }
.qp-gauges .qp-track { margin-top:6px; height:8px; }
.qp-sources li { display:flex; align-items:center; gap:12px; padding:8px 0 !important; border-bottom:1px solid var(--line); }
.qp-sources li:last-child { border-bottom:0; }
.qp-sources i { width:3px; height:28px; flex:none; border-radius:2px; background:var(--accent); }
.qp-sources li[data-ok="non"] i { background:rgba(20,20,22,.14); }
.qp-sources div { flex:1; min-width:0; font-size:.88rem; line-height:1.3; }
.qp-sources small { display:block; font-size:.72rem; color:var(--muted); }
.qp-sources span { font-family:var(--mono); font-size:.68rem; color:var(--muted); }
.qp-loader { display:flex; flex-direction:column; align-items:center; gap:8px; padding:8px; }
.qp-loader span { display:flex; align-items:flex-end; gap:3px; height:14px; }
.qp-loader i { width:3px; height:100%; border-radius:2px; background:var(--accent); transform-origin:bottom; animation:qp-eq .9s ease-in-out infinite alternate; }
.qp-loader i:nth-child(2) { animation-delay:-.6s; } .qp-loader i:nth-child(3) { animation-delay:-.2s; }
.qp-loader i:nth-child(4) { animation-delay:-.75s; } .qp-loader i:nth-child(5) { animation-delay:-.4s; }
.qp-loader p { margin:0; font-family:var(--mono); font-size:.72rem; }
@keyframes qp-eq { from { transform:scaleY(.25); } to { transform:scaleY(1); } }
@media (prefers-reduced-motion:reduce) { .qp-loader i { animation:none; } }
</style>"""
