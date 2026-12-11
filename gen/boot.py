"""Render the profile README as a gruvbox dmesg boot log. Writes SVG to stdout.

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

BG, FG, GRAY, YELLOW, AQUA, PURPLE, GREEN, ORANGE = (
    "#282828", "#ebdbb2", "#928374", "#fabd2f", "#8ec07c", "#d3869b", "#b8bb26", "#fe8019")
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"

W, PAD = 980, 20
AV_SIZE, AV_LH = 6.5, 7.8          # avatar font size / line height
LOG_X, LOG_SIZE, LOG_LH = 440, 12, 17
MSG_MAX = 58                      # chars after the timestamp before truncation


def fetch(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-boot-log", **(headers or {})})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read()


def repos(n=6):
    hdr = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        hdr["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    data = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?sort=pushed&per_page=30", hdr))
    keep = [r for r in data if not r["fork"] and not r["archived"] and r["name"] != USER]
    return [(r["name"], (r["description"] or "").strip()) for r in keep[:n]]


def posts(n=3):
    items = [(email.utils.parsedate_to_datetime(it.findtext("pubDate")).date(), it.findtext("title").strip())
             for it in ET.fromstring(fetch(RSS)).iter("item")]
    items.sort(reverse=True)  # the feed isn't in date order
    return [(title, date.isoformat()) for date, title in items[:n]]


def safe(fn):
    try:
        return fn()
    except Exception as e:  # a dead feed must never break the weekly run
        print(f"warn: {fn.__name__}: {e}", file=sys.stderr)
        return []


def build_lines(today, repo_list, post_list):
    """Each line is (subsystem, message, subsystem color). subsystem None = plain line."""
    L = [
        (None, f"Linux version filippo-{today:%Y.%m} (rdfilippo@cuneo) #1 SMP", FG),
        (None, "Command line: root=/dev/polito ro quiet splash=gruvbox", FG),
        ("DMI", "Elemento Cloud/SWE, BIOS PoliTO cybersecurity", AQUA),
        ("kvm", "nested virtualization enabled", AQUA),
        ("ebpf", "JIT enabled, probes attached", AQUA),
    ]
    L += [(name, desc or "loaded", YELLOW) for name, desc in repo_list]
    if post_list:
        L.append(("journal", "mounted fferrando.cc/posts", PURPLE))
        L += [("journal", f"{title} ({date})", PURPLE) for title, date in post_list]
    L += [
        ("kart0", "2-stroke engine tuned, ready on the grid", ORANGE),
        ("snd-guitar", "jazz fusion -> prog rock, amp warm", ORANGE),
        ("systemd[1]", "Reached target Hireable.", GREEN),
    ]
    return L


def trunc(s, n):
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def render(lines, avatar_chars, avatar_cols):
    e = html.escape
    rows = len(avatar_chars)
    log_rows = len(lines) + 2  # blank + login prompt
    h = PAD * 2 + max(rows * AV_LH, log_rows * LOG_LH)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" '
        f'font-family="{e(FONT)}" xml:space="preserve">',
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
        spans = []
        for col, grp in itertools.groupby(zip(chars, cols), key=lambda t: t[1]):
            txt = "".join(c for c, _ in grp)
            spans.append(f'<tspan fill="#{col}">{e(txt)}</tspan>')
        out.append(f'<text class="l" style="animation-delay:{y * 0.02:.2f}s" '
                   f'x="{PAD}" y="{PAD + (y + 1) * AV_LH}">{"".join(spans)}</text>')
    out.append("</g>")

    start = rows * 0.02 + 0.3
    out.append(f'<g font-size="{LOG_SIZE}">')
    y = PAD + LOG_LH
    for i, (sub, msg, color) in enumerate(lines):
        ts = f"[{i * 0.173:9.6f}] "
        body = f"{sub}: {msg}" if sub else msg
        body = trunc(body, MSG_MAX)
        head, _, rest = body.partition(": ") if sub else ("", "", body)
        sub_span = f'<tspan fill="{color}">{e(head)}: </tspan>' if sub else ""
        out.append(f'<text class="l" style="animation-delay:{start + i * 0.22:.2f}s" x="{LOG_X}" y="{y}">'
                   f'<tspan fill="{GRAY}">{e(ts)}</tspan>{sub_span}<tspan fill="{FG}">{e(rest)}</tspan></text>')
        y += LOG_LH
    y += LOG_LH
    out.append(f'<text class="l" style="animation-delay:{start + len(lines) * 0.22 + 0.4:.2f}s" x="{LOG_X}" y="{y}">'
               f'<tspan fill="{GREEN}">fferrando.cc login: </tspan><tspan class="c" fill="{FG}">█</tspan></text>')
    out.append("</g></svg>")
    return "\n".join(out)


def load_avatar():
    chars = (HERE / "avatar.txt").read_text().splitlines()
    cols = [l.split() for l in (HERE / "avatar.col").read_text().splitlines()]
    return chars, cols


if __name__ == "__main__":
    lines = build_lines(datetime.date.today(), safe(repos), safe(posts))
    sys.stdout.write(render(lines, *load_avatar()))
