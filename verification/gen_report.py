#!/usr/bin/env python3
"""Builds the HTML of the LisaacΩ vs Rust verification report (printed to PDF by a browser).

usage: gen_report.py <scratchpad> <out.html>
Reads: work/results.json (benchmark samples), work/composition.json (C vs Lisaac lines),
       the cloned Lisaac repos and the verification code.
"""
import html, json, math, re, statistics, sys, glob, os

S, OUT = sys.argv[1], sys.argv[2]
REPO = f"{S}/repo"
VER = os.path.dirname(os.path.abspath(__file__))
esc = html.escape

# ---------------------------------------------------------------- data
res = json.load(open(f"{S}/work/results.json"))
MED = {t["label"]: statistics.median(t["samples"]) for t in res["tests"]}
MINMAX = {t["label"]: (min(t["samples"]), max(t["samples"])) for t in res["tests"]}
NSAMP = {t["label"]: len(t["samples"]) for t in res["tests"]}
# Extra measurement (lray rebuilt WITHOUT -ffast-math, 15 runs, same session)
# Series 1 (the first report) + hyperfine cross-check, for the reproducibility section
RUN1 = {t["label"]: statistics.median(t["samples"]) for t in json.load(open(f"{S}/work/results_run1.json"))["tests"]}
RUN1["Lisaac lray sans fast-math (8 workers)"] = 18.9   # measured separately in series 1 (bench.py, 15 runs)
RUN1["Lisaac lray sans fast-math (1 coeur)"] = 51.2
HF = {k: [statistics.median(x["time_wall_clock"]["value"] for x in r["measurements"]) * 1000
          for r in json.load(open(f"{S}/work/hf/{k}.json"))["results"]] for k in ("csv", "json", "ray")}  # hyperfine 2.0 format, median wall time
COMP = json.load(open(f"{S}/work/composition.json"))

def m(label): return MED[label]
def sp(rust, li, src=None):
    """speed of Lisaac relative to Rust (>1 = Lisaac faster)"""
    src = src or MED
    return src[rust] / src[li]
LI_SORT, RS_SORT = "Lisaac lsort (radix, 8 threads)", "Rust radix (same algo, 8 threads)"
LI_LL, RS_LL = "Lisaac lllama (AVX2 intrinsics)", "Rust rllama (safe Rust, no intrinsics)"
LI_RAY, LI_RAYN, RS_RAY = "Lisaac lray (8 workers, fast-math)", "Lisaac lray sans fast-math (8 workers)", "Rust rray (8 threads, no fast-math)"
def faster(r):
    if abs(r - 1) < 0.05: return "égalité"
    return f"Lisaac ×{fr(r,2)} plus rapide" if r > 1 else f"Rust ×{fr(1/r,2)} plus rapide"
def fr(x, d=1):
    s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
    return s

# Palette (reference instance, validated slots 1-3 + neutral)
C_LI, C_RS, C_C, C_PY = "#257de0", "#f47230", "#00b894", "#8c8c8c"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

# ---------------------------------------------------------------- SVG helpers
def bar_path(x0, y, w, h, r=4):
    """bar anchored at x0 (square end), rounded data-end on the right"""
    if w <= r: return f'<rect x="{x0}" y="{y}" width="{max(w,1):.1f}" height="{h}"/>'
    return (f'<path d="M{x0},{y} H{x0+w-r:.1f} Q{x0+w:.1f},{y} {x0+w:.1f},{y+r} '
            f'V{y+h-r} Q{x0+w:.1f},{y+h} {x0+w-r:.1f},{y+h} H{x0} Z"/>')

def nice_ticks(vmax, n=5):
    raw = vmax / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), default=raw)
    return [i * step for i in range(math.ceil(vmax / step - 1e-9) + 1)]

def hbar_chart(rows, unit="ms", width=720, label_w=250, brackets=(), note_w=0, vmax=None, title=""):
    """rows: list of dicts {label, value, color, sub(optional), group_gap(optional)}"""
    bar_h, row_h = 18, 27
    top, bottom = 8, 30
    y = top; ys = []
    for r in rows:
        if r.get("gap"): y += 12
        ys.append(y); y += row_h
    plot_h = y
    h = plot_h + bottom
    x0 = label_w
    pw = width - label_w - 70 - note_w
    vmax = vmax or max(r["value"] for r in rows) * 1.08
    ticks = nice_ticks(vmax)
    vmax = max(vmax, ticks[-1])
    sx = lambda v: x0 + pw * v / vmax
    o = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img" aria-label="{esc(title)}" class="chart">']
    for t in ticks:
        o.append(f'<line x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="{top-4}" y2="{plot_h}" stroke="{GRID}" stroke-width="1"/>')
        o.append(f'<text x="{sx(t):.1f}" y="{plot_h+16}" class="tick" text-anchor="middle">{fr(t,0)}</text>')
    o.append(f'<text x="{x0+pw:.1f}" y="{plot_h+28}" class="tick" text-anchor="end">{esc(unit)}</text>')
    for r, yy in zip(rows, ys):
        o.append(f'<text x="{x0-10}" y="{yy+bar_h/2+1}" class="lab" text-anchor="end" dominant-baseline="middle">{esc(r["label"])}</text>')
        if r.get("sub"):
            o.append(f'<text x="{x0-10}" y="{yy+bar_h+5}" class="sub" text-anchor="end">{esc(r["sub"])}</text>')
        o.append(f'<g fill="{r["color"]}">{bar_path(x0, yy, sx(r["value"])-x0, bar_h)}</g>')
        o.append(f'<text x="{sx(r["value"])+6:.1f}" y="{yy+bar_h/2+1}" class="val" dominant-baseline="middle">{fr(r["value"])} {unit}</text>')
    o.append(f'<line x1="{x0}" x2="{x0}" y1="{top-4}" y2="{plot_h}" stroke="{AXIS}" stroke-width="1"/>')
    # brackets: (row_a, row_b, text, kind) drawn in the right margin
    for i, (a, b, text, kind) in enumerate(brackets):
        bx = width - note_w + 10 - (0 if kind == "fair" else 7)
        ya, yb = ys[a] + bar_h / 2, ys[b] + bar_h / 2
        col = INK if kind == "fair" else "#b3261e"
        dash = '' if kind == "fair" else ' stroke-dasharray="4 3"'
        o.append(f'<path d="M{bx},{ya} h8 V{yb} h-8" fill="none" stroke="{col}" stroke-width="1.5"{dash}/>')
        lines = text.split("\n")
        ym = ((ya + yb) / 2 if kind == "fair" else yb) - (len(lines) - 1) * 6
        for k, ln in enumerate(lines):
            o.append(f'<text x="{width - note_w + 24}" y="{ym+k*12:.1f}" class="brk" fill="{col}" dominant-baseline="middle">{esc(ln)}</text>')
    o.append("</svg>")
    return "".join(o)

def legend(items):
    return '<div class="legend">' + "".join(
        f'<span><i style="background:{c}"></i>{esc(t)}</span>' for t, c in items) + "</div>"

def dumbbell():
    """claimed vs measured speed-up of Lisaac over Rust, log scale"""
    data = [
        ("lsort · tri de 10M entiers", 213.25 / 64.58, m("Rust radix (same algo, 8 threads)") / m("Lisaac lsort (radix, 8 threads)")),
        ("lcsv · CSV 1M lignes", 101.5 / 50.6, m("Rust rcsv (same algo, 8 threads)") / m("Lisaac lcsv (8 workers)")),
        ("ljson · validation JSON", 48.2 / 48.5, m("Rust rjson (same validator)") / m("Lisaac ljson (validator)")),
        ("lray · raytracer Full HD", 53.4 / 56.9, m("Rust rray (8 threads, no fast-math)") / m("Lisaac lray (8 workers, fast-math)")),
        ("lllama · LLM stories15M", 3434.0 / 662.6, m("Rust rllama (safe Rust, no intrinsics)") / m("Lisaac lllama (AVX2 intrinsics)")),
    ]
    W, lw, top, rh = 720, 190, 40, 46
    H = top + rh * len(data) + 40
    lo, hi = 0.5, 6.0
    pw = W - lw - 45
    sx = lambda v: lw + pw * (math.log(v) - math.log(lo)) / (math.log(hi) - math.log(lo))
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" class="chart" role="img" aria-label="Écart annoncé contre écart mesuré">']
    # shaded halves
    o.append(f'<rect x="{lw}" y="{top-14}" width="{sx(1)-lw:.1f}" height="{rh*len(data)+4}" fill="#fbe9e2"/>')
    o.append(f'<rect x="{sx(1):.1f}" y="{top-14}" width="{lw+pw-sx(1):.1f}" height="{rh*len(data)+4}" fill="#e6f0fb"/>')
    o.append(f'<text x="{(lw+sx(1))/2:.1f}" y="{top-20}" class="zone" text-anchor="middle" fill="#a8461a">← Rust plus rapide</text>')
    o.append(f'<text x="{(sx(1)+lw+pw)/2:.1f}" y="{top-20}" class="zone" text-anchor="middle" fill="#1b64be">Lisaac plus rapide →</text>')
    for t in (0.5, 0.75, 1, 1.5, 2, 3, 4, 6):
        o.append(f'<line x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="{top-14}" y2="{top+rh*len(data)-10}" stroke="{"#9a9a9a" if t==1 else GRID}" stroke-width="{1.5 if t==1 else 1}"/>')
        o.append(f'<text x="{sx(t):.1f}" y="{top+rh*len(data)+4}" class="tick" text-anchor="middle">×{fr(t, 2 if t==0.75 else (1 if t%1 else 0))}</text>')
    o.append(f'<text x="{lw+pw/2:.1f}" y="{top+rh*len(data)+22}" class="tick" text-anchor="middle">Vitesse de Lisaac par rapport à Rust (échelle logarithmique, ×1 = égalité)</text>')
    for i, (lab, claimed, meas) in enumerate(data):
        y = top + i * rh + 6
        o.append(f'<text x="{lw-12}" y="{y}" class="lab" text-anchor="end" dominant-baseline="middle">{esc(lab)}</text>')
        x1, x2 = sx(claimed), sx(meas)
        o.append(f'<line x1="{x1:.1f}" x2="{x2:.1f}" y1="{y}" y2="{y}" stroke="#9a9a9a" stroke-width="2"/>')
        o.append(f'<circle cx="{x1:.1f}" cy="{y}" r="6" fill="#fff" stroke="{INK2}" stroke-width="2"/>')
        o.append(f'<circle cx="{x2:.1f}" cy="{y}" r="6.5" fill="#6a4ce2" stroke="#fff" stroke-width="2"/>')
        o.append(f'<text x="{x1:.1f}" y="{y-11}" class="dval" text-anchor="middle" fill="{INK2}">annoncé ×{fr(claimed)}</text>')
        o.append(f'<text x="{x2:.1f}" y="{y+18}" class="dval b" text-anchor="middle">mesuré ×{fr(meas,2)}</text>')
    o.append("</svg>")
    return "".join(o), data

def composition_chart():
    rows = sorted(COMP, key=lambda r: -r["c"] / (r["c"] + r["lisaac"]))
    W, lw, rh, top = 720, 90, 21, 6
    pw = W - lw - 150
    H = top + rh * len(rows) + 26
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" class="chart" role="img" aria-label="Part de C écrit à la main par dépôt">']
    for t in (0, 25, 50, 75, 100):
        x = lw + pw * t / 100
        o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top-2}" y2="{top+rh*len(rows)}" stroke="{GRID}"/>')
        o.append(f'<text x="{x:.1f}" y="{top+rh*len(rows)+14}" class="tick" text-anchor="middle">{t} %</text>')
    for i, r in enumerate(rows):
        y = top + i * rh
        tot = r["c"] + r["lisaac"]; pc = r["c"] / tot
        wc = pw * pc
        o.append(f'<text x="{lw-8}" y="{y+8}" class="lab" text-anchor="end" dominant-baseline="middle">{esc(r["repo"])}</text>')
        o.append(f'<rect x="{lw}" y="{y}" width="{wc-1:.1f}" height="16" fill="{C_C}"/>')
        o.append(f'<g fill="{C_LI}">{bar_path(lw+wc+1, y, pw-wc-1, 16)}</g>')
        o.append(f'<text x="{lw+6}" y="{y+8.5}" class="inbar" dominant-baseline="middle">{round(100*pc)} % C</text>')
        o.append(f'<text x="{lw+pw+8}" y="{y+8.5}" class="sub2" dominant-baseline="middle">{r["c"]} l. C · {r["lisaac"]} l. Lisaac</text>')
    o.append("</svg>")
    return "".join(o)

def pipeline_diagram():
    W, H = 720, 250
    box = lambda x, y, w, h, fill, stroke, lines, cls="dg": (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>' +
        "".join(f'<text x="{x+w/2}" y="{y+h/2+(k-(len(lines)-1)/2)*13:.1f}" class="{cls}{" b" if k==0 else ""}" text-anchor="middle" dominant-baseline="middle">{esc(t)}</text>' for k, t in enumerate(lines)))
    arrow = lambda x1, y1, x2, y2: f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{INK2}" stroke-width="1.5" marker-end="url(#ah)"/>'
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" class="chart" role="img" aria-label="Ce qui est réellement compilé">',
         f'<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{INK2}"/></marker></defs>']
    # Lisaac source file with two parts
    o.append(f'<text x="10" y="14" class="dg b">Benchmark « LisaacΩ » (fichier .li)</text>')
    o.append(f'<rect x="10" y="22" width="200" height="150" rx="6" fill="#fff" stroke="{AXIS}" stroke-width="1.5"/>')
    o.append(box(20, 32, 180, 40, "#e6f0fb", C_LI, ["Lisaac", "créer 8 workers, envoyer", "les messages, afficher"]))
    o.append(box(20, 80, 180, 82, "#e0f6f0", C_C, ["C écrit à la main", "entre `backticks` :", "tri, parseur CSV/JSON,", "raytracer, matmul AVX2,", "chronomètre…"]))
    o.append(arrow(212, 97, 262, 97))
    o.append(box(266, 72, 130, 50, "#f7f7f7", AXIS, ["Compilateur Lisaac", "recopie le C tel quel"]))
    o.append(arrow(398, 97, 440, 97))
    o.append(box(444, 72, 120, 50, "#f7f7f7", AXIS, ["lsort.c généré", "(2 656 lignes)"]))
    o.append(arrow(566, 97, 600, 97))
    o.append(box(604, 64, 108, 66, "#fff3e0", "#d28e05", ["GCC", "-O3 -march=native", "(+ -ffast-math)"]))
    # Rust lane
    o.append(f'<text x="10" y="200" class="dg b">Version Rust (écrite pour ce rapport)</text>')
    o.append(box(10, 208, 200, 36, "#fdeee6", C_RS, ["Code Rust (même algorithme)"]))
    o.append(arrow(212, 226, 600, 226))
    o.append(box(604, 206, 108, 40, "#fff3e0", "#d28e05", ["rustc / LLVM", "-C opt-level=3"]))
    o.append(f'<text x="420" y="218" class="note" text-anchor="middle">pas de -ffast-math possible en Rust</text>')
    o.append("</svg>")
    return "".join(o)

# ---------------------------------------------------------------- code rendering
def classify_chars(text):
    """returns list of lines, each a list of (segment, in_backticks) + whether line is mostly C"""
    inside = False; lines = []
    for line in text.split("\n"):
        segs = []; buf = ""; st = inside; cin = cout = 0
        for ch in line:
            if ch == "`":
                if buf: segs.append((buf, st)); buf = ""
                segs.append(("`", "tick")); st = not st; continue
            buf += ch
            if not ch.isspace():
                if st: cin += 1
                else: cout += 1
        if buf: segs.append((buf, st))
        kind = "c" if (cin > cout or (inside and not line.strip())) else ("li" if line.strip() else "")
        if line.strip() == "`": kind = "c"
        lines.append((segs, kind)); inside = st
    return lines

def render_li(path, first=1, last=None, notes=None, title=None):
    """Lisaac source with inline-C regions shaded; notes = {line: badge_number}"""
    text = open(path, encoding="utf-8").read().rstrip("\n")
    lines = classify_chars(text)
    last = last or len(lines)
    notes = notes or {}
    o = ['<div class="code li">']
    if title: o.append(f'<div class="fname">{esc(title)}</div>')
    for n in range(first, last + 1):
        segs, kind = lines[n - 1]
        body = "".join(
            f'<b class="bt">`</b>' if st == "tick" else (f'<span class="cs">{esc(s)}</span>' if st else esc(s))
            for s, st in segs) or " "
        badge = f'<span class="badge">{notes[n]}</span>' if n in notes else ""
        o.append(f'<div class="ln {kind}"><span class="no">{n}</span><span class="tx">{body}</span>{badge}</div>')
    o.append("</div>")
    return "".join(o)

def render_plain(path, lang, title=None):
    text = open(path, encoding="utf-8").read().rstrip("\n")
    cmt = "#" if lang == "py" else "//"
    o = ['<div class="code plain">']
    o.append(f'<div class="fname">{esc(title or os.path.basename(path))}</div>')
    for n, line in enumerate(text.split("\n"), 1):
        i = line.find(cmt) if lang != "toml" else line.find("#")
        # avoid treating "//" inside strings (rare here) — good enough for display
        if i >= 0 and line[:i].count('"') % 2 == 0:
            body = esc(line[:i]) + f'<span class="cm">{esc(line[i:])}</span>'
        else:
            body = esc(line)
        o.append(f'<div class="ln"><span class="no">{n}</span><span class="tx">{body or " "}</span></div>')
    o.append("</div>")
    return "".join(o)

def annotated(code_html, notes):
    items = "".join(f'<li><span class="badge">{k}</span><div>{v}</div></li>' for k, v in notes)
    return f'<div class="annot">{code_html}<ol class="notes">{items}</ol></div>'

CODE_LEGEND = ('<div class="legend small"><span><i style="background:#d9f3ec;border:1px solid #00b894"></i>C écrit à la main (entre backticks `…`)</span>'
               '<span><i style="background:#eaf2fc;border:1px solid #257de0"></i>Lisaac</span>'
               '<span><span class="badge">1</span> annotation</span></div>')

# ---------------------------------------------------------------- charts
dumb_svg, dumb_data = dumbbell()

sort_chart = hbar_chart([
    dict(label="LisaacΩ lsort · radix, 8 threads", value=m("Lisaac lsort (radix, 8 threads)"), color=C_LI),
    dict(label="Rust · même radix, 8 threads", value=m("Rust radix (same algo, 8 threads)"), color=C_RS),
    dict(label="C++ · même radix, 8 threads", value=m("C++ radix (same algo, 8 threads)"), color=C_C),
    dict(label="Rust sort_unstable · 1 thread", value=m("Rust sort_unstable (1 thread)"), color=C_RS, gap=True, sub="algorithme différent (tri par comparaison)"),
    dict(label="NumPy np.sort · 1 thread", value=m("NumPy np.sort (1 thread)"), color=C_PY, sub="algorithme différent, données aléatoires équivalentes"),
], note_w=150, brackets=[(0, 1, "Comparaison\néquitable :\n" + faster(sp(RS_SORT, LI_SORT)), "fair"),
                          (0, 3, "Comparaison\ndu dépôt :\n« Lisaac ×3,3 »", "readme")],
   title="Tri de 10 millions d'entiers")

csv_chart = hbar_chart([
    dict(label="LisaacΩ lcsv · 8 workers", value=m("Lisaac lcsv (8 workers)"), color=C_LI),
    dict(label="Rust · même parseur, 8 threads", value=m("Rust rcsv (same algo, 8 threads)"), color=C_RS),
    dict(label="LisaacΩ lcsv · limité à 1 cœur", value=m("Lisaac lcsv (pinned to 1 core)"), color=C_LI, gap=True),
    dict(label="Rust · même parseur, 1 thread", value=m("Rust rcsv (same algo, 1 thread)"), color=C_RS),
], note_w=150, brackets=[(0, 1, "8 threads des deux\ncôtés : égalité", "fair"),
                          (0, 3, "Le « ×2 » du dépôt\ncorrespond à un Rust\nsur 1 seul thread", "readme")],
   title="CSV 1 million de lignes")

json_chart = hbar_chart([
    dict(label="LisaacΩ ljson · validateur", value=m("Lisaac ljson (validator)"), color=C_LI, sub="compte les éléments, ne construit rien"),
    dict(label="Rust · même validateur", value=m("Rust rjson (same validator)"), color=C_RS),
    dict(label="Rust serde_json · vrai parseur", value=m("Rust serde_json (full DOM)"), color=C_RS, gap=True, sub="construit tous les objets en mémoire"),
    dict(label="Python json.load · vrai parseur", value=m("Python json.load"), color=C_PY, sub="construit tous les objets en mémoire"),
], note_w=150, brackets=[(0, 1, "Même travail :\négalité", "fair"),
                          (0, 3, "Comparé par le dépôt\n(« ×13,6 ») mais pas\nle même travail", "readme")],
   title="JSON 35 Mo")

ray_chart = hbar_chart([
    dict(label="LisaacΩ lray · 8 workers, -ffast-math", value=m("Lisaac lray (8 workers, fast-math)"), color=C_LI),
    dict(label="LisaacΩ lray · 8 workers, sans fast-math", value=m("Lisaac lray sans fast-math (8 workers)"), color=C_LI, sub="recompilé pour ce rapport"),
    dict(label="Rust · même scène, 8 threads", value=m("Rust rray (8 threads, no fast-math)"), color=C_RS),
    dict(label="LisaacΩ lray · 1 cœur, -ffast-math", value=m("Lisaac lray (pinned to 1 core)"), color=C_LI, gap=True),
    dict(label="LisaacΩ lray · 1 cœur, sans fast-math", value=m("Lisaac lray sans fast-math (1 coeur)"), color=C_LI),
    dict(label="Rust · même scène, 1 thread", value=m("Rust rray (1 thread)"), color=C_RS),
], note_w=150, brackets=[(1, 2, "Sans -ffast-math :\n" + faster(sp(RS_RAY, LI_RAYN)), "fair")],
   title="Raytracer 1920×1080")

llama_chart = hbar_chart([
    dict(label="LisaacΩ lllama · AVX2 à la main", value=m("Lisaac lllama (AVX2 intrinsics)"), color=C_LI),
    dict(label="Rust · Rust sûr, sans intrinsèques", value=m("Rust rllama (safe Rust, no intrinsics)"), color=C_RS),
    dict(label="C · llama2.c (référence)", value=m("C llama2.c run.c (1 thread)"), color=C_C),
    dict(label="Rust selon le dépôt (58,2 tok/s)", value=200 / 58.2 * 1000, color="#f9c3a5", gap=True, sub="chiffre annoncé, code jamais publié"),
], note_w=150, brackets=[(0, 1, "Mesuré :\n" + faster(sp(RS_LL, LI_LL)), "fair"),
                          (0, 3, "Annoncé :\n« Lisaac ×5,2 »", "readme")],
   title="Génération de 200 tokens")

# ---------------------------------------------------------------- annotated excerpts
L = lambda p: f"{REPO}/{p}"
ex_sort = annotated(render_li(L("lsort-lisaac/sort_worker.li"), 7, 66, {12: 1, 38: 2, 64: 3, 65: 4}, "lsort-lisaac/sort_worker.li"), [
    (1, "<b>Tout le tri est une fonction C ordinaire</b>, placée entre backticks dans l'en-tête du fichier Lisaac. Le compilateur Lisaac la recopie telle quelle dans le fichier .c généré."),
    (2, "Les trois passes du tri radix : des boucles <code>for</code> en C, avec des tableaux C (<code>uint32_t c0[1024]</code>)."),
    (3, "<b>La seule partie Lisaac du worker</b> : un appel à la fonction C, lui aussi écrit entre backticks…"),
    (4, "… puis l'envoi du message « terminé » au coordinateur. C'est le modèle d'acteurs <code>-cop</code> : la seule vraie contribution du langage."),
])
ex_sortmain = annotated(render_li(L("lsort-lisaac/lsort.li"), 33, 77, {39: 1, 43: 2, 49: 3, 55: 4, 71: 5}, "lsort-lisaac/lsort.li (extrait)"), [
    (1, "Les tableaux sont alloués avec <code>malloc</code>… en C."),
    (2, "Le générateur de nombres aléatoires est en C."),
    (3, "Le chronomètre est l'API Windows <code>QueryPerformanceCounter</code>, en C. Le programme ne compile donc pas tel quel sous Linux ou macOS."),
    (4, "La répartition en 8 paquets (1<sup>re</sup> passe du tri) est en C."),
    (5, "<b>Seule boucle Lisaac</b> : envoyer un paquet à chacun des 8 workers."),
])
ex_csv = annotated(render_li(L("lcsv-lisaac/csv_worker.li"), 10, 49, {10: 1, 22: 2, 28: 3, 41: 4}, "lcsv-lisaac/csv_worker.li (extrait)"), [
    (1, "Le parseur CSV est entièrement en C."),
    (2, "Les colonnes sont trouvées en cherchant les virgules avec <code>memchr</code>, la fonction de la libc (déjà optimisée en SIMD). <b>Les guillemets ne sont pas gérés</b> : une valeur <code>\"Paris, France\"</code> décale toutes les colonnes. Ce n'est pas un parseur CSV complet, contrairement au <code>csv.reader</code> de Python auquel il est comparé."),
    (3, "Conversion de texte en nombre « maison » : rapide, mais pas exacte."),
    (4, "<code>frac *= 0.1</code> accumule des erreurs d'arrondi. Un vrai parseur (Rust <code>str::parse</code>, Python <code>float()</code>) donne le nombre exact."),
])
ex_json = annotated(render_li(L("ljson-lisaac/ljson.li"), 41, 66, {41: 1, 49: 2, 57: 3, 62: 4}, "ljson-lisaac/ljson.li (extrait)"), [
    (1, "Le « parseur JSON » est du C."),
    (2, "Intrinsèques AVX2 écrites à la main (<code>_mm256_cmpeq_epi8</code>) : c'est du C spécifique aux processeurs x86, pas du Lisaac."),
    (3, "Quand une chaîne se termine, <b>on incrémente seulement un compteur</b>. La chaîne n'est ni copiée, ni décodée (<code>\\n</code>, <code>\\u00e9</code>…), ni gardée en mémoire."),
    (4, "Les séquences d'échappement sont sautées sans être vérifiées. Plus loin, le texte après la valeur principale n'est pas vérifié non plus. C'est un compteur, pas un parseur : <code>json.load</code> fait 10 à 20 fois plus de travail."),
])
ex_llama = annotated(render_li(L("lllama-lisaac/lllama.li"), 81, 105, {81: 1, 86: 2, 90: 3, 97: 4}, "lllama-lisaac/lllama.li (extrait)"), [
    (1, "Le produit matrice-vecteur, qui prend presque tout le temps de calcul, est en C."),
    (2, "Les registres AVX2 (<code>__m256</code>) sont manipulés à la main…"),
    (3, "… avec des instructions FMA explicites (<code>_mm256_fmadd_ps</code>). C'est l'optimisation qui donne la vitesse. La version Rust de ce rapport n'en a pas besoin : à partir de Rust ordinaire (<code>f32::mul_add</code>), LLVM génère des FMA AVX2 sur registres ymm (<code>vfmadd231ps</code>, vérifié dans le binaire)."),
    (4, "Le programme lllama compte 261 lignes de C pour 21 lignes de Lisaac. Le reste du fichier (attention, RMSNorm, softmax, chargement du modèle) est aussi en C."),
])

# ---------------------------------------------------------------- reproducibility
REPRO = [  # (label, rust, lisaac, hyperfine (key, rust_idx, li_idx) or None)
    ("lsort · même radix, 8 threads", RS_SORT, LI_SORT, None),
    ("lcsv · 8 threads", "Rust rcsv (same algo, 8 threads)", "Lisaac lcsv (8 workers)", ("csv", 1, 0)),
    ("lcsv · 1 cœur", "Rust rcsv (same algo, 1 thread)", "Lisaac lcsv (pinned to 1 core)", None),
    ("ljson · même validateur", "Rust rjson (same validator)", "Lisaac ljson (validator)", ("json", 1, 0)),
    ("lray · 8 threads, -ffast-math", RS_RAY, LI_RAY, ("ray", 2, 0)),
    ("lray · 8 threads, sans fast-math", RS_RAY, LI_RAYN, ("ray", 2, 1)),
    ("lray · 1 cœur, sans fast-math", "Rust rray (1 thread)", "Lisaac lray sans fast-math (1 coeur)", None),
    ("lllama · génération", RS_LL, LI_LL, None),
]
def repro_rows():
    out = []
    for lab, rs, li, hf in REPRO:
        r1, r2 = sp(rs, li, RUN1), sp(rs, li, MED)
        r3 = HF[hf[0]][hf[1]] / HF[hf[0]][hf[2]] if hf else None
        out.append((lab, r1, r2, r3))
    return out
def repro_chart():
    rows = repro_rows()
    W, lw, top, rh = 720, 210, 30, 30
    lo, hi = 0.75, 1.6
    pw = W - lw - 30
    H = top + rh * len(rows) + 36
    sx = lambda v: lw + pw * (math.log(v) - math.log(lo)) / (math.log(hi) - math.log(lo))
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" class="chart" role="img" aria-label="Rapports de vitesse sur trois mesures">']
    o.append(f'<rect x="{sx(0.95):.1f}" y="{top-12}" width="{sx(1.05)-sx(0.95):.1f}" height="{rh*len(rows)}" fill="#efefef"/>')
    o.append(f'<text x="{sx(1):.1f}" y="{top-17}" class="zone" text-anchor="middle" fill="{INK2}">zone d\'égalité (±5 %)</text>')
    o.append(f'<text x="{lw+4}" y="{top-17}" class="zone" fill="#a8461a">← Rust plus rapide</text>')
    o.append(f'<text x="{lw+pw}" y="{top-17}" class="zone" text-anchor="end" fill="#1b64be">Lisaac plus rapide →</text>')
    for t in (0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5):
        o.append(f'<line x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="{top-12}" y2="{top+rh*len(rows)-12}" stroke="{"#9a9a9a" if t==1 else GRID}" stroke-width="{1.5 if t==1 else 1}"/>')
        o.append(f'<text x="{sx(t):.1f}" y="{top+rh*len(rows)+2}" class="tick" text-anchor="middle">×{fr(t, 0 if t==1 else 1)}</text>')
    o.append(f'<text x="{lw+pw/2:.1f}" y="{top+rh*len(rows)+20}" class="tick" text-anchor="middle">Vitesse de Lisaac par rapport à Rust (échelle logarithmique)</text>')
    for i, (lab, r1, r2, r3) in enumerate(rows):
        y = top + i * rh
        o.append(f'<text x="{lw-12}" y="{y}" class="lab" text-anchor="end" dominant-baseline="middle">{esc(lab)}</text>')
        vals = [v for v in (r1, r2, r3) if v]
        o.append(f'<line x1="{sx(min(vals)):.1f}" x2="{sx(max(vals)):.1f}" y1="{y}" y2="{y}" stroke="#bdbdbd" stroke-width="2"/>')
        o.append(f'<circle cx="{sx(r1):.1f}" cy="{y}" r="5.5" fill="#fff" stroke="{INK2}" stroke-width="2"/>')
        if r3: o.append(f'<rect x="{sx(r3)-5:.1f}" y="{y-5}" width="10" height="10" fill="{INK}" stroke="#fff" stroke-width="1.5" transform="rotate(45 {sx(r3):.1f} {y})"/>')
        o.append(f'<circle cx="{sx(r2):.1f}" cy="{y}" r="6" fill="#6a4ce2" stroke="#fff" stroke-width="2"/>')
    o.append("</svg>")
    return ("<figure><div class='ftitle'>Les rapports de vitesse sur trois mesures indépendantes</div>"
            "<div class='fsub'>Même travail, même nombre de threads. Plus les trois symboles sont proches, plus le résultat est stable.</div>" +
            legend([("série 1", "#ffffff; border:2px solid #666"), ("série 2 (graphiques)", "#6a4ce2"), ("hyperfine", INK)]) + "".join(o) + "</figure>")
def repro_tbl():
    rows = repro_rows()
    def c(v): return "—" if v is None else f"×{fr(v,2)}"
    def concl(r1, r2, r3):
        vals = [v for v in (r1, r2, r3) if v]
        if all(abs(v-1) < 0.05 for v in vals): return "Égalité, stable"
        if all(v < 1 for v in vals): return "Rust devant, stable"
        if all(v > 1 for v in vals): return "Lisaac devant, stable"
        return "Proche de l'égalité, varie selon la série"
    body = "".join(f"<tr><td>{esc(l)}</td><td class='n'>{c(a)}</td><td class='n'>{c(b)}</td><td class='n'>{c(d)}</td><td>{concl(a,b,d)}</td></tr>" for l, a, b, d in rows)
    return ("<table class='data'><thead><tr><th>Comparaison (vitesse de Lisaac / Rust)</th><th>Série 1</th><th>Série 2</th><th>hyperfine</th><th>Conclusion</th></tr></thead><tbody>" + body + "</tbody></table>")
repro_svg, repro_table = repro_chart(), repro_tbl()

# ---------------------------------------------------------------- claims table
def verdict(kind, text):
    ic = {"faux": ("✕", "#dc3c3d", "Faux"), "eq": ("=", "#666666", "Égalité"), "vrai": ("✓", "#0aac23", "Vrai"),
          "warn": ("!", "#f18a59", "Trompeur")}[kind]
    return f'<span class="verd"><span class="vi" style="background:{ic[1]}">{ic[0]}</span><b>{ic[2]}</b></span> {text}'

claims = [
    ("lsort", "LisaacΩ 3,3x plus rapide que Rust", f"Rust {fr(1/sp(RS_SORT, LI_SORT),2)}x plus rapide avec le même algorithme",
     verdict("faux", "Le dépôt compare un tri radix sur 8 threads à un tri par comparaison sur 1 thread.")),
    ("lcsv", "LisaacΩ 1,4 à 2x plus rapide que Rust", f"Égalité ({fr(m('Lisaac lcsv (8 workers)'))} contre {fr(m('Rust rcsv (same algo, 8 threads)'))} ms)",
     verdict("faux", "L'écart annoncé correspond à un Rust sur 1 seul thread (le dépôt ne précise pas).")),
    ("ljson", "Égalité avec Rust", f"Égalité ({fr(m('Lisaac ljson (validator)'))} contre {fr(m('Rust rjson (same validator)'))} ms)",
     verdict("vrai", "Mais le programme compte les éléments, il ne construit rien.")),
    ("lray", "Au coude à coude avec Rust", f"Lisaac {fr(sp(RS_RAY, LI_RAY),2)}x plus rapide ; {fr(sp(RS_RAY, LI_RAYN),2)}x sans -ffast-math",
     verdict("vrai", "L'avance vient surtout de -ffast-math (que Rust n'a pas), puis de GCC face à LLVM : le rendu est du C.")),
    ("lllama", "LisaacΩ 5,2x plus rapide que Rust", f"Égalité ({fr(200/m(LI_LL)*1000,0)} tok/s pour Lisaac, {fr(200/m(RS_LL)*1000,0)} pour Rust)",
     verdict("faux", "Le code Rust du dépôt n'est pas publié ; 58 tok/s, c'est un Rust très peu optimisé.")),
    ("lsort", "1,5x plus rapide que NumPy", f"{fr(m('NumPy np.sort (1 thread)')/m(LI_SORT),2)}x ici",
     verdict("warn", "8 threads contre np.sort sur 1 thread, et algorithmes différents.")),
    ("lcsv", "23,7x plus rapide que Python", f"{fr(m('Python csv.reader')/m('Lisaac lcsv (8 workers)'))}x ici",
     verdict("warn", "Ordre de grandeur juste, mais le parseur Lisaac ne gère pas les guillemets.")),
    ("ljson", "13,6x plus rapide que Python", f"{fr(m('Python json.load')/m('Lisaac ljson (validator)'))}x ici",
     verdict("warn", "Pas le même travail : json.load construit tous les objets.")),
]
claims_html = "<table class='claims'><thead><tr><th>Test</th><th>Annoncé par le dépôt</th><th>Mesuré ici (même travail)</th><th>Verdict</th></tr></thead><tbody>" + "".join(
    f"<tr><td><b>{a}</b></td><td>{esc(b)}</td><td>{esc(c)}</td><td>{d}</td></tr>" for a, b, c, d in claims) + "</tbody></table>"

def mtable(labels):
    rows = "".join(f"<tr><td>{esc(l)}</td><td class='n'>{fr(MED[l])}</td><td class='n'>{fr(MINMAX[l][0])}</td><td class='n'>{fr(MINMAX[l][1])}</td><td class='n'>{NSAMP[l]}</td></tr>"
                   for l in labels if l in MINMAX)
    return f"<table class='data'><thead><tr><th>Programme</th><th>Médiane (ms)</th><th>Min</th><th>Max</th><th>Runs</th></tr></thead><tbody>{rows}</tbody></table>"

# ---------------------------------------------------------------- appendix code
appA = [
    (f"{VER}/rust/src/bin/rsort.rs", "rs", "rust/src/bin/rsort.rs : portage de lsort"),
    (f"{VER}/rust/src/bin/rcsv.rs", "rs", "rust/src/bin/rcsv.rs : portage de lcsv"),
    (f"{VER}/rust/src/bin/rjson.rs", "rs", "rust/src/bin/rjson.rs : portage de ljson, plus le mode serde_json"),
    (f"{VER}/rust/src/bin/rray.rs", "rs", "rust/src/bin/rray.rs : portage de lray"),
    (f"{VER}/rust/src/bin/rllama.rs", "rs", "rust/src/bin/rllama.rs : portage de lllama"),
    (f"{VER}/rust/Cargo.toml", "toml", "rust/Cargo.toml"),
    (f"{VER}/rust/.cargo/config.toml", "toml", "rust/.cargo/config.toml"),
    (f"{VER}/sort_ref.cpp", "cpp", "sort_ref.cpp : référence C++ (même radix, plus std::sort)"),
    (f"{VER}/wincompat.h", "cpp", "wincompat.h : remplace le chronomètre Windows sous Linux"),
    (f"{VER}/runall2.py", "py", "runall2.py : lance tous les tests, 15 fois, en alternance"),
    (f"{VER}/composition.py", "py", "composition.py : compte les lignes de C et de Lisaac"),
    (f"{VER}/py_csv.py", "py", "py_csv.py : référence Python CSV"),
    (f"{VER}/py_json.py", "py", "py_json.py : référence Python JSON"),
]
appA_html = "".join(render_plain(p, lang, t) for p, lang, t in appA if os.path.exists(p))
appB_files = ["lsort-lisaac/lsort.li", "lsort-lisaac/sort_worker.li", "lsort-lisaac/sort_reducer.li",
              "lcsv-lisaac/lcsv.li", "lcsv-lisaac/csv_worker.li", "lcsv-lisaac/csv_reducer.li",
              "ljson-lisaac/ljson.li", "lray-lisaac/lray.li", "lray-lisaac/ray_worker.li", "lray-lisaac/ray_collector.li",
              "lllama-lisaac/lllama.li"]
appB_html = "".join(render_li(L(f), title=f) for f in appB_files)

# ---------------------------------------------------------------- document
lsort_li, lsort_rs = m("Lisaac lsort (radix, 8 threads)"), m("Rust radix (same algo, 8 threads)")
CSS = f"""
@page {{ size: A4; margin: 15mm 14mm 16mm 14mm;
  @bottom-right {{ content: counter(page) " / " counter(pages); font: 8pt 'Segoe UI', sans-serif; color: {INK2}; }}
  @bottom-left {{ content: "LisaacΩ face à Rust : vérification des benchmarks"; font: 8pt 'Segoe UI', sans-serif; color: {INK2}; }} }}
@page :first {{ @bottom-left {{ content: none }} @bottom-right {{ content: none }} }}
* {{ box-sizing: border-box; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font: 10pt/1.5 'Segoe UI', system-ui, sans-serif; color: {INK}; margin: 0; }}
h1 {{ font-size: 25pt; line-height: 1.15; margin: 0 0 6px; letter-spacing: -.01em; }}
h2 {{ font-size: 16pt; margin: 0 0 8px; padding-top: 2px; }}
h3 {{ font-size: 12pt; margin: 18px 0 6px; }}
h2, h3, .legend.small, figure .ftitle, figure .fsub {{ break-after: avoid; page-break-after: avoid; }}
p {{ margin: 0 0 8px; }}
code {{ font: 8.6pt Consolas, 'DejaVu Sans Mono', monospace; background: #f3f3f3; padding: 0 3px; border-radius: 3px; }}
.page {{ break-before: page; }}
.kicker {{ color: {INK2}; font-size: 9pt; text-transform: uppercase; letter-spacing: .08em; margin-bottom: 6px; }}
.lede {{ font-size: 11.5pt; color: #333; max-width: 640px; }}
.verdictbox {{ border: 1px solid #e3c9c4; background: #fdf3f1; border-left: 5px solid #dc3c3d; border-radius: 6px; padding: 12px 16px; margin: 16px 0; }}
.verdictbox b.big {{ font-size: 13pt; display:block; margin-bottom: 4px; }}
.kpis {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 14px 0; }}
.kpi {{ border: 1px solid #e7e7e7; border-radius: 6px; padding: 10px 12px; }}
.kpi .v {{ font-size: 20pt; font-weight: 600; line-height: 1.1; }}
.kpi .l {{ color: {INK2}; font-size: 8.5pt; }}
figure {{ margin: 10px 0 14px; break-inside: avoid; }}
figcaption {{ font-size: 8.5pt; color: {INK2}; margin-top: 4px; }}
figure .ftitle {{ font-weight: 600; font-size: 10pt; margin-bottom: 2px; }}
figure .fsub {{ color: {INK2}; font-size: 8.5pt; margin-bottom: 6px; }}
.chart text {{ font-family: 'Segoe UI', system-ui, sans-serif; }}
.chart .tick {{ font-size: 9px; fill: {INK2}; }}
.chart .lab {{ font-size: 10.5px; fill: {INK}; }}
.chart .sub {{ font-size: 8.5px; fill: {INK2}; font-style: italic; }}
.chart .sub2 {{ font-size: 8.5px; fill: {INK2}; }}
.chart .val {{ font-size: 10px; fill: {INK}; font-weight: 600; }}
.chart .brk {{ font-size: 9.5px; font-weight: 600; }}
.chart .zone {{ font-size: 10px; font-weight: 600; }}
.chart .dval {{ font-size: 9.5px; }} .chart .dval.b {{ font-weight: 700; fill: #4a32b8; }}
.chart .inbar {{ font-size: 8.5px; fill: #0b0b0b; font-weight: 600; }}
.chart .dg {{ font-size: 9.5px; fill: {INK}; }} .chart .dg.b {{ font-weight: 700; }}
.chart .note {{ font-size: 9px; fill: {INK2}; font-style: italic; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 14px; font-size: 8.5pt; color: {INK2}; margin: 2px 0 4px; }}
.legend i {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }}
.legend.small {{ font-size: 8pt; }}
.legend .badge {{ margin-right: 4px; }}
ul.find {{ padding-left: 18px; margin: 6px 0 10px; }} ul.find li {{ margin-bottom: 5px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8.8pt; margin: 6px 0 12px; break-inside: avoid; }}
th {{ text-align: left; color: {INK2}; font-weight: 600; border-bottom: 1px solid {AXIS}; padding: 4px 6px; }}
td {{ border-bottom: 1px solid {GRID}; padding: 5px 6px; vertical-align: top; }}
td.n {{ text-align: right; font-variant-numeric: tabular-nums; }}
.verd {{ white-space: nowrap; margin-right: 4px; }}
.vi {{ display: inline-block; width: 15px; height: 15px; border-radius: 50%; color: #fff; text-align: center; font-size: 9px; line-height: 15px; font-weight: 700; margin-right: 4px; }}
.annot {{ display: grid; grid-template-columns: 1fr 205px; gap: 12px; align-items: start; margin: 8px 0 14px; }}
.notes {{ list-style: none; margin: 0; padding: 0; font-size: 8.6pt; }}
.notes li {{ display: grid; grid-template-columns: 22px 1fr; margin-bottom: 8px; }}
.badge {{ display: inline-block; min-width: 16px; height: 16px; border-radius: 8px; background: {INK}; color: #fff; font: 700 9px/16px 'Segoe UI', sans-serif; text-align: center; }}
.code {{ font: 7.4pt/1.42 Consolas, 'DejaVu Sans Mono', monospace; border: 1px solid #e2e2e2; border-radius: 5px; overflow: hidden; margin: 0 0 10px; }}
.code .fname {{ font: 600 8pt 'Segoe UI', sans-serif; background: #f4f4f4; border-bottom: 1px solid #e2e2e2; padding: 3px 8px; color: #333; }}
.code .ln {{ display: grid; grid-template-columns: 30px 1fr auto; break-inside: avoid; }}
.code .no {{ color: #a0a0a0; text-align: right; padding-right: 7px; user-select: none; }}
.code .tx {{ white-space: pre-wrap; word-break: break-all; padding-right: 4px; }}
.code.li .ln.c {{ background: #e6f6f1; box-shadow: inset 3px 0 0 #00b894; }}
.code.li .ln.li {{ background: #eef4fc; box-shadow: inset 3px 0 0 #257de0; }}
.code .bt {{ color: #00876b; background: #b7eadc; border-radius: 2px; }}
.code .cm {{ color: #6a737d; font-style: italic; }}
.code .badge {{ margin: 1px 4px 0 0; transform: scale(.9); }}
.callout {{ background: #f6f6f6; border-radius: 6px; padding: 9px 12px; font-size: 9pt; margin: 8px 0 12px; break-inside: avoid; }}
.two {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
.toc {{ columns: 2; font-size: 9.5pt; padding-left: 18px; }}
"""

def fig(title, sub, body, cap="", leg=None):
    return (f'<figure><div class="ftitle">{title}</div><div class="fsub">{sub}</div>' +
            (legend(leg) if leg else "") + body + (f"<figcaption>{cap}</figcaption>" if cap else "") + "</figure>")

LEG3 = [("LisaacΩ", C_LI), ("Rust", C_RS), ("C / C++", C_C), ("NumPy", C_PY)]
H = []
H.append(f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>LisaacΩ face à Rust : vérification des benchmarks</title><style>{CSS}</style></head><body>
<div class="kicker">Rapport de vérification · 11 décembre 2026</div>
<h1>LisaacΩ est-il plus rapide que Rust ?<br>Vérification des benchmarks</h1>
<p class="lede">Le dépôt <code>je-tu-il/lisaac-omega-benchmarks</code> affirme que LisaacΩ bat Rust, avec des écarts allant jusqu'à ×5,2.
On a compilé ses programmes avec le vrai compilateur LisaacΩ 0.7 (<code>lisaac-omega/lisaac</code>). On a écrit des versions Rust qui font exactement le même travail. Puis on a tout mesuré sur la même machine.</p>
<div class="verdictbox"><b class="big">Verdict : les affirmations « plus rapide que Rust » ne tiennent pas.</b>
À travail égal et à nombre de threads égal, Rust est à égalité avec LisaacΩ ou plus rapide, sauf sur le raytracer. Là, l'avance de Lisaac vient de l'option <code>-ffast-math</code>, réservée à son côté.
Les gros écarts annoncés viennent de comparaisons faussées : 8 threads contre 1, des algorithmes différents, ou un code Rust qui n'a jamais été publié.
Surtout, <b>presque tout le calcul de ces benchmarks est du C écrit à la main</b> et collé dans le code Lisaac.</div>
""")
H.append(fig("Écart annoncé contre écart mesuré", "Vitesse de LisaacΩ par rapport à Rust. Rond blanc : chiffre du dépôt. Rond violet : notre mesure, avec le même travail et le même nombre de threads.",
             dumb_svg, "Les 5 benchmarks du dépôt comparés à Rust. Sur une échelle logarithmique, un même écart visuel correspond au même rapport de vitesse.",
             leg=[("annoncé par le dépôt", "#ffffff; border:2px solid #666"), ("mesuré (même travail)", "#6a4ce2")]))
H.append(f"""<div class="kpis">
<div class="kpi"><div class="v">0 / 3</div><div class="l">avantages annoncés sur Rust (lsort ×3,3, lcsv ×2, lllama ×5,2) confirmés à travail égal</div></div>
<div class="kpi"><div class="v">51 à 93 %</div><div class="l">des lignes de code de chaque dépôt sont du C écrit à la main entre backticks</div></div>
<div class="kpi"><div class="v">0</div><div class="l">fichier Rust publié dans les 14 dépôts : les chiffres Rust annoncés sont invérifiables</div></div>
</div>""")

H.append(f"""<div class="page"></div><h2>1. Ce qu'il faut retenir</h2>
<ul class="find">
<li><b>Les programmes sont réels et donnent des résultats justes.</b> Ils compilent avec le compilateur officiel LisaacΩ 0.7 et les options annoncées (<code>-cop -hyper_boost</code>). Les tris sont vérifiés, la somme CSV est exacte au centime, et le texte généré par lllama est identique à celui de la version Rust.</li>
<li><b>Mais ce n'est pas vraiment du Lisaac qui calcule.</b> Dans les 14 dépôts, toutes les boucles de calcul sont écrites en C entre backticks. Les seules boucles en Lisaac servent à distribuer le travail aux 8 workers (voir section 2). En pratique, on compare donc GCC à LLVM, pas Lisaac à Rust.</li>
<li><b>Le « ×3,3 » de lsort compare deux choses différentes</b> : un tri radix sur 8 threads contre un tri par comparaison sur 1 seul thread. Avec le même algorithme, Rust est plus rapide ({fr(lsort_rs)} ms contre {fr(lsort_li)} ms).</li>
<li><b>Le « ×2 » de lcsv s'explique par le parallélisme</b> : à nombre de threads égal, les deux langages sont à égalité, que ce soit sur 8 threads ou sur 1.</li>
<li><b>Le « ×5,2 » de lllama est faux</b> : une version en Rust ordinaire, sans code non sûr ni intrinsèques, fait jeu égal (~{fr(200/m(RS_LL)*1000,0)} contre ~{fr(200/m(LI_LL)*1000,0)} tokens/s). Selon la série de mesures, l'un ou l'autre passe devant de 2 à 7 %.</li>
<li><b>Le seul avantage réel du côté Lisaac (lray) vient surtout de <code>-ffast-math</code></b> : cette option autorise GCC à simplifier les calculs à virgule flottante. Sans elle, l'avance tombe à 0–11 % sur 8 threads selon la série. Elle reste d'environ 20 % sur 1 cœur, ce qui tient à GCC face à LLVM, puisque tout le rendu est du C.</li>
<li><b>Les résultats se reproduisent.</b> Deux séries complètes à des moments différents, plus une contre-mesure avec hyperfine, donnent les mêmes conclusions. Les temps absolus varient de 15 à 35 % d'une série à l'autre (état de la machine), mais pas les rapports de vitesse (section 4).</li>
<li><b>Les comparaisons avec Python ne mesurent pas le même travail</b> : ljson compte les éléments, alors que <code>json.load</code> construit tous les objets.</li>
</ul>
<h3>Récapitulatif des affirmations</h3>
{claims_html}
<h3>Méthode</h3>
<table class="data"><tbody>
<tr><td>Machine</td><td>AMD Ryzen 7 5800X (8 cœurs / 16 threads), Linux 6.18 sous WSL2</td></tr>
<tr><td>LisaacΩ</td><td>Compilateur 0.7, construit depuis <code>lisaac-omega/lisaac</code> (commit 282d589). Options des README : <code>-cop -hyper_boost -cc_option "-march=native"</code>, plus <code>-ffast-math</code> pour lcsv, lray et lllama. GCC 11.4.</td></tr>
<tr><td>Rust</td><td>rustc 1.100.1, <code>opt-level=3</code>, LTO, <code>codegen-units=1</code>, <code>-C target-cpu=native</code>. Bibliothèque standard, plus <code>memchr</code> (équivalent du <code>memchr</code> de la libc utilisé par lcsv) et <code>serde_json</code> pour le parseur JSON complet.</td></tr>
<tr><td>Portage</td><td>Chaque version Rust reprend le même algorithme que le C du dépôt : même découpage en 8 tranches, même conversion des nombres, même scène, même modèle. Le code est en annexe A.</td></tr>
<tr><td>Seule adaptation</td><td>Les programmes Lisaac appellent le chronomètre Windows (<code>QueryPerformanceCounter</code>). Un petit fichier d'en-tête (<code>wincompat.h</code>) le remplace par <code>clock_gettime</code> sous Linux. Le code source n'est pas modifié.</td></tr>
<tr><td>Mesure</td><td>15 runs par programme, en alternant les programmes, après 1 run de chauffe ; on retient la médiane. Deux séries complètes ont été faites à des moments différents, et une contre-mesure indépendante avec hyperfine 2.0 (section 4). Les graphiques utilisent la 2<sup>e</sup> série. Pour lsort et lllama, c'est le chronomètre interne du programme qui compte. Pour les autres, c'est la durée totale du processus.</td></tr>
<tr><td>Données</td><td>Le dépôt ne fournit pas ses fichiers. On a généré un CSV de 1 million de lignes (24 Mo) et un JSON de 200 000 objets (35 Mo). Le modèle est le stories15M officiel. Les temps absolus ne sont donc pas comparables à ceux du dépôt, mais les rapports entre langages le sont.</td></tr>
</tbody></table>
<h3>Vérification des résultats</h3>
<table class="data"><thead><tr><th>Test</th><th>Vérification</th><th>Résultat</th></tr></thead><tbody>
<tr><td>Tri</td><td>Tableau trié (<code>a[i-1] ≤ a[i]</code>) pour Lisaac, Rust et C++</td><td>OK partout</td></tr>
<tr><td>CSV</td><td>Somme de la colonne 4, comparée à un calcul exact en <code>Decimal</code> (Python)</td><td>4 994 860 069,16 pour les deux versions : exact</td></tr>
<tr><td>JSON</td><td>Comptes d'objets, tableaux, chaînes et nombres</td><td>400 000 / 200 001 / 2 900 000 / 400 000, identiques</td></tr>
<tr><td>Raytracer</td><td>Image PPM comparée octet par octet</td><td>84 octets sur 6,2 millions diffèrent d'une unité (effet de -ffast-math)</td></tr>
<tr><td>LLM</td><td>Texte généré pour 200 tokens (choix glouton)</td><td>Identique, caractère pour caractère</td></tr>
</tbody></table>
""")

H.append(f"""<div class="page"></div><h2>2. Ce qui est vraiment compilé</h2>
<p>Lisaac permet d'insérer du C directement dans le code, entre backticks (<code>`…`</code>). Les benchmarks utilisent ce mécanisme pour <b>tout</b> le calcul. Le compilateur Lisaac recopie ce C dans le fichier <code>.c</code> qu'il génère, puis GCC compile le tout.</p>
{fig("Le chemin du code source jusqu'au binaire", "Les deux parties d'un fichier de benchmark « LisaacΩ », comparées à la version Rust", pipeline_diagram(), "On l'a vérifié sur lsort : le fichier lsort.c généré contient la fonction C mot pour mot (ligne 145), et le code issu de Lisaac se contente de l'appeler (ligne 2257).")}
{fig("Part de C écrit à la main dans chaque dépôt", "Lignes non vides hors commentaires. Les lignes Lisaac comptent aussi les en-têtes et les déclarations.", composition_chart(), "Méthode : une ligne compte comme du C si la plupart de ses caractères sont entre backticks. Le script composition.py est en annexe A.", leg=[("C écrit à la main", C_C), ("Lisaac", C_LI)])}
<div class="callout"><b>Où sont les boucles écrites en Lisaac ?</b> On a relevé toutes les boucles hors backticks dans les 14 dépôts. Chacune est soit <code>from 0 to (workers - 1) do</code> (envoyer une tâche à chaque worker), soit la boucle d'attente des connexions du serveur HTTP.
<b>Aucune boucle qui traite les données n'est écrite en Lisaac.</b> La seule contribution du langage est le modèle d'acteurs <code>-cop</code>, qui lance les threads et gère les messages.</div>
<div class="page"></div><h3>Exemple : le worker de lsort</h3>
{CODE_LEGEND}
{ex_sort}
""")
H.append(f"""<div class="page"></div><h3>Exemple : le programme principal de lsort</h3>
{CODE_LEGEND}
{ex_sortmain}

<div class="page"></div><h2>3. Résultats, benchmark par benchmark</h2>
<h3>3.1 lsort : trier 10 millions d'entiers</h3>
{fig("Temps de tri", "Médiane de 15 runs. Plus court = meilleur.", sort_chart,
     "Le dépôt compare la barre 1 à la barre 4 (tri radix sur 8 threads contre tri par comparaison sur 1 thread). La comparaison équitable est entre les barres 1 et 2. Le C++, avec exactement le même code, est encore plus rapide : la surcouche Lisaac coûte du temps au lieu d'en faire gagner.", leg=LEG3)}
<p>À noter : le README de lsort reconnaît lui-même que, à algorithme égal, Rust est devant (54,38 ms contre 57,05 ms). La page d'accueil du dépôt ne garde que le « ×3,3 ».</p>
{mtable(["Lisaac lsort (radix, 8 threads)", "Rust radix (same algo, 8 threads)", "C++ radix (same algo, 8 threads)", "Rust sort_unstable (1 thread)", "NumPy np.sort (1 thread)"])}

<h3>3.2 lcsv : additionner une colonne de 1 million de lignes CSV</h3>
{fig("Temps total du processus", "Lecture du fichier comprise. Médiane de 15 runs. Plus court = meilleur.", csv_chart,
     f"Python csv.reader : {fr(m('Python csv.reader'),0)} ms (pas affiché pour garder l'échelle lisible). Le dépôt annonce Rust à 101,5 ms sans préciser le nombre de threads : c'est cohérent avec une version sur 1 thread.", leg=[("LisaacΩ", C_LI), ("Rust", C_RS)])}
{mtable(["Lisaac lcsv (8 workers)", "Rust rcsv (same algo, 8 threads)", "Lisaac lcsv (pinned to 1 core)", "Rust rcsv (same algo, 1 thread)", "Python csv.reader"])}
""")
H.append(f"""{CODE_LEGEND}{ex_csv}
<h3>3.3 ljson : « parser » 35 Mo de JSON</h3>
{fig("Temps total du processus", "Médiane de 15 runs (3 pour Python). Plus court = meilleur.", json_chart,
     "Les deux premières barres font le même travail : vérifier la structure et compter les éléments. Un vrai parseur construit tous les objets en mémoire : c'est ce que fait json.load, auquel le dépôt compare ljson.", leg=[("LisaacΩ", C_LI), ("Rust", C_RS), ("Python", C_PY)])}
{mtable(["Lisaac ljson (validator)", "Rust rjson (same validator)", "Rust serde_json (full DOM)", "Python json.load"])}
""")
H.append(f"""<div class="page"></div>{CODE_LEGEND}{ex_json}
<h3>3.4 lray : raytracer 1920×1080</h3>
{fig("Temps total du processus (rendu et écriture de l'image de 6,2 Mo)", "Médiane de 15 runs. Plus court = meilleur.", ray_chart,
     f"Seul LisaacΩ est compilé avec -ffast-math (README de lray). Sans cette option, l'écart sur 8 threads tombe à ×{fr(sp(RS_RAY, LI_RAYN),2)} dans cette série (×0,99 dans la série 1). Sur 1 cœur, le C compilé par GCC garde environ 20 % d'avance sur notre version Rust, même sans fast-math. C'est le seul avantage mesuré en faveur du côté « Lisaac ». Il tient au compilateur C (GCC contre LLVM) ou à des détails de notre portage, pas au langage Lisaac : tout le rendu est du C.", leg=[("LisaacΩ", C_LI), ("Rust", C_RS)])}
<p class="callout"><b>Comment lire les lignes « 1 cœur »</b> : pour Lisaac, les 8 workers tournent sur un seul cœur (<code>taskset</code>). Pour Rust, il n'y a qu'un thread. Les variantes « sans fast-math » ont été recompilées et mesurées dans la même série que les autres (15 runs).</p>
""")
H.append(f"""<div class="page"></div><h3>3.5 lllama : générer 200 tokens avec le modèle stories15M</h3>
{fig("Temps de génération de 200 tokens", "Chronomètre interne, médiane de 15 runs. Plus court = meilleur.", llama_chart,
     "Barre claire : le chiffre Rust annoncé par le dépôt (58,2 tokens/s, soit 3 434 ms), dont le code n'a jamais été publié. Une version Rust ordinaire, écrite pour ce rapport, est " + fr(3434.0/m(RS_LL)) + " fois plus rapide que ce chiffre.", leg=[("LisaacΩ", C_LI), ("Rust", C_RS), ("C", C_C)])}
{mtable(["Lisaac lllama (AVX2 intrinsics)", "Rust rllama (safe Rust, no intrinsics)", "C llama2.c run.c (1 thread)"])}
{CODE_LEGEND}{ex_llama}

<div class="page"></div><h2>4. Reproductibilité</h2>
<p>Pour vérifier que les chiffres ne dépendent pas d'un run chanceux, tout a été mesuré trois fois :</p>
<ul class="find"><li><b>Série 1</b> : la série de la première version du rapport (15 runs par programme, en alternance).</li>
<li><b>Série 2</b> : une série complète refaite plus tard, avec les mêmes programmes et les mêmes données (15 runs). C'est celle des graphiques.</li>
<li><b>hyperfine</b> : un outil de mesure indépendant de nos scripts (25 à 30 runs après 3 runs de chauffe). Il chronomètre le processus entier, donc il ne sert pas pour lllama, où le chargement du modèle fausserait la comparaison.</li></ul>
{repro_svg}
{repro_table}
<div class="callout"><b>Ce qui change d'une série à l'autre</b> : les temps absolus. La série 2 est 15 à 35 % plus rapide sur tous les programmes, Lisaac comme Rust, à cause de l'état de la machine sous WSL2 (charge, fréquence du processeur). <b>Ce qui ne change pas</b> : le sens des comparaisons. Les seuls cas qui bougent sont ceux qui restent dans la zone d'égalité (lcsv, lllama) et lray sans fast-math (de l'égalité à 11 %).
Les vérifications de résultats (tri, somme, comptes, image, texte) ont été refaites : elles donnent exactement les mêmes sorties.</div>

<div class="page"></div><h2>5. Limites de cette vérification</h2>
<ul class="find">
<li><b>Ce n'est pas la même machine</b> que celle de l'auteur, et elle tourne sous WSL2, ce qui ajoute un peu de variation d'un run à l'autre. Les conclusions s'appuient sur des rapports de vitesse mesurés dans la même session, en alternant les programmes.</li>
<li><b>Ce ne sont pas les mêmes données</b> : les fichiers CSV et JSON du dépôt ne sont pas fournis. Ceux qu'on a générés ont la même forme (1M de lignes, 200 000 objets), mais une taille différente.</li>
<li><b>Le code Rust du dépôt reste inconnu.</b> On ne peut pas reproduire ses chiffres, seulement montrer qu'un Rust équivalent fait aussi bien.</li>
<li><b>Seuls 5 benchmarks sur 14 ont été mesurés</b> : ce sont les 5 qui comparent Lisaac à Rust. Les 9 autres se comparent à Python, NumPy ou des outils Windows. On a seulement analysé leur code (section 2).</li>
<li>Nos versions Rust sont des portages directs, pas des versions optimisées au maximum. Le radix Rust garde par exemple les vérifications de bornes. Un Rust plus travaillé ne pourrait qu'élargir l'écart.</li>
</ul>
<h3>Pour reproduire</h3>
<p>Tout le code est dans le dossier <code>verification/</code> et reproduit en annexe A. Il faut construire le compilateur (<code>gcc -O2 bin/lisaac.c -o bin/lisaac</code>), compiler les benchmarks avec les options des README et <code>-cc_option "-include wincompat.h"</code>, lancer <code>cargo build --release</code> dans <code>verification/rust</code>, puis <code>runall2.py</code>.</p>

<div class="page"></div><h2>Annexe A : code de vérification</h2>
<p>Le code écrit pour ce rapport : les versions Rust, la référence C++, l'adaptation du chronomètre et les scripts de mesure.</p>
{appA_html}
<div class="page"></div><h2>Annexe B : sources LisaacΩ testées</h2>
<p>Les sources des 5 benchmarks mesurés, tels que publiés par <code>je-tu-il</code>. Les zones en vert sont du C écrit à la main (entre backticks), les zones en bleu sont du Lisaac.</p>
{CODE_LEGEND}
{appB_html}
</body></html>""")

open(OUT, "w", encoding="utf-8").write("".join(H))
print("written", OUT)
