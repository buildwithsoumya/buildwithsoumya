#!/usr/bin/env python3
"""Render the profile README as a circuit board: SVG boards built from live GitHub data.

Stdlib only. Run: GH_TOKEN=<token> python3 scripts/render.py
"""
import base64
import datetime as dt
import json
import os
import re
import textwrap
import urllib.request
from xml.sax.saxutils import escape as esc

LOGIN = "buildwithsoumya"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets")
FONTS = os.path.join(ROOT, "scripts", "fonts")
SIMPLE_ICONS = "https://cdn.jsdelivr.net/npm/simple-icons@13.21.0/icons/{}.svg"
W = 840

BG, MASK, BODY, EDGE = "#000000", "#0a0b0a", "#141613", "#23261f"
SILK, DIM = "#efeadf", "#8d8a80"
GOLD, GOLD_HI, COPPER = "#c9a24a", "#f2d27a", "#5e3d21"
LED_OFF, GREEN = "#1b1c18", "#5fd38d"
LED = [LED_OFF, "#4a3a12", "#8a6a1e", GOLD, GOLD_HI]
# resistor colour code, in band order, for the language split
BANDS = ["#e8c547", "#3f6fc4", "#4f9a5a", "#8a5cc0", "#8d8a80"]
EASE = "cubic-bezier(.16,1,.3,1)"


def font_face(family, file):
    with open(os.path.join(FONTS, file), "rb") as f:
        data = base64.b64encode(f.read()).decode()
    return f"@font-face{{font-family:{family};font-weight:100 900;src:url(data:font/woff2;base64,{data}) format('woff2')}}"


FONT_CSS = font_face("BS", "big-shoulders-display-latin.woff2") + font_face("TM", "share-tech-mono-400-latin.woff2")
CSS = f"""
text{{fill:{SILK};font-family:TM,monospace}}.bs{{font-family:BS,sans-serif;font-weight:900}}.dim{{fill:{DIM}}}.gold{{fill:{GOLD}}}
.sig{{animation:sig 3.4s linear infinite}}@keyframes sig{{from{{stroke-dashoffset:400}}to{{stroke-dashoffset:0}}}}
.blink{{animation:blink 2.2s ease-in-out infinite}}@keyframes blink{{50%{{opacity:.3}}}}
.up{{animation:up .9s {EASE} both}}@keyframes up{{from{{opacity:0;transform:translateY(10px)}}}}
.on{{animation:on .5s ease-out both}}@keyframes on{{from{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""


def svg(w, h, body, css=""):
    defs = (f'<pattern id="pour" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<rect width="7" height="7" fill="{MASK}"/><rect width="1.2" height="7" fill="#0f110e"/></pattern>'
            f'<linearGradient id="shine" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<style>{FONT_CSS}{CSS}{css}</style><defs>{defs}</defs>{body}</svg>')


def board(w, h, title, right=""):
    """Black solder-mask board with ground pour, gold mounting holes and a silkscreen header."""
    s = [f'<rect width="{w}" height="{h}" rx="18" fill="{BG}"/>',
         f'<rect x="2" y="2" width="{w - 4}" height="{h - 4}" rx="16" fill="url(#pour)" stroke="{EDGE}" stroke-width="2"/>']
    for x, y in ((22, 22), (w - 22, 22), (22, h - 22), (w - 22, h - 22)):
        s.append(f'<circle cx="{x}" cy="{y}" r="8" fill="{BG}" stroke="{GOLD}" stroke-width="4"/>')
    s.append(f'<text x="48" y="28" font-size="12" letter-spacing="2" class="dim">{esc(title)}</text>')
    if right:
        s.append(f'<text x="{w - 48}" y="28" font-size="12" letter-spacing="2" text-anchor="end" class="dim">{esc(right)}</text>')
    return "".join(s)


def trace(pts, delay=0.0, pulse=True):
    d = "M" + "L".join(f"{x} {y}" for x, y in pts)
    s = f'<path d="{d}" fill="none" stroke="{COPPER}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
    if pulse:
        s += (f'<path d="{d}" pathLength="400" fill="none" stroke="{GOLD_HI}" stroke-width="3" stroke-linecap="round" '
              f'stroke-linejoin="round" stroke-dasharray="26 374" class="sig" style="animation-delay:-{delay:.2f}s"/>')
    return s


def via(x, y):
    return f'<circle cx="{x}" cy="{y}" r="4" fill="{BG}" stroke="{GOLD}" stroke-width="2.2"/>'


def chip(x, y, w, h, designator, pins=6, cls="", style=""):
    """IC package: body, gold pins on top and bottom edges, pin-1 dot, designator in silkscreen."""
    s = [f'<g class="{cls}" style="{style}">']
    step = w / (pins + 1)
    for i in range(1, pins + 1):
        px = x + i * step - 3
        s.append(f'<rect x="{px:.1f}" y="{y - 7}" width="6" height="8" rx="1" fill="{GOLD}"/>'
                 f'<rect x="{px:.1f}" y="{y + h - 1}" width="6" height="8" rx="1" fill="{GOLD}"/>')
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{BODY}" stroke="{EDGE}" stroke-width="1.5"/>'
             f'<circle cx="{x + 9}" cy="{y + 9}" r="2.5" fill="{EDGE}"/>'
             f'<text x="{x}" y="{y - 13}" font-size="11" letter-spacing="1" class="dim">{designator}</text></g>')
    return "".join(s)


# ---------------------------------------------------------------- hero board
def hero(n_parts):
    H = 440
    b = [board(W, H, "BUILDWITHSOUMYA · REV 2026 · 1:1", "PWR")]
    b.append(f'<circle cx="{W - 92}" cy="24" r="5" fill="{GREEN}" class="blink"/>')

    # traces first so chips and text sit on top of them
    b.append(trace([(372, 262), (500, 262), (500, 118), (560, 118)], 0))
    b.append(trace([(500, 262), (500, 244), (560, 244)], 1.1))
    b.append(trace([(500, 262), (500, 366), (560, 366)], 2.2))
    for y in (118, 244, 366):
        b.append(trace([(780, y), (812, y)], pulse=False) + via(812, y))
    b.append(via(500, 262))

    # identity
    b.append(f'<g class="up"><text x="44" y="130" class="bs" font-size="74" letter-spacing="1">SOUMYA</text>'
             f'<text x="44" y="206" class="bs" font-size="74" letter-spacing="1">PRAKASH JENA</text></g>')
    b.append(f'<g class="up" style="animation-delay:.15s">'
             f'<text x="48" y="246" font-size="16">CSE Core undergrad, VIT Chennai.</text>'
             f'<text x="48" y="270" font-size="16">Building real projects, end to end.</text></g>')
    b.append(f'<circle cx="54" cy="303" r="5" fill="{GREEN}" class="blink"/>'
             f'<text x="68" y="308" font-size="14" letter-spacing="2">OPEN TO OPPORTUNITIES</text>')

    # silkscreen note block inside a courtyard outline
    b.append(f'<rect x="44" y="334" width="430" height="70" rx="4" fill="none" stroke="{DIM}" stroke-dasharray="4 4"/>'
             f'<text x="58" y="354" font-size="10" letter-spacing="2" class="gold">NOTE</text>')
    for i, line in enumerate(textwrap.wrap("I enjoy turning ideas into clean, working code: tricky DSA problems "
                                            "or small side projects, end to end.", 58)):
        b.append(f'<text x="58" y="{374 + i * 18}" font-size="13">{esc(line)}</text>')

    # chips
    for i, (y, des, big, small) in enumerate([(78, "U1", "VIT CHENNAI", "B.TECH · CSE CORE"),
                                              (204, "U2", "LEARNING", "AI/ML · CLOUD"),
                                              (330, "U3", f"{n_parts} PARTS", "STACK · SEE BOM BELOW")]):
        h = 80 if i < 2 else 72
        b.append(chip(560, y, 220, h, des, pins=7, cls="up", style=f"animation-delay:{.25 + i * .12:.2f}s"))
        b.append(f'<g class="up" style="animation-delay:{.3 + i * .12:.2f}s">'
                 f'<text x="580" y="{y + h / 2 + 4:.0f}" class="bs" font-size="28" font-weight="800" letter-spacing="1">{esc(big)}</text>'
                 f'<text x="580" y="{y + h / 2 + 24:.0f}" font-size="11" letter-spacing="1.5" class="dim">{esc(small)}</text></g>')

    # passives: a pair of SMD caps by the chips
    for x, y, lab in ((520, 168, "C1"), (520, 300, "C2")):
        b.append(f'<rect x="{x}" y="{y}" width="8" height="10" rx="1" fill="{GOLD}"/><rect x="{x + 14}" y="{y}" width="8" height="10" rx="1" fill="{GOLD}"/>'
                 f'<text x="{x + 26}" y="{y + 9}" font-size="9" class="dim">{lab}</text>')
    return svg(W, H, "".join(b))


# ---------------------------------------------------------------- connector buttons
def button(des, label, primary=False):
    w, h = 272, 72
    fill, ink = (GOLD, MASK) if primary else (MASK, GOLD)
    s = [f'<rect width="{w}" height="{h}" rx="12" fill="{BG}"/>',
         f'<rect x="4" y="4" width="{w - 8}" height="{h - 8}" rx="10" fill="{fill}" stroke="{GOLD}" stroke-width="2.5"/>']
    for i in range(12):  # edge-connector fingers
        s.append(f'<rect x="{30 + i * 18.5:.1f}" y="{h - 16}" width="10" height="8" rx="1.5" fill="{ink if primary else GOLD}" fill-opacity="{.35 if primary else .55}"/>')
    s.append(f'<text x="22" y="26" font-size="11" letter-spacing="1" style="fill:{ink}">{des}</text>'
             f'<text x="{w / 2}" y="40" text-anchor="middle" class="bs" font-size="26" letter-spacing="4" style="fill:{ink}">{esc(label)}</text>')
    css = ""
    if primary:
        s.append(f'<clipPath id="c"><rect x="4" y="4" width="{w - 8}" height="{h - 8}" rx="10"/></clipPath>'
                 f'<g clip-path="url(#c)"><rect x="-90" y="0" width="70" height="{h}" fill="url(#shine)" class="shine"/></g>')
        css = (f".shine{{animation:shine 5s {EASE} 1s infinite}}"
               f"@keyframes shine{{0%{{transform:translateX(0) skewX(-20deg)}}30%,100%{{transform:translateX({w + 160}px) skewX(-20deg)}}}}")
    return svg(w, h, "".join(s), css)


# ---------------------------------------------------------------- stack as a bill of materials
STACK = [("Languages", [("python", "Python"), ("typescript", "TypeScript"), ("javascript", "JavaScript"),
                        ("openjdk", "Java"), ("c", "C"), ("cplusplus", "C++"), ("r", "R")]),
         ("Frontend", [("react", "React"), ("nextdotjs", "Next.js"), ("tailwindcss", "Tailwind"), ("vite", "Vite"),
                       ("html5", "HTML"), ("css3", "CSS"), ("threedotjs", "Three.js")]),
         ("Backend", [("nodedotjs", "Node.js"), ("express", "Express"), ("fastapi", "FastAPI"), ("mysql", "MySQL")]),
         ("AI / ML", [("pytorch", "PyTorch"), ("tensorflow", "TensorFlow"), ("scikitlearn", "scikit-learn"),
                      ("opencv", "OpenCV")]),
         ("Tools", [("git", "Git"), ("github", "GitHub"), ("linux", "Linux"), ("vercel", "Vercel"), ("arduino", "Arduino")])]


def stack(paths):
    n = sum(len(items) for _, items in STACK)
    rowh = 108
    H = 70 + len(STACK) * rowh + 30
    b = [board(W, H, f"BOM · {n} PARTS · {len(STACK)} GROUPS", "STACK")]
    k = 0
    for gi, (group, items) in enumerate(STACK):
        cy = 70 + gi * rowh
        mid = cy + 38
        last = 196 + (len(items) - 1) * 86 + 70
        b.append(trace([(170, mid), (last + 10, mid)], gi * .7))
        b.append(f'<rect x="44" y="{mid - 16}" width="126" height="32" rx="3" fill="{MASK}" stroke="{SILK}" stroke-width="1.5"/>'
                 f'<text x="107" y="{mid + 6}" text-anchor="middle" class="bs" font-size="19" font-weight="800" letter-spacing="2">{esc(group.upper())}</text>')
        for i, (slug, label) in enumerate(items):
            k += 1
            x = 196 + i * 86
            d = f"{.1 + k * .03:.2f}s"
            b.append(chip(x, cy + 14, 70, 48, f"U{k}", pins=5, cls="up", style=f"animation-delay:{d}"))
            b.append(f'<g class="up" style="animation-delay:{d}">'
                     f'<svg x="{x + 22}" y="{cy + 25}" width="26" height="26" viewBox="0 0 24 24"><path d="{paths[slug]}" fill="{SILK}"/></svg>'
                     f'<text x="{x + 35}" y="{cy + 90}" text-anchor="middle" font-size="12">{esc(label)}</text></g>')
            # chip power-on LED that lights in sequence across the whole BOM
            b.append(f'<circle cx="{x + 62}" cy="{cy + 22}" r="2.5" fill="{GOLD_HI}" class="pon" style="animation-delay:{1 + k * .12:.2f}s"/>')
    css = f".pon{{opacity:.15;animation:pon {n * .12 + 2:.2f}s ease-in-out infinite}}@keyframes pon{{0%,100%{{opacity:.15}}5%{{opacity:1}}14%{{opacity:.15}}}}"
    return svg(W, H, "".join(b), css)


# ---------------------------------------------------------------- activity board
def days(n):
    return f"{n} day" if n == 1 else f"{n} days"


def activity(d):
    H = 520
    b = [board(W, H, "ACTIVITY · LAST 12 MONTHS", f"SYNCED {d['updated'].upper()}")]

    # test points with readouts
    tps = [("CONTRIBUTIONS", f'{d["total"]:,}'), ("CURRENT STREAK", days(d["current"])),
           ("LONGEST STREAK", days(d["longest"])), ("BUSIEST DAY", d["busiest"]), ("PUBLIC REPOS", str(d["repos"]))]
    for i, (k, v) in enumerate(tps):
        x = 48 + i * 152
        b.append(f'<g class="up" style="animation-delay:{i * .08:.2f}s">'
                 f'<circle cx="{x + 6}" cy="66" r="6" fill="{BG}" stroke="{GOLD}" stroke-width="3"/>'
                 f'<text x="{x + 20}" y="70" font-size="10" letter-spacing="1.5" class="dim">TP{i + 1} {k}</text>'
                 f'<text x="{x}" y="104" class="bs" font-size="30" font-weight="800" letter-spacing="1">{esc(v)}</text></g>')
    b.append(f'<rect x="44" y="124" width="{W - 88}" height="1" fill="{EDGE}"/>')

    # contribution LED matrix with a multiplex scan column
    x0, y0, step, cell = 48, 172, 14, 11
    nz = sorted(c for _, c in d["days"] if c)
    q = [nz[int(len(nz) * f)] for f in (.25, .5, .75)] if nz else [1, 2, 3]

    def level(c):
        return 0 if c == 0 else 1 + sum(c > v for v in q)

    b.append(f'<text x="{x0}" y="148" font-size="10" letter-spacing="1.5" class="dim">D1–D{len(d["days"])} · CONTRIBUTION MATRIX</text>')
    last_month = None
    for wi, week in enumerate(d["weeks"]):
        m = week[0][0][5:7]
        if m != last_month and wi < len(d["weeks"]) - 2:
            if last_month is not None or week[0][0][8:] <= "07":
                b.append(f'<text x="{x0 + wi * step:.1f}" y="{y0 - 8}" font-size="10" class="dim">{dt.date(2000, int(m), 1).strftime("%b").upper()}</text>')
            last_month = m
        b.append(f'<g class="on" style="animation-delay:{.2 + wi * .016:.3f}s">')
        for date, count, wd in week:
            b.append(f'<rect x="{x0 + wi * step:.1f}" y="{y0 + wd * step:.1f}" width="{cell}" height="{cell}" rx="1.5" fill="{LED[level(count)]}">'
                     f'<title>{count} contributions on {date}</title></rect>')
        b.append('</g>')
    span = (len(d["weeks"]) - 1) * step
    b.append(f'<rect x="{x0 - 2}" y="{y0 - 2}" width="{cell + 4}" height="{7 * step + 2:.1f}" rx="2" fill="none" stroke="{GOLD_HI}" '
             f'stroke-opacity=".6" class="scan"/>')
    tw, twd = len(d["weeks"]) - 1, d["weeks"][-1][-1][2]
    b.append(f'<circle cx="{x0 + tw * step + cell / 2:.1f}" cy="{y0 + twd * step + cell / 2:.1f}" r="8" fill="none" stroke="{GREEN}" stroke-width="1.5" class="blink"/>')
    ly = y0 + 7 * step + 18
    b.append(f'<text x="{x0}" y="{ly + 8:.0f}" font-size="10" class="dim">TODAY RINGED GREEN</text>')
    lx = W - 48 - 5 * 13 - 34
    b.append(f'<text x="{lx - 8}" y="{ly + 8:.0f}" text-anchor="end" font-size="10" class="dim">LESS</text>')
    for i, c in enumerate(LED):
        b.append(f'<rect x="{lx + i * 13}" y="{ly:.0f}" width="{cell}" height="{cell}" rx="1.5" fill="{c}"/>')
    b.append(f'<text x="{W - 48}" y="{ly + 8:.0f}" text-anchor="end" font-size="10" class="dim">MORE</text>')

    # language split as resistor colour bands
    ry = 356
    b.append(f'<text x="48" y="{ry - 16}" font-size="10" letter-spacing="1.5" class="dim">R1 · LANGUAGE SPLIT</text>')
    bx, bw = 80, 300
    b.append(f'<line x1="44" y1="{ry + 16}" x2="{bx}" y2="{ry + 16}" stroke="{GOLD}" stroke-width="3"/>'
             f'<line x1="{bx + bw}" y1="{ry + 16}" x2="{bx + bw + 36}" y2="{ry + 16}" stroke="{GOLD}" stroke-width="3"/>'
             f'<rect x="{bx}" y="{ry}" width="{bw}" height="32" rx="14" fill="#cdb894"/>'
             f'<clipPath id="res"><rect x="{bx}" y="{ry}" width="{bw}" height="32" rx="14"/></clipPath><g clip-path="url(#res)">')
    cx = bx
    for i, (name, pct) in enumerate(d["langs"]):
        sw = bw * pct
        b.append(f'<rect x="{cx:.1f}" y="{ry}" width="{max(sw - 3, 2):.1f}" height="32" fill="{BANDS[i]}" class="grow" style="animation-delay:{.4 + i * .12:.2f}s"/>')
        cx += sw
    b.append('</g>')
    for i, (name, pct) in enumerate(d["langs"]):
        col, row = i % 2, i // 2
        x, y = 48 + col * 180, ry + 62 + row * 24
        b.append(f'<rect x="{x}" y="{y - 10}" width="18" height="10" rx="2" fill="{BANDS[i]}"/>'
                 f'<text x="{x + 26}" y="{y}" font-size="13">{esc(name)} <tspan class="dim">{pct * 100:.0f}%</tspan></text>')

    # weekly rhythm as LED bar-graph meters
    mx, mbase, segs = 470, 486, 10
    b.append(f'<text x="{mx}" y="{ry - 16}" font-size="10" letter-spacing="1.5" class="dim">VU · WEEKLY RHYTHM</text>')
    avgs, peak = d["weekday"], max(d["weekday"]) or 1
    for i, (name, v) in enumerate(zip(["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"], avgs)):
        x = mx + i * 46
        lit = max(1, round(segs * v / peak))
        hot = v == peak
        for s in range(segs):
            y = mbase - 22 - s * 11
            b.append(f'<rect x="{x}" y="{y}" width="30" height="8" rx="1.5" fill="{LED_OFF}"/>')
            if s < lit:
                c = GOLD_HI if hot and s >= segs - 3 else GOLD if hot or s >= lit - 1 else "#8a6a1e"
                b.append(f'<rect x="{x}" y="{y}" width="30" height="8" rx="1.5" fill="{c}" class="on" '
                         f'style="animation-delay:{.6 + i * .05 + s * .06:.2f}s"/>')
        b.append(f'<text x="{x + 15}" y="{mbase}" text-anchor="middle" font-size="10" class="{"gold" if hot else "dim"}">{name}</text>')

    b.append(f'<text x="48" y="{H - 16}" font-size="10" letter-spacing="1.5" class="dim">SOURCE: GITHUB GRAPHQL API · REFRESHED DAILY</text>')
    css = (f".grow{{animation:grow 1.1s {EASE} both;transform-box:fill-box;transform-origin:left}}@keyframes grow{{from{{transform:scaleX(0)}}}}"
           f".scan{{animation:scan 7s cubic-bezier(.45,0,.55,1) 1.2s infinite alternate}}@keyframes scan{{to{{transform:translateX({span:.1f}px)}}}}")
    return svg(W, H, "".join(b), css)


# ---------------------------------------------------------------- data
QUERY = """query($login:String!){user(login:$login){
  contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}}
  repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){totalCount
    nodes{languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""


def fetch(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "profile-render", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def load():
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    res = json.loads(fetch("https://api.github.com/graphql", body, {"Authorization": f"bearer {os.environ['GH_TOKEN']}"}))
    if "errors" in res:
        raise SystemExit(res["errors"])
    u = res["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    weeks = [[(x["date"], x["contributionCount"], x["weekday"]) for x in w["contributionDays"]] for w in cal["weeks"]]
    days_ = [(dd, c) for w in weeks for dd, c, _ in w]

    longest = run = 0
    for _, c in days_:
        run = run + 1 if c else 0
        longest = max(longest, run)
    tail = days_[:-1] if days_ and days_[-1][1] == 0 else days_  # today may not have activity yet
    current = 0
    for _, c in reversed(tail):
        if not c:
            break
        current += 1

    sums, cnts = [0] * 7, [0] * 7
    for w in weeks:
        for _, c, wd in w:
            i = (wd - 1) % 7  # GitHub weekday 0=Sun -> Mon-first
            sums[i] += c
            cnts[i] += 1
    weekday = [s / n if n else 0 for s, n in zip(sums, cnts)]
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    # ponytail: notebooks' embedded outputs dwarf real code by bytes, so they're excluded from the language split
    sizes = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            if e["node"]["name"] != "Jupyter Notebook":
                sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    total = sum(sizes.values()) or 1
    top = sorted(sizes.items(), key=lambda kv: -kv[1])
    langs = [(n, s / total) for n, s in top[:4]]
    rest = sum(s for _, s in top[4:]) / total
    if rest:
        langs.append(("Other", rest))

    return dict(total=cal["totalContributions"], current=current, longest=longest, repos=u["repositories"]["totalCount"],
                weeks=weeks, days=days_, weekday=weekday, busiest=names[weekday.index(max(weekday))], langs=langs,
                updated=dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y"))


def icon_paths():
    out = {}
    for _, items in STACK:
        for slug, _ in items:
            raw = fetch(SIMPLE_ICONS.format(slug)).decode()
            out[slug] = re.search(r'<path d="([^"]+)"', raw).group(1)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    data, paths = load(), icon_paths()
    files = {"board.svg": hero(sum(len(i) for _, i in STACK)), "stack.svg": stack(paths), "activity.svg": activity(data),
             "btn-portfolio.svg": button("J1", "PORTFOLIO", primary=True),
             "btn-linkedin.svg": button("J2", "LINKEDIN"), "btn-email.svg": button("J3", "EMAIL")}
    for fn, content in files.items():
        with open(os.path.join(OUT, fn), "w", encoding="utf-8") as f:
            f.write(content)
    print(f"rendered {len(files)} boards, {data['total']} contributions")


if __name__ == "__main__":
    main()
