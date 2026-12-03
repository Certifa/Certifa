"""Render the profile README's animated SVGs in the certifa.net theme.

python gen.py   -> assets/*.svg
Needs a token for live GitHub numbers: GITHUB_TOKEN env (the Action) or `gh auth token` (local).
Everything that isn't live data (writeups, projects, certs) is in the lists below: edit and rerun.
"""
import datetime as dt
import hashlib
import json
import math
import os
import subprocess
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape as esc

USER = "Certifa"
OUT = Path(__file__).parent / "assets"

# certifa.net :root
BG, PANEL, CARD, LINE = "#0a0a0a", "#111111", "#181818", "#222222"
TEXT, MUTED, DIM, ACCENT = "#f5f5f5", "#a3a3a3", "#848484", "#5b8cff"
DIFF = {"EASY": "#4ade80", "MEDIUM": "#fbbf24", "HARD": "#f87171", "INSANE": "#c084fc"}
SANS = "Geist,Inter,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "'Geist Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
W = 900


PROJECTS = [  # slug, owner/repo, kicker, title, description, tags, terminal lines (text, colour)
    ("aegis", "Certifa/Aegis", "01 · Shipped at a hackathon", "Aegis",
     "Policy and provenance gateway between an AI agent and its tools. Signed, hash-chained log.",
     "PYTHON · ED25519 · ORION GLOBAL 2026",
     [("read_file(\"/secrets/db.env\")", TEXT), ("#142  DENY   read_file", DIFF["HARD"]),
      ("make_payment(eur=40)", TEXT), ("#143  ALLOW  make_payment", DIFF["EASY"]),
      ("prev 00000000 > 604c2719, signed", ACCENT)]),
    ("netgrade", "Certifa/netgrade", "02 · Shipped at a hackathon", "Netgrade",
     "Passive security scan of a domain, scored and explained in plain language.",
     "PYTHON · PASSIVE RECON",
     [("$ netgrade example.com", TEXT), ("tls 1.3 ............ ok", DIFF["EASY"]),
      ("hsts ............... missing", DIFF["HARD"]), ("spf / dmarc ........ partial", DIFF["MEDIUM"]),
      ("grade  B", ACCENT)]),
    ("nmapfullscan", "Certifa/nmapfullscan", "03 · My own workflow", "nmapfullscan",
     "Sweep every TCP port, then only spend fingerprinting time on the ports that actually answered.",
     "PYTHON · NMAP",
     [("$ nmapfullscan 127.0.0.1", TEXT), ("step 1 / quick TCP sweep", DIM), ("53/tcp open  domain", DIFF["EASY"]),
      ("step 2 / service scan", DIM), ("53/tcp open  dnsmasq 2.90", DIFF["EASY"])]),
    ("shellforge", "Certifa/ShellForge", "04 · My own workflow", "ShellForge",
     "Reverse shell payloads for a given IP and port. Offline, so there is nothing to search through mid-box.",
     "PYTHON · OFFLINE",
     [("$ shellforge 10.10.14.7 4444", TEXT), ("[bash]   bash -i >& /dev/tcp/…", MUTED),
      ("[python] python3 -c 'import socket…", MUTED), ("[nc]     rm /tmp/f;mkfifo /tmp/f…", MUTED),
      ("copied to clipboard", ACCENT)]),
    ("htb-tracker", "Certifa/htb-tracker", "05 · My own workflow", "htb-tracker",
     "A checklist that keeps the methodology in order and attaches notes to each step.",
     "JAVASCRIPT · METHODOLOGY",
     [("[x] full TCP + UDP top 100", DIFF["EASY"]), ("[x] vhost + directory fuzzing", DIFF["EASY"]),
      ("[x] foothold, notes attached", DIFF["EASY"]), ("[ ] privesc", DIM), ("3 / 4  ███████████░░░", ACCENT)]),
    ("htb-writeups", "Certifa/htb-writeups", "06 · Writeups", "htb-writeups",
     "HackTheBox machines, written up from first port to root. Full versions on certifa.net.",
     "MERMAID · HACKTHEBOX",
     [("Pirate      HARD    Windows", DIFF["HARD"]), ("DarkZero    HARD    Windows", DIFF["HARD"]),
      ("Gavel       MEDIUM  Linux", DIFF["MEDIUM"]), ("Kobold      EASY    Linux", DIFF["EASY"]),
      ("+5 more on certifa.net/writeups", ACCENT)]),
]





# ---------- helpers ----------

def svg(name, h, body, css="", label=""):
    doc = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="{esc(label)}">
<style>
text{{font-family:{SANS}}}
.mono{{font-family:{MONO}}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation-duration:1ms!important;animation-delay:0s!important;animation-iteration-count:1!important}}}}
</style>
<rect width="{W}" height="{h}" fill="{BG}"/>
{body}
</svg>'''
    (OUT / f"{name}.svg").write_text(doc, encoding="utf8", newline="\n")


def crosses(h, inset=28, marks=True):
    """The thin frame lines with + marks at the corners, as on every certifa.net section."""
    x0, x1 = inset, W - inset
    p = f'<g stroke="{LINE}" stroke-width="1"><line x1="{x0}" y1="0" x2="{x0}" y2="{h}"/><line x1="{x1}" y1="0" x2="{x1}" y2="{h}"/></g>'
    for x in (x0, x1) if marks else ():
        for y in (inset, h - inset):
            p += f'<path d="M{x - 6} {y}h12M{x} {y - 6}v12" stroke="#3a3a3a"/>'
    return p


def kicker(x, y, label, icon="M-3 -1h6M-3 2h6"):
    return (f'<rect x="{x}" y="{y - 13}" width="18" height="18" rx="5" fill="#13203d"/>'
            f'<path d="{icon}" transform="translate({x + 9} {y - 4})" stroke="{ACCENT}" stroke-width="1.4" fill="none" stroke-linecap="round"/>'
            f'<text x="{x + 26}" y="{y}" font-size="12.5" fill="{DIM}">{esc(label)}</text>')


def wrap(s, n):
    lines, cur = [], ""
    for w in s.split():
        if len(cur) + len(w) + 1 > n and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + [cur]


# 5x7 dot-matrix glyphs, for the project marquee and the footer wordmark
G = {
    "A": ".###.|#...#|#...#|#####|#...#|#...#|#...#", "B": "####.|#...#|#...#|####.|#...#|#...#|####.",
    "C": ".####|#....|#....|#....|#....|#....|.####", "D": "####.|#...#|#...#|#...#|#...#|#...#|####.",
    "E": "#####|#....|#....|####.|#....|#....|#####", "F": "#####|#....|#....|####.|#....|#....|#....",
    "G": ".####|#....|#....|#.###|#...#|#...#|.###.", "H": "#...#|#...#|#...#|#####|#...#|#...#|#...#",
    "I": "#####|..#..|..#..|..#..|..#..|..#..|#####", "K": "#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#",
    "L": "#....|#....|#....|#....|#....|#....|#####", "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#",
    "N": "#...#|##..#|#.#.#|#..##|#...#|#...#|#...#", "O": ".###.|#...#|#...#|#...#|#...#|#...#|.###.",
    "P": "####.|#...#|#...#|####.|#....|#....|#....", "R": "####.|#...#|#...#|####.|#.#..|#..#.|#...#",
    "S": ".####|#....|#....|.###.|....#|....#|####.", "T": "#####|..#..|..#..|..#..|..#..|..#..|..#..",
    "U": "#...#|#...#|#...#|#...#|#...#|#...#|.###.", "W": "#...#|#...#|#...#|#.#.#|#.#.#|##.##|#...#", "-": ".....|.....|.....|#####|.....|.....|.....",
    " ": ".....|.....|.....|.....|.....|.....|.....", "·": ".....|.....|.....|..#..|.....|.....|.....",
    "c": ".....|.....|.####|#....|#....|#....|.####", "e": ".....|.....|.###.|#...#|#####|#....|.####",
    "r": ".....|.....|#.###|##...|#....|#....|#....", "t": "..#..|..#..|#####|..#..|..#..|..#..|...##",
    "i": "..#..|.....|.##..|..#..|..#..|..#..|.###.", "f": "...##|..#..|#####|..#..|..#..|..#..|..#..",
    "a": ".....|.....|.###.|....#|.####|#...#|.####",
}


def dots(text, x, y, px, sub, gap=1):
    """Path of round-capped zero-length segments: one dot per sub-cell of each lit glyph pixel.
    Returns (path d, total width)."""
    d, cx, step = [], x, px / sub
    for ch in text:
        for r, row in enumerate(G[ch].split("|")):
            for c, on in enumerate(row):
                if on == "#":
                    for i in range(sub):
                        for j in range(sub):
                            d.append(f"M{cx + c * px + (j + .5) * step:.1f} {y + r * px + (i + .5) * step:.1f}h0")
        cx += (5 + gap) * px
    return "".join(d), cx - x


# ---------- live data ----------

def token():
    return os.environ.get("GITHUB_TOKEN") or subprocess.run(
        ["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()


def gql(q, **v):
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": q, "variables": v}).encode(),
                                 {"Authorization": f"bearer {token()}", "Content-Type": "application/json"})
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]


def fetch():
    u = gql('''query($l:String!){user(login:$l){followers{totalCount}
      repositories(ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,first:100){totalCount
        nodes{stargazerCount languages(first:10){edges{size node{name}}}}}
      contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{contributionCount date}}}}}}''',
              l=USER)["user"]
    repos = u["repositories"]["nodes"]
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    longest = cur = 0
    for d in days:
        cur = cur + 1 if d["contributionCount"] else 0
        longest = max(longest, cur)
    current = 0
    for d in reversed(days[:-1] if days and not days[-1]["contributionCount"] else days):  # today may still be empty
        if not d["contributionCount"]:
            break
        current += 1
    extra = {}
    for _, full, *_ in PROJECTS:
        o, n = full.split("/")
        r = gql('query($o:String!,$n:String!){repository(owner:$o,name:$n){stargazerCount primaryLanguage{name}}}',
                o=o, n=n)["repository"]
        extra[full] = r
    return dict(repos=u["repositories"]["totalCount"], stars=sum(r["stargazerCount"] for r in repos),
                followers=u["followers"]["totalCount"], total=cal["totalContributions"],
                weeks=cal["weeks"], langs=sorted(langs.items(), key=lambda kv: -kv[1]),
                longest=longest, current=current, extra=extra)


# ---------- sections ----------

def ascii_frames(cols, rows, n):
    """Port of the certifa.net hero: a bust rising out of hills, mist drifting through."""
    ramp = " .'`^,:;Il!i><~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
    fr = lambda v: v - math.floor(v)
    hs = lambda x, y: fr(math.sin(x * 127.1 + y * 311.7) * 43758.5453)
    sm = lambda t: t * t * (3 - 2 * t)

    def noise(x, y):
        xi, yi = math.floor(x), math.floor(y)
        xf, yf = sm(x - xi), sm(y - yi)
        a, b, c, d = hs(xi, yi), hs(xi + 1, yi), hs(xi, yi + 1), hs(xi + 1, yi + 1)
        return a + (b - a) * xf + (c - a) * yf + (a - b - c + d) * xf * yf

    fbm = lambda x, y: noise(x, y) * .6 + noise(x * 2.1, y * 2.1) * .3 + noise(x * 4.3, y * 4.3) * .1
    ar = (cols * 6) / (rows * 9)
    out = []
    for k in range(n):
        t = 14 * (1 - math.cos(2 * math.pi * k / n))  # ping-pong, so the loop has no jump
        lines = []
        for y in range(rows):
            v, line = y / rows, ""
            for x in range(cols):
                u = x / cols
                ua, b = u * ar, 0
                for r in range(3):
                    if v > 0.58 + r * 0.08 + (fbm(u * (2 + r), r * 3.7) - 0.5) * 0.22:
                        b = 0.7 * (0.55 - r * 0.12) * (0.75 + 0.5 * (fbm(x * 0.09, y * 0.18 + r) - 0.5))
                cx = 0.5 * ar
                if (((ua - cx) / 0.1) ** 2 + ((v - 0.30) / 0.17) ** 2 < 1 or ((ua - cx) / 0.32) ** 2 + ((v - 0.84) / 0.3) ** 2 < 1
                        or (abs(ua - cx) < 0.055 and 0.42 < v < 0.58)):
                    b = max(0.12, min(0.85, (0.6 + (cx - ua) * 1.6) * (0.7 + 0.5 * (fbm(x * 0.12, y * 0.12) - 0.5))))
                b += max(0, fbm(u * 3 - t * 0.04, v * 5 + t * 0.012) - 0.5) * 0.5 * sm(min(1, max(0, (v - 0.35) * 2)))
                b *= 0.94 + 0.06 * hs(x + k, y)
                line += ramp[min(len(ramp) - 1, int(max(0, b) * (len(ramp) - 1)))]
            lines.append(line)
        out.append(lines)
    return out


def hero():
    H, COLS, ROWS, N, STEP = 340, 140, 33, 16, 0.16
    frames = ascii_frames(COLS, ROWS, N)
    ox = (W - COLS * 6) / 2
    body = [crosses(H)]
    body.append('<g opacity=".55">')
    for k, lines in enumerate(frames):
        body.append(f'<g class="f" style="animation-delay:{k * STEP:.2f}s">')
        for i, l in enumerate(lines):
            body.append(f'<text class="mono a" x="{ox}" y="{40 + (i + 1) * 9}" textLength="{COLS * 6}" '
                        f'lengthAdjust="spacingAndGlyphs" xml:space="preserve">{esc(l)}</text>')
        body.append('</g>')
    body.append('</g>')
    body.append(f'''<defs><radialGradient id="v" cx=".5" cy=".42" r=".5"><stop offset="0" stop-color="{BG}" stop-opacity=".82"/>
<stop offset=".7" stop-color="{BG}" stop-opacity=".35"/><stop offset="1" stop-color="{BG}" stop-opacity="0"/></radialGradient>
<linearGradient id="hd" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#d4d4d4"/><stop offset="1" stop-color="#6b6b6b"/></linearGradient></defs>
<ellipse cx="450" cy="190" rx="400" ry="160" fill="url(#v)"/>
<g class="in" style="animation-delay:.1s">
<rect x="337" y="62" width="226" height="26" rx="13" fill="{PANEL}" stroke="{LINE}"/>
<rect x="341" y="66" width="40" height="18" rx="9" fill="{ACCENT}"/>
<text x="361" y="79" font-size="11" font-weight="600" fill="#fff" text-anchor="middle">New</text>
<text x="472" y="80" font-size="12" fill="{TEXT}" text-anchor="middle">CPTS earned, November 2026</text></g>
<g class="in" style="animation-delay:.3s"><text x="450" y="160" font-size="60" font-weight="700" letter-spacing="-2" fill="url(#hd)" text-anchor="middle">Break systems.</text></g>
<g class="in" style="animation-delay:.5s"><text x="450" y="226" font-size="60" font-weight="700" letter-spacing="-2" fill="{TEXT}" text-anchor="middle">Document truth.</text></g>''')
    words = ["Active Directory", "Linux", "web"]
    for i, w in enumerate(words):
        body.append(f'<text class="rot" style="animation-delay:{i * 3}s" x="450" y="272" font-size="17" fill="{MUTED}" text-anchor="middle">'
                    f'I break <tspan fill="{TEXT}" font-weight="600">{w}</tspan> targets on HackTheBox, then write down exactly how.</text>')
    body.append(f'''<text x="450" y="296" font-size="17" fill="{MUTED}" text-anchor="middle" class="in" style="animation-delay:.7s">Looking for my first red-team seat.</text>''')
    css = f'''.a{{font-size:10px;fill:#8a8a8a;white-space:pre}}
.f{{opacity:0;animation:fr {N * STEP:.2f}s steps(1) infinite}}
@keyframes fr{{0%{{opacity:1}}{100 / N:.3f}%{{opacity:0}}100%{{opacity:0}}}}
.in{{opacity:0;animation:in .9s cubic-bezier(.2,.8,.2,1) forwards}}
@keyframes in{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
.rot{{opacity:0;animation:rot 9s infinite}}
@keyframes rot{{0%{{opacity:0}}4%,30%{{opacity:1}}34%,100%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.f:first-child,.rot{{opacity:1!important}}.rot~.rot{{opacity:0!important}}}}'''
    svg("hero", H, "\n".join(body), css, "Certifa. Break systems. Document truth.")



def stats(d):
    H = 470
    body = [crosses(H), f'<text class="mono" x="70" y="62" font-size="12" fill="{DIM}">certifa / github</text>',
            f'<text x="70" y="104" font-size="34" font-weight="700" letter-spacing="-1" fill="{TEXT}">Built in public.</text>',
            f'<text x="70" y="130" font-size="14.5" fill="{MUTED}">Live from the GitHub API, refreshed every day.</text>']
    tiles = [("Repositories", d["repos"]), ("Stars", d["stars"]), ("Contributions", d["total"]), ("Followers", d["followers"])]
    tw = (W - 140 - 3 * 12) / 4
    css = [f".roll{{animation-duration:1.8s;animation-timing-function:cubic-bezier(.16,1,.3,1);animation-fill-mode:both}}"]
    for n in range(10):
        css.append(f"@keyframes r{n}{{from{{transform:translateY(0)}}to{{transform:translateY({-(n + 10) * 40}px)}}}}")
    for i, (label, val) in enumerate(tiles):
        x = 70 + i * (tw + 12)
        body.append(f'<rect x="{x}" y="156" width="{tw:.1f}" height="92" rx="12" fill="{PANEL}" stroke="{LINE}"/>'
                    f'<text x="{x + 16}" y="180" font-size="12" fill="{DIM}">{label}</text>'
                    f'<clipPath id="c{i}"><rect x="{x + 14}" y="194" width="{tw - 20:.1f}" height="44"/></clipPath>')
        body.append(f'<g clip-path="url(#c{i})">')
        for j, ch in enumerate(str(val)):
            col = "".join(f'<text class="mono" x="{x + 16 + j * 22}" y="{230 + r * 40}" font-size="34" font-weight="600" fill="{TEXT}">{r % 10}</text>' for r in range(20))
            body.append(f'<g class="roll" style="animation-name:r{ch};animation-delay:{.2 + i * .12 + j * .08:.2f}s">{col}</g>')
        body.append('</g>')
    # heatmap
    weeks = d["weeks"][-53:]
    mx = max([c["contributionCount"] for w in weeks for c in w["contributionDays"]] + [1])
    shades = ["#161616", "#1d2b4f", "#2c4a94", "#4371df", ACCENT]
    gx, gy, cs, gap = 70, 286, 11, 3.2
    body.append(f'<text x="70" y="276" font-size="12" fill="{DIM}">{d["total"]} contributions in the last year</text>'
                f'<text x="{W - 70}" y="276" font-size="12" fill="{DIM}" text-anchor="end">streak {d["current"]} day{"" if d["current"] == 1 else "s"} · best {d["longest"]}</text>')
    for wi, w in enumerate(weeks):
        for c in w["contributionDays"]:
            dow = dt.date.fromisoformat(c["date"]).isoweekday() % 7
            n = c["contributionCount"]
            lvl = 0 if n == 0 else min(4, 1 + int(3 * n / mx + .5))
            body.append(f'<rect class="cell" style="animation-delay:{.6 + wi * .025:.3f}s" x="{gx + wi * (cs + gap):.1f}" '
                        f'y="{gy + dow * (cs + gap):.1f}" width="{cs}" height="{cs}" rx="2.5" fill="{shades[lvl]}"/>')
    css.append(".cell{opacity:0;animation:cell .5s ease-out forwards}@keyframes cell{from{opacity:0}to{opacity:1}}")
    # languages
    top = d["langs"][:5]
    total = sum(s for _, s in d["langs"]) or 1
    other = total - sum(s for _, s in top)
    segs = top + ([("Other", other)] if other > 0 else [])
    pal = [ACCENT, "#8fb0ff", "#d4d4d4", "#848484", "#525252", "#2e2e2e"]
    bx, by, bw = 70, 400, W - 140
    body.append(f'<text x="70" y="390" font-size="12" fill="{DIM}">Languages</text>'
                f'<clipPath id="lb"><rect class="bar" x="{bx}" y="{by}" width="{bw}" height="8" rx="4"/></clipPath><g clip-path="url(#lb)">')
    cx = bx
    for i, (n, s) in enumerate(segs):
        w = bw * s / total
        body.append(f'<rect x="{cx:.1f}" y="{by}" width="{w + .5:.1f}" height="8" fill="{pal[i]}"/>')
        cx += w
    body.append('</g>')
    lx = bx
    for i, (n, s) in enumerate(segs):
        label = f"{n} {100 * s / total:.0f}%"
        body.append(f'<circle cx="{lx + 4}" cy="{by + 30}" r="4" fill="{pal[i]}"/><text x="{lx + 13}" y="{by + 34}" font-size="12.5" fill="{MUTED}">{esc(label)}</text>')
        lx += 22 + len(label) * 7.2
    css.append(f".bar{{animation:bar 1.4s cubic-bezier(.16,1,.3,1) 1s both}}@keyframes bar{{from{{width:0}}to{{width:{bw}px}}}}")
    svg("stats", H, "\n".join(body), "\n".join(css), f"{d['repos']} repositories, {d['stars']} stars, {d['total']} contributions, {d['followers']} followers")



def marquee():
    H = 150
    text = "AEGIS · NETGRADE · NMAPFULLSCAN · SHELLFORGE · HTB-TRACKER · HTB-WRITEUPS · "
    d1, wd = dots(text, 0, 0, 6, 2)
    body = [f'<text class="mono" x="70" y="40" font-size="12" fill="{DIM}">certifa / projects</text>',
            f'<defs><linearGradient id="fade"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".12" stop-color="#fff"/>'
            f'<stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<mask id="m"><rect x="20" y="0" width="{W - 40}" height="{H}" fill="url(#fade)"/></mask>'
            f'<path id="row" d="{d1}" stroke="#bdbdbd" stroke-width="1.7" stroke-linecap="round"/></defs>',
            f'<g mask="url(#m)"><g transform="translate(0 66)"><g class="mq"><use href="#row"/><use href="#row" x="{wd:.0f}"/></g></g></g>']
    css = f".mq{{animation:mq 40s linear infinite}}@keyframes mq{{to{{transform:translateX(-{wd:.0f}px)}}}}"
    svg("projects", H, "\n".join(body), css, "Projects: Aegis, Netgrade, htb-tracker, nmapfullscan, ShellForge")


def project_cards(d):
    CW, CH = 450, 340
    global W
    keep = W
    W = CW
    for slug, full, kick, title, desc, tags, term in PROJECTS:
        info = d["extra"].get(full) or {}
        stars = info.get("stargazerCount", 0)
        body = [kicker(24, 40, kick, "M0 -4l3.5 1.5v2.5c0 2-1.5 3.3-3.5 4c-2-.7-3.5-2-3.5-4v-2.5z"),
                f'<text x="24" y="86" font-size="32" font-weight="700" letter-spacing="-1" fill="{TEXT}">{esc(title)}</text>',
                f'<text x="{CW - 24}" y="84" font-size="13" fill="{DIM}" text-anchor="end">★ {stars}</text>']
        dl = wrap(desc, 56)[:3]
        for i, l in enumerate(dl):
            body.append(f'<text x="24" y="{114 + i * 19}" font-size="13.5" fill="{MUTED}">{esc(l)}</text>')
        ty = 114 + len(dl) * 19 + 8
        body.append(f'<rect x="24" y="{ty}" width="{CW - 48}" height="118" rx="10" fill="{PANEL}" stroke="{LINE}"/>'
                    f'<circle cx="38" cy="{ty + 14}" r="3.5" fill="#333"/><circle cx="50" cy="{ty + 14}" r="3.5" fill="#333"/><circle cx="62" cy="{ty + 14}" r="3.5" fill="#333"/>')
        n, period = len(term), 9.0
        css = []
        for i, (line, col) in enumerate(term):
            a = 4 + i * 11
            css.append(f"@keyframes L{i}{{0%,{a}%{{opacity:0;transform:translateX(-4px)}}{a + 3}%,92%{{opacity:1;transform:none}}100%{{opacity:0}}}}")
            body.append(f'<text class="mono" style="animation:L{i} {period}s infinite" x="38" y="{ty + 40 + i * 17}" font-size="11.5" fill="{col}" xml:space="preserve">{esc(line)}</text>')
        body.append(f'<text class="mono" x="24" y="{CH - 24}" font-size="10.5" letter-spacing=".6" fill="{DIM}">{esc(tags)}</text>'
                    f'<text class="mono" x="{CW - 24}" y="{CH - 24}" font-size="10.5" fill="{DIM}" text-anchor="end">{esc(full)}</text>')
        svg(f"card-{slug}", CH, "\n".join(body), "\n".join(css), f"{title}: {desc}")
    W = keep




def footer():
    """Contact block, split in three images so each part can link somewhere:
    the address (mailto), the button band (one image per button) and the wordmark."""
    H = 180
    mail = "mike@certifa.net"
    body = [crosses(H, marks=False), kicker(392, 52, "Get in touch", "M-3.5 -2.5h7v5h-7zM-3.5 -2.5l3.5 2.5l3.5 -2.5"),
            f'<clipPath id="tm"><rect class="tm" x="{450 - 165}" y="72" width="0" height="56"/></clipPath>',
            f'<text clip-path="url(#tm)" x="450" y="114" font-size="42" font-weight="700" letter-spacing="-1.5" fill="{TEXT}" text-anchor="middle">{mail}</text>',
            f'<rect class="caret" x="{450 - 165}" y="82" width="2.5" height="40" fill="{ACCENT}"/>',
            f'<line x1="{450 - 165}" y1="128" x2="{450 + 165}" y2="128" stroke="{LINE}"/>',
            f'<text x="450" y="160" font-size="14" fill="{MUTED}" text-anchor="middle">CTF teams, internship leads, or feedback on a writeup. Mail reaches me fastest.</text>']
    n = len(mail)
    css = (f".tm{{animation:tm 8s steps({n}) infinite}}@keyframes tm{{0%{{width:0}}35%,85%{{width:330px}}100%{{width:330px}}}}"
           f".caret{{animation:cm 8s steps({n}) infinite,bk 1s steps(1) infinite}}@keyframes cm{{0%{{transform:translateX(0)}}35%,100%{{transform:translateX(332px)}}}}"
           "@keyframes bk{50%{opacity:0}}")
    svg("contact", H, "\n".join(body), css, f"Get in touch: {mail}")

    H = 230
    d1, wd = dots("certifa", 0, 0, 17, 3, gap=1)
    sx = (W - wd + 22) / 2
    body = [f'<line x1="0" y1="0.5" x2="{W}" y2="0.5" stroke="{LINE}"/>',
            f'<defs><mask id="wm"><path d="{d1}" transform="translate({sx:.1f} 30)" stroke="#fff" stroke-width="2.8" stroke-linecap="round"/></mask>'
            f'<linearGradient id="sh" x1="0" x2="1"><stop offset="0" stop-color="#6b6b6b"/><stop offset=".45" stop-color="#6b6b6b"/>'
            f'<stop offset=".5" stop-color="#f5f5f5"/><stop offset=".55" stop-color="#6b6b6b"/><stop offset="1" stop-color="#6b6b6b"/></linearGradient></defs>',
            f'<g mask="url(#wm)"><rect class="sh" x="-{W}" y="4" width="{W * 3}" height="180" fill="url(#sh)"/></g>',
            f'<text x="70" y="{H - 18}" font-size="12" fill="{DIM}">Offensive security, Utrecht</text>',
            f'<text x="{W - 70}" y="{H - 18}" font-size="12" fill="{DIM}" text-anchor="end">{dt.date.today().year} Certifa</text>']
    css = f".sh{{animation:sh 5s ease-in-out infinite}}@keyframes sh{{0%{{transform:translateX(-{W * .6:.0f}px)}}100%{{transform:translateX({W * .6:.0f}px)}}}}"
    svg("wordmark", H, "\n".join(body), css, "certifa")


BUTTONS = [  # slug, label, href, icon path, icon style
    ("site", "certifa.net", "https://certifa.net",
     "M-6 0a6 6 0 1 0 12 0a6 6 0 1 0-12 0M-6 0h12M0 -6c-3 3-3 9 0 12c3-3 3-9 0-12", f'fill="none" stroke="{TEXT}" stroke-width="1.3"'),
    ("linkedin", "LinkedIn", "https://www.linkedin.com/in/mike-bliek-3b319a161",
     "M-6.5 -6.5h13v13h-13z", 'fill="#0a66c2" rx="2"'),
    ("hackthebox", "HackTheBox", "https://profile.hackthebox.com/profile/019c2f48-7b5d-73a8-b798-3ee811960672",
     "M0 -6.5l5.6 3.2v6.6l-5.6 3.2l-5.6-3.2v-6.6zM0 -6.5v13M-5.6 -3.3l5.6 3.2l5.6-3.2", 'fill="none" stroke="#9fef00" stroke-width="1.3"'),
]


def button_band():
    """The site's contact buttons, as a black band of tiles that sum to the full width.
    Returns [(file, href, width in px of 900)]."""
    H, gap = 64, 10
    tiles = []
    for slug, label, href, icon, style in BUTTONS:
        bw = 50 + len(label) * 8.2
        tw = bw + gap
        body = (f'<rect width="{tw:.1f}" height="{H}" fill="{BG}"/>'
                f'<rect x="{gap / 2}" y="6.5" width="{bw:.1f}" height="41" rx="8" fill="#171717" stroke="#262626"/>'
                f'<path d="{icon}" transform="translate({gap / 2 + 22} 27)" {style}/>'
                + ('<text x="{0}" y="31" font-size="8.5" font-weight="700" fill="#fff" text-anchor="middle">in</text>'.format(gap / 2 + 22) if slug == "linkedin" else "")
                + f'<text x="{gap / 2 + 38}" y="32" font-size="14" font-weight="600" fill="{TEXT}">{label}</text>')
        tiles.append((slug, href, tw, body))
    side = (W - sum(t[2] for t in tiles)) / 2
    out = []
    for name, xline, w in (("band-l", 28, side), ("band-r", side - 28, side)):
        doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.1f}" height="{H}" viewBox="0 0 {w:.1f} {H}">'
               f'<rect width="{w:.1f}" height="{H}" fill="{BG}"/><line x1="{xline}" y1="0" x2="{xline}" y2="{H}" stroke="{LINE}"/></svg>')
        (OUT / f"{name}.svg").write_text(doc, encoding="utf8", newline="\n")
    for slug, href, tw, body in tiles:
        doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{tw:.1f}" height="{H}" viewBox="0 0 {tw:.1f} {H}" role="img" aria-label="{slug}">'
               f'<style>text{{font-family:{SANS}}}</style>{body}</svg>')
        (OUT / f"btn-{slug}.svg").write_text(doc, encoding="utf8", newline="\n")
    return [("band-l", "https://certifa.net", side)] + [(f"btn-{s}", h, tw) for s, h, tw, _ in tiles] + [("band-r", "https://certifa.net", side)]


def readme(band):
    """Every image gets align="top": GitHub pads align=left/right ones, and plain inline
    images sit on the text baseline, which leaves a seam under each row."""
    def img(name, href, pct, alt):
        v = hashlib.sha1((OUT / f"{name}.svg").read_bytes()).hexdigest()[:8]  # new URL per content: busts GitHub's image cache
        tag = f'<img align="top" src="https://raw.githubusercontent.com/{USER}/{USER}/main/assets/{name}.svg?v={v}" width="{pct}%" alt="{esc(alt)}">'
        return f'<a href="{href}">{tag}</a>' if href else tag
    parts = [img("hero", "https://certifa.net", 100, "Certifa. Break systems. Document truth. CPTS earned, November 2026."),
             img("projects", "https://certifa.net/projects/", 100, "Projects")]
    parts += [img(f"card-{slug}", f"https://github.com/{full}", 50, f"{title}: {desc}")
              for slug, full, _, title, desc, *_ in PROJECTS]
    parts += [img("stats", f"https://github.com/{USER}?tab=repositories", 100, "GitHub stats, contribution calendar and languages"),
              img("contact", "mailto:mike@certifa.net", 100, "Get in touch: mike@certifa.net")]
    parts += [img(name, href, f"{100 * w / W:.4f}".rstrip("0"), name.replace("btn-", "")) for name, href, w in band]
    parts += [img("wordmark", "https://certifa.net", 100, "certifa")]
    (OUT.parent / "README.md").write_text(f'<div align="center">{"".join(parts)}</div>\n', encoding="utf8", newline="\n")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    data = fetch()
    hero(); stats(data); marquee(); project_cards(data); footer(); readme(button_band())
    for f in sorted(OUT.glob("*.svg")):
        assert f.read_text(encoding="utf8").startswith("<svg"), f
        print(f"{f.name:28} {f.stat().st_size // 1024:>4} KB")
