"""Habillage « tableau de mission en points » : feuille de style et fragments HTML.

Tous les textes venus des API sont échappés avant d'être insérés dans le HTML.
"""
from html import escape

# Chiffres sur une grille de 5 × 7 points : une ligne par nombre, 5 bits de large
_GLYPHES = {
    "0": (14, 17, 17, 17, 17, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 6, 8, 16, 31),
    "3": (31, 1, 2, 6, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "5": (31, 16, 30, 1, 1, 17, 14),
    "6": (6, 8, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 2, 12),
}
_PAS = 5  # écart entre deux points, en unités du SVG


def _points(caractere):
    """(largeur en colonnes, points allumés) d'un caractère ; None s'il est inconnu."""
    if caractere in _GLYPHES:
        lignes = _GLYPHES[caractere]
        return 5, {(c, r) for r, bits in enumerate(lignes) for c in range(5) if bits >> (4 - c) & 1}
    if caractere == ",":
        return 2, {(0, 5), (1, 4), (1, 5), (0, 6)}
    if caractere == " ":
        return 1, set()
    return None


def matrice(texte):
    """(nombre de colonnes, points allumés) d'un nombre écrit en points."""
    colonne, allumes = 0, set()
    for glyphe in filter(None, map(_points, texte)):
        largeur, points = glyphe
        allumes |= {(colonne + c, r) for c, r in points}
        colonne += largeur + 1
    return max(colonne - 1, 1), allumes


def chiffres_en_points(texte):
    """SVG décoratif d'un nombre ; le texte reste lisible par les lecteurs d'écran."""
    colonnes, allumes = matrice(texte)
    cercles = []
    for r in range(7):
        for c in range(colonnes):
            aspect = 'r="2.1"' if (c, r) in allumes else 'r=".8" opacity=".16"'
            cercles.append(f'<circle cx="{c * _PAS + 2.5}" cy="{r * _PAS + 2.5}" {aspect}/>')
    return (f'<span class="pi-sr">{escape(texte)}</span>'
            f'<svg class="pi-matrix" aria-hidden="true" viewBox="0 0 {colonnes * _PAS} {7 * _PAS}" '
            f'width="{colonnes * _PAS}" fill="currentColor">{"".join(cercles)}</svg>')


def nombre(valeur, decimales=0):
    """Nombre à la française : espaces pour les milliers, virgule décimale."""
    return f"{valeur:,.{decimales}f}".replace(",", " ").replace(".", ",")


def tuile(libelle, texte, unite="", part=None):
    """Tuile d'indicateur. `texte` vaut None quand la donnée manque ; `part` va de 0 à 1."""
    if texte is None:
        corps = '<div class="pi-nd">Non disponible</div>'
    else:
        corps = f'<div class="pi-value">{chiffres_en_points(texte)}<span>{escape(unite)}</span></div>'
    barre = "" if part is None else _barre(part)
    return f'<div class="pi-tile"><div class="pi-tile-label">{escape(libelle)}</div>{corps}{barre}</div>'


def _barre(part):
    return f'<span class="pi-bar" aria-hidden="true"><i style="width:{max(0, min(part, 1)):.0%}"></i></span>'


def barres(titre, lignes):
    """Encadré de chiffres : une barre de points par ligne (libellé, valeur, texte affiché)."""
    maximum = max((v for _, v, _ in lignes), default=0) or 1
    corps = "".join(
        f'<div class="pi-fact"><span>{escape(libelle)}</span>{_barre(valeur / maximum)}<b>{escape(texte)}</b></div>'
        for libelle, valeur, texte in lignes
    )
    return f'<div class="pi-facts"><div class="pi-facts-title">{escape(titre)}</div>{corps}</div>'


def tableau_de_bord(titre, sous_titre, tuiles, etapes, compteurs, sources):
    """Le tableau d'un territoire.

    etapes : dictionnaires {libelle, ok, resume, detail (HTML issu de `barres`, optionnel)}.
    """
    complet = all(e["ok"] for e in etapes)
    etat, pastille, mot = (("done", "Dossier complet", "Prêt") if complet
                           else ("partial", "Dossier partiel", "Partiel"))
    frise = "".join(
        f'<li data-status="{"done" if e["ok"] else "failed"}"><span class="pi-dot" aria-hidden="true">'
        f'{"✓" if e["ok"] else "✕"}</span><p class="pi-step">{escape(e["libelle"])}</p>'
        f'<p class="pi-summary">{escape(e["resume"])}</p>{e.get("detail", "")}</li>'
        for e in etapes
    )
    cases = "".join(f'<div><dt>{escape(k)}</dt><dd>{escape(str(v))}</dd></div>' for k, v in compteurs)
    puces = "".join(f"<li>{escape(s)}</li>" for s in sources)
    return f'''<div class="pi-board" data-state="{etat}">
<div class="pi-word" aria-hidden="true">{mot}</div>
<div class="pi-inner">
<div class="pi-head"><div><div class="pi-title">{escape(titre)}</div><div class="pi-sub">{escape(sous_titre)}</div></div>
<span class="pi-pill">{pastille}</span></div>
<div class="pi-tiles">{"".join(tuiles)}</div>
<div class="pi-cols"><ol class="pi-rail">{frise}</ol>
<div class="pi-side"><dl class="pi-counters">{cases}</dl>
<div class="pi-card"><h3>Sources utilisées</h3><ul class="pi-chips">{puces}</ul></div></div></div>
</div></div>'''


def chargement(libelle):
    """Rangée de points parcourue d'une lueur, à la place de la roue."""
    return (f'<div class="pi-loader" role="status"><span aria-hidden="true">{"<i></i>" * 7}</span>'
            f'<p>{escape(libelle)}</p></div>')


CSS = """<style>
.stApp { --ink:#043145; --accent:#f68428; --ok:#247a56; --bad:#c62f2f; --line:#b7c3c9;
         --mute:#3e6273; --soft:rgba(223,227,230,.55); }
section[data-testid="stSidebar"] { background:#043145; }
section[data-testid="stSidebar"] .stMarkdown, section[data-testid="stSidebar"] label { color:#fff !important; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius:14px; }
[data-testid="stTabs"] [role="tablist"] { gap:4px; background:#fff; border-radius:999px; padding:4px; width:fit-content; max-width:100%; }
[data-testid="stTab"] { height:38px; border-radius:999px; padding:0 16px; }
[data-testid="stTab"][aria-selected="true"] { background:var(--ink); }
[data-testid="stTab"][aria-selected="true"] p { color:#fff !important; }
[data-testid="stTabs"] .react-aria-SelectionIndicator { display:none; }
.stButton button, .stDownloadButton button, .stLinkButton a { border-radius:999px; }

.pi-sr { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
.pi-board { --state:var(--ok); position:relative; overflow:hidden; background:#fff; color:var(--ink);
            border:1px solid var(--line); border-radius:14px; padding:18px 18px clamp(48px,8vw,92px); }
.pi-board[data-state="partial"] { --state:var(--accent); }
.pi-board::before { content:""; position:absolute; inset:0; pointer-events:none;
  background:radial-gradient(420px 260px at 92% 82%, color-mix(in srgb,var(--state) 16%,transparent), transparent 70%); }
.pi-word { position:absolute; left:0; right:0; bottom:-.2em; text-align:center; white-space:nowrap; overflow:hidden;
  font-size:clamp(56px,13vw,132px); font-weight:800; line-height:1; color:transparent; opacity:.3; user-select:none;
  background:radial-gradient(circle,var(--mute) 1.2px,transparent 1.6px) 0 0/6px 6px;
  -webkit-background-clip:text; background-clip:text; }
.pi-inner { position:relative; display:flex; flex-direction:column; gap:16px; }
.pi-head { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:10px; }
.pi-title { font-size:1.6rem; font-weight:700; line-height:1.2; }
.pi-sub { font-size:.8rem; color:var(--mute); }
.pi-pill { display:inline-flex; align-items:center; gap:6px; border-radius:999px; padding:5px 12px; font-size:.75rem;
  font-weight:600; background:color-mix(in srgb,var(--state) 16%,transparent); }
.pi-pill::before { content:""; width:6px; height:6px; border-radius:50%; background:var(--state); }
.pi-tiles { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:8px; }
.pi-tile { border-radius:12px; padding:12px 14px; min-width:0; background:var(--soft); }
.pi-tile-label { font-size:.75rem; font-weight:600; color:var(--mute); margin-bottom:8px; }
.pi-value { display:flex; align-items:flex-end; gap:8px; min-height:36px; }
.pi-value > span:last-child { font-size:.75rem; font-weight:600; white-space:nowrap; }
.pi-matrix { max-width:calc(100% - 56px); height:auto; }
.pi-nd { min-height:36px; font-style:italic; font-size:.875rem; color:var(--mute); }
.pi-bar { position:relative; display:block; height:6px; margin-top:6px;
  background:radial-gradient(circle,rgba(62,98,115,.4) 1.1px,transparent 1.5px) 0 50%/6px 6px repeat-x; }
.pi-bar i { position:absolute; inset:0 auto 0 0;
  background:radial-gradient(circle,var(--ink) 2.2px,transparent 2.5px) 0 50%/6px 6px repeat-x; }
.pi-cols { display:grid; grid-template-columns:minmax(0,1.45fr) minmax(0,1fr); gap:20px; align-items:start; }
@media (max-width:720px) { .pi-cols { grid-template-columns:minmax(0,1fr); } }
.pi-rail { list-style:none; margin:0 !important; padding:0 !important; }
.pi-rail li { position:relative; margin:0 !important; padding:0 0 18px 34px !important; }
.pi-rail li::before { content:""; position:absolute; top:24px; bottom:0; left:10px; border-left:2px dotted var(--ink); }
.pi-rail li[data-status="failed"]::before { border-color:var(--line); }
.pi-rail li:last-child::before { display:none; }
.pi-dot { position:absolute; top:0; left:0; width:22px; height:22px; border-radius:50%; display:grid;
  place-items:center; font-size:.7rem; font-weight:700; background:var(--ink); color:#fff; }
[data-status="failed"] .pi-dot { background:var(--bad); }
.pi-step { margin:0 !important; font-size:.875rem !important; font-weight:600; line-height:22px; }
.pi-summary { margin:2px 0 0 !important; font-size:.75rem !important; line-height:1.5; color:var(--mute); }
.pi-facts { margin-top:8px; border-radius:10px; background:var(--soft); padding:8px 10px; font-size:.7rem; }
.pi-facts-title { font-weight:600; margin-bottom:3px; }
.pi-fact { display:grid; grid-template-columns:minmax(0,9em) minmax(24px,1fr) auto; gap:10px; align-items:center; }
.pi-fact .pi-bar { margin:0; }
.pi-side { display:flex; flex-direction:column; gap:10px; }
.pi-counters { display:grid; grid-template-columns:repeat(auto-fit,minmax(84px,1fr)); gap:6px; margin:0; }
.pi-counters div { border-radius:10px; background:var(--soft); padding:8px 10px; }
.pi-counters dt { font-size:.7rem; font-weight:400; color:var(--mute); }
.pi-counters dd { margin:0; font-size:.95rem; font-weight:600; }
.pi-card { border-radius:12px; background:var(--soft); padding:12px; }
.pi-card h3 { margin:0 0 8px; padding:0; font-size:.75rem; font-weight:600; color:var(--ink); }
.pi-chips { display:flex; flex-wrap:wrap; gap:5px; list-style:none; margin:0 !important; padding:0 !important; }
.pi-chips li { margin:0 !important; border-radius:999px; background:var(--ink); color:#fff; padding:3px 9px;
  font-size:.7rem; font-weight:600; }
.pi-loader { display:flex; flex-direction:column; align-items:center; gap:10px; padding:8px; }
.pi-loader span { display:inline-flex; gap:6px; }
.pi-loader i { width:7px; height:7px; border-radius:50%; background:var(--accent); animation:pi-wave 1.1s infinite; }
.pi-loader i:nth-child(2) { animation-delay:.08s; } .pi-loader i:nth-child(3) { animation-delay:.16s; }
.pi-loader i:nth-child(4) { animation-delay:.24s; } .pi-loader i:nth-child(5) { animation-delay:.32s; }
.pi-loader i:nth-child(6) { animation-delay:.4s; } .pi-loader i:nth-child(7) { animation-delay:.48s; }
.pi-loader p { margin:0; font-size:.85rem; }
@keyframes pi-wave { 0%,65%,100% { opacity:.28; transform:scale(.85); } 28% { opacity:1; transform:scale(1.15); } }
@media (prefers-reduced-motion:reduce) { .pi-loader i { animation:none; } }
</style>"""
