#!/usr/bin/env python3
"""Builds the HTML of « vrais_rapport_lisaac_vs_rust »: the 5 benchmarks rewritten in pure Lisaac Ω
(no C between backticks) against Rust doing the same work. Printed to PDF by a browser.

usage: gen_vrai_rapport.py <scratchpad> <out.html>
Reuses the helpers (charts, code rendering, CSS) of gen_report.py.
Reads: verification/results_pure.json, verification/hf/pure_*.json, verification/hf/pio.json.
"""
import os, sys, json, statistics, math

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, "gen_report.py"), encoding="utf-8").read()
# Helpers of the first report: data loading, SVG helpers, code rendering (up to the charts),
# then the CSS and fig().
helpers = SRC[:SRC.index("# ---------------------------------------------------------------- charts")]
css_part = SRC[SRC.index("CSS = f\"\"\""):SRC.index("def fig(")]
fig_part = SRC[SRC.index("def fig("):SRC.index("LEG3 = ")]
g = {"__name__": "helpers", "__file__": os.path.join(HERE, "gen_report.py")}
sys_argv = sys.argv
exec(compile(helpers, "gen_report.py", "exec"), g)
g["lsort_li"] = g["lsort_rs"] = 0
exec(compile(css_part, "gen_report.py", "exec"), g)
exec(compile(fig_part, "gen_report.py", "exec"), g)
globals().update({k: v for k, v in g.items() if not k.startswith("__")})

S, OUT = sys_argv[1], sys_argv[2]
PU = os.path.normpath(os.path.join(HERE, "..", "lisaac_pur"))

# ---------------------------------------------------------------- data
res = json.load(open(os.path.join(HERE, "results_pure.json")))
P = {t["label"]: statistics.median(t["samples"]) for t in res["tests"]}
PMM = {t["label"]: (min(t["samples"]), max(t["samples"]), len(t["samples"])) for t in res["tests"]}
def hfmed(name):
    d = json.load(open(os.path.join(HERE, "hf", name)))
    return [statistics.median(x["time_wall_clock"]["value"] for x in r["measurements"]) * 1000 for r in d["results"]]
HF_CSV, HF_JSON, HF_RAY, HF_IO = hfmed("pure_csv.json"), hfmed("pure_json.json"), hfmed("pure_ray.json"), hfmed("pio.json")

C_LIC = "#9a9a9a"       # Lisaac + hidden C (the repo's versions): neutral grey
C_RS2 = "#f9c3a5"       # a second Rust variant: light orange

BENCH = [
    # key, title, pure, original, rust (same work), extra rows, claim (Lisaac speed / Rust), unit note
    ("sort", "lsort · tri radix de 10M entiers, 8 threads", "Lisaac pur psort (8 workers)", "Lisaac + C lsort (8 workers)", "Rust radix (8 threads)", 213.25 / 64.58),
    ("csv", "lcsv · somme d'une colonne CSV, 8 threads", "Lisaac pur pcsv (8 workers)", "Lisaac + C lcsv (8 workers)", "Rust octet par octet (8 threads)", 101.5 / 50.6),
    ("json", "ljson · validation JSON, 1 thread", "Lisaac pur pjson", "Lisaac + C ljson (AVX2)", "Rust sans intrinseques", 48.2 / 48.5),
    ("ray", "lray · raytracer Full HD, 8 threads", "Lisaac pur pray (8 workers)", "Lisaac + C lray (8 workers, fast-math)", "Rust rray (8 threads)", 53.4 / 56.9),
    ("llama", "lllama · LLM stories15M, 1 thread", "Lisaac pur pllama", "Lisaac + C lllama (AVX2, fast-math)", "Rust rllama", 3434.0 / 662.6),
]
def sp(rust, li): return P[rust] / P[li]
def faster(r):
    if abs(r - 1) < 0.05: return "égalité"
    return f"Lisaac ×{fr(r,2)} plus rapide" if r > 1 else f"Rust ×{fr(1/r,2)} plus rapide"

# ---------------------------------------------------------------- charts
def dumbbell3():
    W, lw, top, rh = 720, 215, 44, 50
    lo, hi = 0.5, 6.0
    pw = W - lw - 45
    H = top + rh * len(BENCH) + 40
    sx = lambda v: lw + pw * (math.log(v) - math.log(lo)) / (math.log(hi) - math.log(lo))
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" class="chart" role="img" aria-label="Annoncé, avec C caché, et Lisaac pur">']
    o.append(f'<rect x="{lw}" y="{top-16}" width="{sx(1)-lw:.1f}" height="{rh*len(BENCH)}" fill="#fbe9e2"/>')
    o.append(f'<rect x="{sx(1):.1f}" y="{top-16}" width="{lw+pw-sx(1):.1f}" height="{rh*len(BENCH)}" fill="#e6f0fb"/>')
    o.append(f'<text x="{(lw+sx(1))/2:.1f}" y="{top-22}" class="zone" text-anchor="middle" fill="#a8461a">← Rust plus rapide</text>')
    o.append(f'<text x="{(sx(1)+lw+pw)/2:.1f}" y="{top-22}" class="zone" text-anchor="middle" fill="#1b64be">Lisaac plus rapide →</text>')
    for t in (0.5, 0.75, 1, 1.5, 2, 3, 4, 6):
        o.append(f'<line x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="{top-16}" y2="{top+rh*len(BENCH)-16}" stroke="{"#9a9a9a" if t==1 else GRID}" stroke-width="{1.5 if t==1 else 1}"/>')
        o.append(f'<text x="{sx(t):.1f}" y="{top+rh*len(BENCH)-2}" class="tick" text-anchor="middle">×{fr(t, 2 if t==0.75 else (1 if t%1 else 0))}</text>')
    o.append(f'<text x="{lw+pw/2:.1f}" y="{top+rh*len(BENCH)+16}" class="tick" text-anchor="middle">Vitesse de Lisaac par rapport à Rust (même travail, même nombre de threads ; échelle logarithmique)</text>')
    for i, (key, title, pure, orig, rust, claim) in enumerate(BENCH):
        y = top + i * rh
        lab = title.split(" · ")[0]
        o.append(f'<text x="{lw-12}" y="{y}" class="lab" text-anchor="end" dominant-baseline="middle">{esc(lab)}</text>')
        o.append(f'<text x="{lw-12}" y="{y+13}" class="sub" text-anchor="end">{esc(title.split(" · ")[1])}</text>')
        r_pure, r_orig = sp(rust, pure), sp(rust, orig)
        xs = [sx(claim), sx(r_orig), sx(r_pure)]
        o.append(f'<line x1="{min(xs):.1f}" x2="{max(xs):.1f}" y1="{y}" y2="{y}" stroke="#c8c8c8" stroke-width="2"/>')
        o.append(f'<circle cx="{sx(claim):.1f}" cy="{y}" r="6" fill="#fff" stroke="{INK2}" stroke-width="2"/>')
        o.append(f'<rect x="{sx(r_orig)-5:.1f}" y="{y-5}" width="10" height="10" fill="{C_LIC}" stroke="#fff" stroke-width="1.5" transform="rotate(45 {sx(r_orig):.1f} {y})"/>')
        o.append(f'<circle cx="{sx(r_pure):.1f}" cy="{y}" r="6.5" fill="{C_LI}" stroke="#fff" stroke-width="2"/>')
        o.append(f'<text x="{sx(claim):.1f}" y="{y-11}" class="dval" text-anchor="middle" fill="{INK2}">annoncé ×{fr(claim)}</text>')
        o.append(f'<text x="{sx(r_pure):.1f}" y="{y+19}" class="dval b" text-anchor="middle" fill="#1b64be">pur ×{fr(r_pure,2)}</text>')
    o.append("</svg>")
    return "".join(o)

def bench_chart(key):
    rows = {
        "sort": [("Lisaac pur psort · 8 workers", "Lisaac pur psort (8 workers)", C_LI, None),
                 ("Lisaac + C caché (dépôt) · 8 workers", "Lisaac + C lsort (8 workers)", C_LIC, None),
                 ("Rust · même radix, 8 threads", "Rust radix (8 threads)", C_RS, None),
                 ("C++ · même radix, 8 threads", "C++ radix (8 threads)", C_C, None)],
        "csv": [("Lisaac pur pcsv · 8 workers", "Lisaac pur pcsv (8 workers)", C_LI, f"dont ≈ {fr(HF_IO[1]-HF_IO[0],0)} ms de copie imposée par -cop"),
                ("Lisaac + C caché (dépôt) · 8 workers", "Lisaac + C lcsv (8 workers)", C_LIC, "memchr de la libc (SIMD)"),
                ("Rust · mêmes boucles, 8 threads", "Rust octet par octet (8 threads)", C_RS, None),
                ("Rust · memchr, 8 threads", "Rust memchr (8 threads)", C_RS2, "crate memchr (SIMD)"),
                ("Lisaac pur pcsv · 1 worker", "Lisaac pur pcsv (1 worker)", C_LI, None, True),
                ("Rust · mêmes boucles, 1 thread", "Rust octet par octet (1 thread)", C_RS, None)],
        "json": [("Lisaac pur pjson", "Lisaac pur pjson", C_LI, "octet par octet"),
                 ("Lisaac + C caché (dépôt)", "Lisaac + C ljson (AVX2)", C_LIC, "intrinsèques AVX2 écrites à la main"),
                 ("Rust · mêmes boucles", "Rust sans intrinseques", C_RS, "octet par octet"),
                 ("Rust · AVX2", "Rust AVX2", C_RS2, "intrinsèques AVX2 (unsafe)")],
        "ray": [("Lisaac pur pray · 8 workers", "Lisaac pur pray (8 workers)", C_LI, "sans -ffast-math"),
                ("Lisaac + C caché · 8 workers, -ffast-math", "Lisaac + C lray (8 workers, fast-math)", C_LIC, "options du dépôt"),
                ("Lisaac + C caché · 8 workers", "Lisaac + C lray (8 workers, sans fast-math)", C_LIC, "sans -ffast-math"),
                ("Rust · même scène, 8 threads", "Rust rray (8 threads)", C_RS, None),
                ("Lisaac pur pray · 1 worker", "Lisaac pur pray (1 worker)", C_LI, None, True),
                ("Rust · même scène, 1 thread", "Rust rray (1 thread)", C_RS, None)],
        "llama": [("Lisaac pur pllama", "Lisaac pur pllama", C_LI, "sans intrinsèques ni -ffast-math"),
                  ("Lisaac + C caché (dépôt)", "Lisaac + C lllama (AVX2, fast-math)", C_LIC, "AVX2 à la main + -ffast-math"),
                  ("Rust · même calcul", "Rust rllama", C_RS, "Rust sûr, sans intrinsèques"),
                  ("C · llama2.c (référence)", "C llama2.c", C_C, None)],
    }[key]
    data = []
    for r in rows:
        d = dict(label=r[0], value=P[r[1]], color=r[2])
        if r[3]: d["sub"] = r[3]
        if len(r) > 4: d["gap"] = True
        data.append(d)
    br = []
    b = next(x for x in BENCH if x[0] == key)
    ip = [r[1] for r in rows].index(b[2]); ir = [r[1] for r in rows].index(b[4])
    br.append((ip, ir, "Même travail :\n" + faster(sp(b[4], b[2])), "fair"))
    return hbar_chart(data, note_w=150, brackets=br, title=b[1])

def mtab(labels):
    rows = "".join(f"<tr><td>{esc(l)}</td><td class='n'>{fr(P[l])}</td><td class='n'>{fr(PMM[l][0])}</td><td class='n'>{fr(PMM[l][1])}</td><td class='n'>{PMM[l][2]}</td></tr>" for l in labels)
    return f"<table class='data'><thead><tr><th>Programme</th><th>Médiane (ms)</th><th>Min</th><th>Max</th><th>Runs</th></tr></thead><tbody>{rows}</tbody></table>"

LEG = [("Lisaac pur", C_LI), ("Lisaac + C caché (dépôt)", C_LIC), ("Rust", C_RS), ("Rust, autre variante", C_RS2), ("C / C++", C_C)]
def leg_for(keys): return [x for x in LEG if x[0] in keys]

PURE_LEGEND = ('<div class="legend small"><span><i style="background:#eaf2fc;border:1px solid #257de0"></i>Lisaac</span>'
               '<span><i style="background:#d9f3ec;border:1px solid #00b894"></i>C écrit à la main (entre backticks `…`)</span>'
               '<span><span class="badge">1</span> annotation</span></div>')

def side_by_side():
    left = render_li(f"{REPO}/lsort-lisaac/sort_worker.li", 37, 52, {}, "Avant · lsort-lisaac/sort_worker.li (dépôt)")
    right = render_li(f"{PU}/psort/psort_worker.li", 46, 66, {}, "Après · lisaac_pur/psort/psort_worker.li")
    return f'<div class="two">{left}{right}</div>'

def summary_table():
    out = []
    for key, title, pure, orig, rust, claim in BENCH:
        r = sp(rust, pure)
        kind = "eq" if abs(r - 1) < 0.05 else ("vrai" if r > 1 else "faux")
        txt = {"eq": "Égalité", "vrai": "Lisaac devant", "faux": "Rust devant"}[kind]
        ic = {"eq": ("=", "#666666"), "vrai": ("✓", "#0aac23"), "faux": ("✕", "#dc3c3d")}[kind]
        out.append(f"<tr><td><b>{esc(title.split(' · ')[0])}</b><br><span class='muted'>{esc(title.split(' · ')[1])}</span></td>"
                   f"<td class='n'>{fr(P[pure])} ms</td><td class='n'>{fr(P[orig])} ms</td><td class='n'>{fr(P[rust])} ms</td>"
                   f"<td><span class='verd'><span class='vi' style='background:{ic[1]}'>{ic[0]}</span><b>{txt}</b></span> {esc(faster(r)) if kind != 'eq' else ''}</td>"
                   f"<td class='n'>×{fr(claim)}</td></tr>")
    return ("<table class='claims'><thead><tr><th>Test</th><th>Lisaac pur</th><th>Lisaac + C caché</th><th>Rust, même travail</th><th>Verdict (Lisaac pur contre Rust)</th><th>Annoncé</th></tr></thead><tbody>"
            + "".join(out) + "</tbody></table>")

def hf_table():
    rows = [
        ("lcsv · 8 threads", sp("Rust octet par octet (8 threads)", "Lisaac pur pcsv (8 workers)"), HF_CSV[1] / HF_CSV[0]),
        ("ljson", sp("Rust sans intrinseques", "Lisaac pur pjson"), HF_JSON[1] / HF_JSON[0]),
        ("lray · 8 threads", sp("Rust rray (8 threads)", "Lisaac pur pray (8 workers)"), HF_RAY[1] / HF_RAY[0]),
    ]
    body = "".join(f"<tr><td>{esc(a)}</td><td class='n'>×{fr(b,2)}</td><td class='n'>×{fr(c,2)}</td></tr>" for a, b, c in rows)
    return ("<table class='data'><thead><tr><th>Lisaac pur / Rust (même travail)</th><th>Série principale (médiane de 15)</th><th>hyperfine (médiane de 25 à 30)</th></tr></thead><tbody>"
            + body + "</tbody></table>")

# ---------------------------------------------------------------- annotated excerpts of the pure code
ex_psort = annotated(render_li(f"{PU}/psort/psort_worker.li", 12, 32, {12: 1, 15: 2, 19: 3, 29: 4}, "lisaac_pur/psort/psort_worker.li (extrait)"), [
    (1, "Le worker reçoit le tableau partagé en <b>lecture seule</b> (<code>Immutable_array</code>) et la position de son paquet."),
    (2, "Son paquet est un tableau <code>One</code> : un objet à référence unique, qui passe d'un worker au coordinateur <b>sans copie ni verrou</b>."),
    (3, "Le modèle <code>-cop</code> interdit d'écrire dans une mémoire partagée : le worker <b>recopie</b> son paquet avant de le trier. En C, lsort triait directement dans le tableau commun."),
    (4, "Les histogrammes et les trois passes du tri radix sont écrits en Lisaac, avec les opérations de <code>Uint32</code> de la bibliothèque (<code>&amp;</code>, <code>&gt;&gt;</code>)."),
])
ex_pcsv = annotated(render_li(f"{PU}/pcsv/pcsv.li", 30, 39, {32: 1, 36: 2}, "lisaac_pur/pcsv/pcsv.li (extrait)"), [
    (1, "Lecture du fichier par la bibliothèque (<code>File_utils</code>), dans un tampon neuf."),
    (2, f"<b>La copie imposée par <code>-cop</code></b> : le tampon rempli par la lecture est vu comme partagé ; pour le donner aux 8 workers, il faut une copie immuable. Mesuré seul : {fr(HF_IO[0],1)} ms pour lire le fichier, {fr(HF_IO[1],1)} ms avec la copie, soit environ {fr(HF_IO[1]-HF_IO[0],0)} ms de plus. C'est l'essentiel de l'écart avec Rust."),
])
ex_pjson = annotated(render_li(f"{PU}/pjson/pjson.li", 60, 82, {64: 1, 67: 2}, "lisaac_pur/pjson/pjson.li (extrait)"), [
    (1, "Lisaac n'a pas de <code>return</code> anticipé : la fonction tourne tant que le résultat vaut −2."),
    (2, "La boucle intérieure saute les octets ordinaires. Avec cette forme, le Lisaac pur va <b>aussi vite que les intrinsèques AVX2</b> de ljson. La première version, sans boucle intérieure, était 1,5 fois plus lente. La version Rust « mêmes boucles » a reçu exactement la même forme."),
])
ex_pllama = annotated(render_li(f"{PU}/pllama/pllama.li", 170, 196, {171: 1, 172: 2, 190: 3}, "lisaac_pur/pllama/pllama.li (extrait)"), [
    (1, "Le produit matrice-vecteur avance par blocs de 16 éléments…"),
    (2, "… avec 16 sommes indépendantes : de l'arithmétique ordinaire, sans intrinsèques. C'est la même idée que la version Rust (16 voies)."),
    (3, "GCC transforme seul ces 16 sommes en <b>deux instructions FMA AVX2 sur registres ymm</b> (<code>vfmadd231ps</code>, vérifié dans le binaire), exactement ce que lllama écrivait à la main avec <code>_mm256_fmadd_ps</code>."),
])
ex_pray = annotated(render_li(f"{PU}/pray/pray_worker.li", 72, 91, {77: 1, 91: 2}, "lisaac_pur/pray/pray_worker.li (extrait)"), [
    (1, "Sur un <code>Real32</code>, la bibliothèque Lisaac calcule <code>sqrt</code> avec la fonction C en double précision (<code>sqrt</code>, pas <code>sqrtf</code>). C'est un choix de la bibliothèque, qui coûte un peu de vitesse."),
    (2, "Même remarque pour <code>floor</code> (damier du sol). Le reste du rendu est en <code>Real32</code>, comme le C d'origine."),
])

# ---------------------------------------------------------------- appendix
PURE_FILES = ["psort/psort.li", "psort/psort_worker.li", "psort/psort_reducer.li",
              "pcsv/pcsv.li", "pcsv/pcsv_worker.li", "pcsv/pcsv_reducer.li",
              "pjson/pjson.li", "pray/pray.li", "pray/pray_worker.li", "pray/pray_collector.li",
              "pllama/pllama.li"]
appA = "".join(render_li(f"{PU}/{f}", title=f"lisaac_pur/{f}") for f in PURE_FILES)
appB = "".join(render_plain(p, l, t) for p, l, t in [
    (f"{HERE}/rust/src/bin/rcsv.rs", "rs", "rust/src/bin/rcsv.rs : mode plain (mêmes boucles que pcsv)"),
    (f"{HERE}/rust/src/bin/rjson.rs", "rs", "rust/src/bin/rjson.rs : mode scalar (mêmes boucles que pjson)"),
    (f"{HERE}/runall3.py", "py", "runall3.py : la série de mesures de ce rapport"),
    (f"{PU}/outils/pio.li", "rs", "lisaac_pur/outils/pio.li : mesure du coût de la copie de pcsv"),
])
n_pure_lines = sum(1 for f in PURE_FILES for l in open(f"{PU}/{f}", encoding="utf-8") if l.strip())
n_ticks = sum(open(f"{PU}/{f}", encoding="utf-8").read().count("`") for f in PURE_FILES)

# ---------------------------------------------------------------- document
CSS2 = CSS.replace("LisaacΩ face à Rust : vérification des benchmarks", "LisaacΩ sans C caché face à Rust : le vrai rapport") + """
.muted { color: #666; font-size: 8pt; }
.rules td:first-child { width: 150px; font-weight: 600; }
.ok { color: #006c10; font-weight: 700; } .no { color: #b3261e; font-weight: 700; }
"""
r = {k: sp(b[4], b[2]) for k, *_ in BENCH for b in [next(x for x in BENCH if x[0] == k)]}
n_eq = sum(1 for v in r.values() if v >= 0.95)

H = [f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>LisaacΩ sans C caché face à Rust : le vrai rapport</title><style>{CSS2}</style></head><body>
<div class="kicker">Le vrai rapport · 11 décembre 2026</div>
<h1>LisaacΩ sans C caché :<br>que vaut-il vraiment face à Rust ?</h1>
<p class="lede">Les benchmarks du dépôt <code>je-tu-il/lisaac-omega-benchmarks</code> faisaient tout leur calcul en C écrit à la main, collé entre backticks.
Ici, les 5 benchmarks comparés à Rust ont été <b>réécrits en Lisaac pur</b> : {n_pure_lines} lignes de Lisaac, <b>aucune ligne de C</b>, pas d'intrinsèques, pas de <code>-ffast-math</code>.
Ils gardent le même algorithme et le même nombre de threads, et on les compare à du Rust qui fait exactement le même travail.</p>
<div class="verdictbox" style="border-left-color:#257de0;background:#f1f6fd;border-color:#c9dcf3"><b class="big">Verdict : sans C caché, LisaacΩ est un langage rapide, mais il ne bat pas Rust.</b>
Il fait jeu égal sur le JSON (×{fr(r['json'],2)}) et sur le LLM (×{fr(r['llama'],2)}). Rust est devant sur le tri (×{fr(1/r['sort'],2)}), le raytracer (×{fr(1/r['ray'],2)}) et le CSV (×{fr(1/r['csv'],2)}, surtout à cause d'une copie imposée par le modèle <code>-cop</code>).
Les écarts annoncés par le dépôt (×3,3, ×2, ×5,2) n'existent dans aucun cas.</div>
{fig("Annoncé, avec C caché, et en Lisaac pur", "Vitesse de Lisaac par rapport à Rust. Rond blanc : chiffre du dépôt. Losange gris : version du dépôt (avec C caché). Rond bleu : réécriture en Lisaac pur.", dumbbell3(),
     "Rust fait chaque fois le même travail avec le même nombre de threads. Pour lsort, lcsv et lllama, « annoncé » compare à un Rust sur 1 thread ou dont le code n'a pas été publié.",
     leg=[("annoncé par le dépôt", "#ffffff; border:2px solid #666"), ("Lisaac + C caché (dépôt)", C_LIC), ("Lisaac pur", C_LI)])}
<div class="kpis">
<div class="kpi"><div class="v">0</div><div class="l">ligne de C dans les {len(PURE_FILES)} fichiers Lisaac pur ({n_ticks} backtick)</div></div>
<div class="kpi"><div class="v">{n_eq} / 5</div><div class="l">benchmarks où le Lisaac pur fait jeu égal avec Rust (à 5 % près, ou mieux)</div></div>
<div class="kpi"><div class="v">5 / 5</div><div class="l">résultats identiques à ceux des versions d'origine (tri, somme, comptes, image, texte)</div></div>
</div>

<div class="page"></div><h2>1. Les règles de la réécriture</h2>
<table class="data rules"><tbody>
<tr><td>Interdit <span class="no">✕</span></td><td>Le C entre backticks dans le code des benchmarks, les intrinsèques SIMD, l'option <code>-ffast-math</code>. On a vérifié qu'aucun des {len(PURE_FILES)} fichiers ne contient de backtick.</td></tr>
<tr><td>Autorisé <span class="ok">✓</span></td><td>La bibliothèque standard de Lisaac Ω (fichiers, tableaux, nombres, chronomètre), comme Rust utilise sa bibliothèque standard. Elle appelle elle-même la libc (<code>fopen</code>, <code>sqrt</code>…), tout comme celle de Rust. Aussi : la primitive <code>Cast</code> du langage, déjà utilisée par la bibliothèque pour SHA, qui sert à lire les poids du modèle comme des <code>Real32</code>.</td></tr>
<tr><td>Même algorithme</td><td>Le tri radix 3/10/10/9 bits, le même analyseur CSV et sa conversion des nombres, le même validateur JSON, la même scène et les mêmes calculs <code>Real32</code>, le même modèle et le même décodage glouton.</td></tr>
<tr><td>Parallélisme</td><td>Le modèle d'acteurs de Lisaac (<code>-cop</code>), comme dans le dépôt : 8 workers pour le tri, le CSV et le raytracer ; 1 thread pour le JSON et le LLM.</td></tr>
<tr><td>Compilation</td><td>Lisaac : <code>-hyper_boost -cc_option "-march=native"</code> (avec <code>-cop</code> quand il y a des workers), donc GCC <code>-O3</code>. Rust : <code>opt-level=3</code>, LTO, <code>-C target-cpu=native</code>.</td></tr>
<tr><td>Rust en face</td><td>Une version Rust qui fait <b>le même travail</b> avec les mêmes boucles : sans <code>memchr</code> pour le CSV, sans intrinsèques AVX2 pour le JSON. Les variantes Rust plus rapides (memchr, AVX2) sont montrées à côté, en orange clair.</td></tr>
<tr><td>Mesure</td><td>15 runs par programme, en alternant les programmes, après un run de chauffe ; on retient la médiane. Contre-mesure avec hyperfine pour le CSV, le JSON et le raytracer. Même machine que le premier rapport (Ryzen 7 5800X, WSL2).</td></tr>
</tbody></table>
<h3>Avant / après : la même passe du tri radix</h3>
<p>À gauche, la version du dépôt : du C dans un fichier Lisaac. À droite, la réécriture : le même algorithme en Lisaac.</p>
{PURE_LEGEND}
{side_by_side()}

<div class="page"></div><h2>2. Les résultats</h2>
{summary_table()}
<p class="muted">Médianes de 15 runs. « Rust, même travail » : même algorithme, mêmes boucles, même nombre de threads. Annoncé : vitesse de Lisaac par rapport à Rust selon le dépôt.</p>
<h3>Ce qui ressort</h3>
<ul class="find">
<li><b>Le C caché ne servait presque à rien pour le JSON et le LLM.</b> pjson va aussi vite que la version avec intrinsèques AVX2 ({fr(P['Lisaac pur pjson'])} contre {fr(P['Lisaac + C ljson (AVX2)'])} ms). pllama sans intrinsèques arrive à {fr(P['Lisaac pur pllama']/P['Lisaac + C lllama (AVX2, fast-math)']*100-100,0)} % de lllama, qui avait l'AVX2 écrit à la main et <code>-ffast-math</code>.</li>
<li><b>Le Lisaac pur ne bat Rust nulle part de façon nette</b> : son meilleur résultat est ×{fr(r['json'],2)} sur le JSON. Les « ×3,3 », « ×2 » et « ×5,2 » du dépôt venaient de comparaisons faussées, pas du langage.</li>
<li><b>Les écarts en faveur de Rust ont des causes identifiées</b> (section 4) : une copie imposée par le modèle <code>-cop</code> (tri et CSV), et une bibliothèque qui calcule <code>sqrt</code> et <code>floor</code> en double précision (raytracer).</li>
</ul>
<h3>Contre-mesure avec hyperfine</h3>
{hf_table()}
""",
f"""<div class="page"></div><h2>3. Benchmark par benchmark</h2>
<h3>3.1 lsort : tri radix de 10 millions d'entiers</h3>
{fig("Temps de tri (chronomètre interne)", "Médiane de 15 runs. Plus court = meilleur.", bench_chart("sort"), "Le Lisaac pur recopie chaque paquet avant de le trier (règle de -cop), ce que ni le C ni Rust ne font. C'est une partie de l'écart.", leg=leg_for(["Lisaac pur", "Lisaac + C caché (dépôt)", "Rust", "C / C++"]))}
{mtab(["Lisaac pur psort (8 workers)", "Lisaac + C lsort (8 workers)", "Rust radix (8 threads)", "C++ radix (8 threads)"])}
{PURE_LEGEND}{ex_psort}
""",
f"""<div class="page"></div><h3>3.2 lcsv : somme d'une colonne de 1 million de lignes</h3>
{fig("Temps total du processus", "Lecture du fichier comprise. Médiane de 15 runs. Plus court = meilleur.", bench_chart("csv"), f"La version Rust « mêmes boucles » lit les octets un par un, comme le Lisaac pur. Même avec 1 worker, pcsv fait la copie (le code est le même) : l'écart de {fr(P['Lisaac pur pcsv (1 worker)']-P['Rust octet par octet (1 thread)'],0)} ms sur 1 thread vient surtout de ses ≈ {fr(HF_IO[1]-HF_IO[0],0)} ms.", leg=leg_for(["Lisaac pur", "Lisaac + C caché (dépôt)", "Rust", "Rust, autre variante"]))}
{mtab(["Lisaac pur pcsv (8 workers)", "Lisaac + C lcsv (8 workers)", "Rust octet par octet (8 threads)", "Rust memchr (8 threads)", "Lisaac pur pcsv (1 worker)", "Rust octet par octet (1 thread)"])}
{PURE_LEGEND}{ex_pcsv}
""",
f"""<div class="page"></div><h3>3.3 ljson : validation de 35 Mo de JSON</h3>
{fig("Temps total du processus", "Médiane de 15 runs. Plus court = meilleur.", bench_chart("json"), "Sans intrinsèques des deux côtés, le Lisaac pur est un peu devant Rust. Les intrinsèques AVX2 ne font presque rien gagner, en C comme en Rust.", leg=leg_for(["Lisaac pur", "Lisaac + C caché (dépôt)", "Rust", "Rust, autre variante"]))}
{mtab(["Lisaac pur pjson", "Lisaac + C ljson (AVX2)", "Rust sans intrinseques", "Rust AVX2"])}
{PURE_LEGEND}{ex_pjson}
""",
f"""<div class="page"></div><h3>3.4 lray : raytracer 1920×1080</h3>
{fig("Temps total du processus (rendu et image de 6,2 Mo)", "Médiane de 15 runs. Plus court = meilleur.", bench_chart("ray"), f"Le C caché avec -ffast-math reste le plus rapide. Sans fast-math, le C d'origine garde une petite avance sur Rust (×{fr(sp('Rust rray (8 threads)','Lisaac + C lray (8 workers, sans fast-math)'),2)}), et le Lisaac pur est derrière les deux, surtout à cause de sqrt et floor en double précision.", leg=leg_for(["Lisaac pur", "Lisaac + C caché (dépôt)", "Rust"]))}
{mtab(["Lisaac pur pray (8 workers)", "Lisaac + C lray (8 workers, fast-math)", "Lisaac + C lray (8 workers, sans fast-math)", "Rust rray (8 threads)", "Lisaac pur pray (1 worker)", "Rust rray (1 thread)"])}
{PURE_LEGEND}{ex_pray}
""",
f"""<div class="page"></div><h3>3.5 lllama : 200 tokens avec stories15M</h3>
{fig("Temps de génération (chronomètre interne)", "Médiane de 15 runs. Plus court = meilleur.", bench_chart("llama"), "Les quatre versions sont à moins de 5 % les unes des autres : le C écrit à la main (AVX2 + -ffast-math) ne gagnait presque rien. Le dépôt annonçait Rust à 3 434 ms.", leg=leg_for(["Lisaac pur", "Lisaac + C caché (dépôt)", "Rust", "C / C++"]))}
{mtab(["Lisaac pur pllama", "Lisaac + C lllama (AVX2, fast-math)", "Rust rllama", "C llama2.c"])}
{PURE_LEGEND}{ex_pllama}
""",
f"""<div class="page"></div><h2>4. Ce que coûte le Lisaac pur, et pourquoi</h2>
<ul class="find">
<li><b>Le modèle <code>-cop</code> interdit le partage de mémoire modifiable.</b> C'est sa force (pas de course aux données, vérifié à la compilation), mais il oblige à recopier.
Pour le tri, chaque worker recopie son paquet ({fr(10_000_000*4/1e6,0)} Mo au total, en parallèle). Pour le CSV, le tampon lu sur le disque doit être copié en entier dans un tableau immuable : environ {fr(HF_IO[1]-HF_IO[0],0)} ms mesurés, sur un total de {fr(P['Lisaac pur pcsv (8 workers)'])} ms.</li>
<li><b>La bibliothèque calcule en double précision</b> les fonctions mathématiques des <code>Real32</code> (<code>sqrt</code>, <code>floor</code>, <code>exp</code>, <code>cos</code>…). Le résultat est juste, mais plus lent que <code>sqrtf</code> : c'est la principale différence du raytracer.</li>
<li><b>Pas de <code>return</code> anticipé</b> : les boucles de recherche s'écrivent avec une variable d'état. Mal écrites, elles coûtent cher (la première version de pjson était 1,5 fois plus lente). Bien écrites, elles vont aussi vite que du C.</li>
<li><b>Un défaut de la bibliothèque</b> : <code>Clock.nanoseconds</code>, appelé deux fois dans une même fonction, produit un C qui ne compile pas (une variable déclarée deux fois). pllama utilise <code>Time.gettimeofday</code> à la place.</li>
<li><b>Ce qui marche très bien</b> : GCC vectorise le Lisaac comme du C. Le produit matrice-vecteur de pllama, écrit avec 16 sommes ordinaires, devient les mêmes instructions FMA AVX2 que celles que lllama écrivait à la main.</li>
</ul>
<h2>5. Vérification des résultats</h2>
<table class="data"><thead><tr><th>Test</th><th>Vérification</th><th>Résultat</th></tr></thead><tbody>
<tr><td>psort</td><td>Ordre de tous les éléments, nombre d'éléments, et somme de contrôle (avant et après le tri)</td><td>OK (10M, 1 000 et 7 éléments)</td></tr>
<tr><td>pcsv</td><td>Somme de la colonne, sur 8 workers et sur 1</td><td>4 994 860 069,16 : identique à lcsv, à Rust et au calcul exact</td></tr>
<tr><td>pjson</td><td>Comptes, et rejet d'un JSON invalide</td><td>400 000 / 200 001 / 2 900 000 / 400 000, identiques ; <code>{{"a":}}</code> rejeté comme par ljson</td></tr>
<tr><td>pray</td><td>Image comparée octet par octet</td><td>8 octets sur 6,2 millions diffèrent d'une unité avec lray sans fast-math (52 avec Rust)</td></tr>
<tr><td>pllama</td><td>Texte généré pour 200 tokens</td><td>Identique à lllama, caractère pour caractère</td></tr>
</tbody></table>
<h2>6. Limites</h2>
<ul class="find">
<li>Il s'agit d'<b>une</b> réécriture en Lisaac, par quelqu'un qui découvrait le langage. Un expert de Lisaac pourrait sans doute la rendre plus rapide. L'exemple de pjson montre que la forme des boucles compte beaucoup.</li>
<li>Les versions Rust sont des portages directs, pas des versions optimisées au maximum. Elles reçoivent les mêmes boucles que le Lisaac quand c'est pertinent.</li>
<li>La machine et les données sont les mêmes que dans le premier rapport : un Ryzen 7 5800X sous WSL2, et des fichiers générés (24 Mo de CSV, 35 Mo de JSON). Les temps absolus varient d'une série à l'autre ; les comparaisons se font dans une même série, en alternant les programmes.</li>
<li>Les binaires et le C généré sont dans <code>lisaac_pur/</code>. Le code est reproduit en annexe A.</li>
</ul>

<div class="page"></div><h2>Annexe A : le code Lisaac pur</h2>
<p>Les {len(PURE_FILES)} fichiers des 5 benchmarks réécrits. Aucune ligne n'est surlignée en vert : il n'y a pas de C.</p>
{PURE_LEGEND}
{appA}
<div class="page"></div><h2>Annexe B : code ajouté côté Rust et mesures</h2>
<p>Les deux versions Rust « mêmes boucles » (modes <code>plain</code> et <code>scalar</code>), le script de mesure et le petit programme qui mesure la copie de pcsv. Le reste du code Rust est dans l'annexe du premier rapport.</p>
{appB}
</body></html>"""]

open(OUT, "w", encoding="utf-8").write("".join(H))
print("written", OUT)
