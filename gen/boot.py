"""Render the profile README: ASCII portrait + `kubectl get pods -A` over a gruvbox dmesg boot log,
plus a tmux/powerline-style status bar of link segments (the hrefs live in README.md).

usage: boot.py OUTDIR   -> OUTDIR/boot.svg, OUTDIR/links/<name>.svg

avatar.txt / avatar.col are a one-off ASCII conversion of the fferrando.cc portrait
(chars, and one 3-digit hex color per char). They are the fbcon "Tux" of this boot.
"""
import datetime
import email.utils
import html
import itertools
import json
import os
import pathlib
import sys
import urllib.request
import xml.etree.ElementTree as ET

USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "filippo-ferrando")
RSS = "https://fferrando.cc/rss.xml"
HERE = pathlib.Path(__file__).parent
# pods that aren't repos: (namespace, name, status, start date or None -> AGE <unknown>, like kubectl)
LIFE = [("work", "elemento-swe", "Running", datetime.date(2024, 2, 1)),
        ("uni", "polito-cybersec", "Running", datetime.date(2025, 9, 1)),
        ("uni", "unito-cs", "Completed", datetime.date(2022, 9, 1)),  # graduated July 2025
        ("garage", "kart-mechanic", "Running", datetime.date(2022, 9, 1)),
        ("garage", "guitar", "Running", datetime.date(2009, 1, 1))]
ACTIVE_DAYS = 90  # repos pushed within this window are Running, older ones Completed

BG, BG1, BG2, FG, GRAY = "#282828", "#3c3836", "#504945", "#ebdbb2", "#928374"
RED, GREEN, YELLOW, BLUE, PURPLE, AQUA, ORANGE = (
    "#fb4934", "#b8bb26", "#fabd2f", "#83a598", "#d3869b", "#8ec07c", "#fe8019")
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"
E = html.escape

W, PAD = 860, 24
AV_SIZE, AV_LH = 6, 7.2               # avatar: 100 cols * 3.6px = 360px
POD_X, POD_SIZE, POD_LH = 400, 13, 21
POD_COLS = (W - PAD - POD_X) * 10 // (POD_SIZE * 6)   # chars that fit beside the avatar
LOG_SIZE, LOG_LH = 14, 20
MSG_MAX = 82                          # chars after the timestamp before truncation

# status-bar segments, in README order: (file name, label, label color); first is the "mode" segment
LINKS = [("site", "fferrando.cc", BG), ("posts", "posts", PURPLE), ("rss", "rss", ORANGE),
         ("git", "git", AQUA), ("linkedin", "linkedin", BLUE), ("telegram", "telegram", BLUE),
         ("work", "work", GREEN), ("personal", "personal", RED)]


def fetch(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-boot-log", **(headers or {})})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read()


def github():
    hdr = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        hdr["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    data = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?sort=pushed&per_page=100", hdr))
    own = [r for r in data if not r["fork"] and not r["archived"] and r["name"] != USER]
    day = lambda ts: datetime.date.fromisoformat(ts[:10])
    return {
        "recent": [(r["name"], (r["description"] or "").strip()) for r in own][:6],
        "pods": [(r["name"], day(r["created_at"]), day(r["pushed_at"])) for r in own],
    }


def posts():
    items = [(email.utils.parsedate_to_datetime(it.findtext("pubDate")).date(), it.findtext("title").strip())
             for it in ET.fromstring(fetch(RSS)).iter("item")]
    items.sort(reverse=True)  # the feed isn't in date order
    return {"recent": [(t, d.isoformat()) for d, t in items[:3]], "first": items[-1][0]}


def safe(fn):
    try:
        return fn()
    except Exception as e:  # a dead feed must never break the weekly run
        print(f"warn: {fn.__name__}: {e}", file=sys.stderr)
        return {}


def age(today, since):
    """kubectl-style AGE: 45d, 2y118d."""
    if since is None:
        return "<unknown>"
    d = (today - since).days
    return f"{d}d" if d < 365 else f"{d // 365}y{d % 365}d"


def build_pods(today, gh, blog):
    """Rows of (namespace, name, status, age); a header row is added by render."""
    rows = [(ns, name, st, age(today, since)) for ns, name, st, since in LIFE[:3]]
    if blog:
        rows.append(("blog", "fferrando-cc", "Running", age(today, blog["first"])))
    for name, created, pushed in gh.get("pods", [])[:5]:  # 5 most recently pushed
        up = (today - pushed).days <= ACTIVE_DAYS
        rows.append(("dev", name, "Running" if up else "Completed", age(today, created)))
    rows += [(ns, name, st, age(today, since)) for ns, name, st, since in LIFE[3:]]
    return rows


def build_lines(today, gh, blog):
    """Each line is (subsystem, message, subsystem color). subsystem None = plain line."""
    L = [
        (None, f"Linux version filippo-{today:%Y.%m} (rdfilippo@cuneo) #1 SMP PREEMPT_DYNAMIC", FG),
        (None, "Command line: root=/dev/polito ro quiet splash=gruvbox", FG),
        ("DMI", "Elemento Cloud/SWE, BIOS PoliTO cybersecurity", AQUA),
        ("kvm", "nested virtualization enabled", AQUA),
        ("ebpf", "JIT enabled, probes attached", AQUA),
    ]
    L += [(name, desc or "loaded", YELLOW) for name, desc in gh.get("recent", [])]
    if blog.get("recent"):
        L.append(("journal", "mounted fferrando.cc/posts", PURPLE))
        L += [("journal", f"{title} ({date})", PURPLE) for title, date in blog["recent"]]
    L += [
        ("kart0", "2-stroke engine tuned, ready on the grid", ORANGE),
        ("snd-guitar", "jazz fusion -> prog rock, amp warm", ORANGE),
        ("systemd[1]", "Started elemento.service - SWE @ Elemento Cloud.", GREEN),
    ]
    return L


def trunc(s, n):
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def text(x, y, delay, spans, tail=""):
    bold = ' font-weight="bold"'
    inner = "".join(f'<tspan fill="{c}"{bold if b else ""}>{E(t)}</tspan>' for t, c, b in spans)
    return f'<text class="l" style="animation-delay:{delay:.2f}s" x="{x}" y="{y}">{inner}{tail}</text>'


def render(pods, lines, avatar_chars, avatar_cols):
    rows = len(avatar_chars)
    top_h = rows * AV_LH
    log_y0 = round(PAD + top_h + 40)
    h = round(log_y0 + (len(lines) + 1) * LOG_LH + PAD)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" '
        f'font-family="{E(FONT)}" xml:space="preserve">',
        "<style>"
        ".l{opacity:0;animation:s .01s forwards}"
        "@keyframes s{to{opacity:1}}"
        ".c{animation:b 1s step-end infinite}"
        "@keyframes b{50%{opacity:0}}"
        "</style>",
        f'<rect width="{W}" height="{h}" rx="10" fill="{BG}"/>',
    ]

    # fbcon logo: the avatar paints row by row, fast
    out.append(f'<g font-size="{AV_SIZE}">')
    for y, (chars, cols) in enumerate(zip(avatar_chars, avatar_cols)):
        spans = [("".join(c for c, _ in grp), "#" + col, False)
                 for col, grp in itertools.groupby(zip(chars, cols), key=lambda t: t[1])]
        out.append(text(PAD, round(PAD + (y + 1) * AV_LH, 1), y * 0.02, spans))
    out.append("</g>")

    # kubectl get pods -A, vertically centred next to the avatar
    t = rows * 0.02
    table = [("NAMESPACE", "NAME", "STATUS", "AGE")] + pods
    widths = [max(len(r[i]) for r in table) + 2 for i in range(4)]
    widths[1] = max(8, widths[1] - max(0, sum(widths) - 2 - POD_COLS))  # squeeze NAME if too wide
    y = round(PAD + (top_h - (len(table) + 1) * POD_LH) / 2 + POD_LH)
    out.append(f'<g font-size="{POD_SIZE}">')
    out.append(text(POD_X, y, t, [("$ ", GREEN, True), ("kubectl get pods -A", FG, False)]))
    status_color = {"Running": GREEN, "Completed": GRAY, "STATUS": GRAY}
    for i, row in enumerate(table):
        y += POD_LH
        cells = [c if len(c) < w - 1 else c[: w - 2] + "…" for c, w in zip(row, widths)]
        cells = [c.ljust(w) for c, w in zip(cells, widths)]
        hdr = i == 0
        out.append(text(POD_X, y, t + 0.5 + 0.04 * i, [
            (cells[0], GRAY if hdr else AQUA, hdr), (cells[1], GRAY if hdr else FG, hdr),
            (cells[2], status_color[row[2]], hdr), (cells[3].rstrip(), GRAY, hdr)]))
    t += 0.5 + 0.04 * len(table)
    out.append("</g>")

    # dmesg, full width under the splash
    start = t + 0.4
    out.append(f'<line x1="{PAD}" x2="{W - PAD}" y1="{log_y0 - 26}" y2="{log_y0 - 26}" stroke="{BG2}"/>')
    out.append(f'<g font-size="{LOG_SIZE}">')
    y = log_y0
    for i, (sub, msg, color) in enumerate(lines):
        ts = (f"[{i * 0.173:9.6f}] ", GRAY, False)
        if sub:
            body = trunc(f"{sub}: {msg}", MSG_MAX)[len(sub) + 2:]
            spans = [ts, (f"{sub}: ", color, False), (body, FG, False)]
        else:
            spans = [ts, (trunc(msg, MSG_MAX), FG, False)]
        out.append(text(PAD, y, start + i * 0.18, spans))
        y += LOG_LH
    out.append(text(PAD, y, start + len(lines) * 0.18 + 0.4, [("fferrando.cc login: ", GREEN, False)],
                    tail=f'<tspan class="c" fill="{FG}">█</tspan>'))
    out.append("</g></svg>")
    return "\n".join(out)


def chips():
    """One SVG per link: a powerline segment whose arrow is drawn over the next segment's bg."""
    size, hgt, pad, arrow = 14, 30, 12, 14
    bgs = [YELLOW] + [BG2 if i % 2 else BG1 for i in range(len(LINKS) - 1)]
    out = {}
    for i, (name, label, color) in enumerate(LINKS):
        body = round(len(label) * size * 0.6 + 2 * pad)
        nxt = bgs[i + 1] if i + 1 < len(LINKS) else None
        w = body + arrow
        bold = ' font-weight="bold"' if i == 0 else ""
        out[name] = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{hgt}" viewBox="0 0 {w} {hgt}" '
            f'font-family="{E(FONT)}">'
            + (f'<rect x="{body}" width="{arrow}" height="{hgt}" fill="{nxt}"/>' if nxt else "")
            + f'<rect width="{body}" height="{hgt}" fill="{bgs[i]}"/>'
            f'<polygon points="{body},0 {w},{hgt // 2} {body},{hgt}" fill="{bgs[i]}"/>'
            f'<text x="{body / 2}" y="{hgt / 2}" dominant-baseline="central" text-anchor="middle" '
            f'font-size="{size}" fill="{color}"{bold}>{E(label)}</text></svg>')
    return out


def load_avatar():
    chars = (HERE / "avatar.txt").read_text().splitlines()
    cols = [l.split() for l in (HERE / "avatar.col").read_text().splitlines()]
    return chars, cols


if __name__ == "__main__":
    outdir = pathlib.Path(sys.argv[1])
    (outdir / "links").mkdir(parents=True, exist_ok=True)
    today, gh, blog = datetime.date.today(), safe(github), safe(posts)
    (outdir / "boot.svg").write_text(render(build_pods(today, gh, blog), build_lines(today, gh, blog), *load_avatar()))
    for name, svg in chips().items():
        (outdir / "links" / f"{name}.svg").write_text(svg)
