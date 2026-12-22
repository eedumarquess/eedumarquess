"""Draws the README corkboard: every piece is a standalone animated SVG.

  python mural/mural.py            redraws everything
  python mural/mural.py activity   redraws only the contribution graph (what the Action runs)

Needs `pip install fonttools`. The graph needs GITHUB_TOKEN. All copy is in the functions below.
Text becomes outlines, because GitHub does not load fonts for images.
"""
import json
import os
import random
import sys
import urllib.request
from datetime import date
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

USER = "eedumarquess"
HERE = Path(__file__).parent

INK, NIGHT, PAPER, GOLD = "#1b1226", "#231a3a", "#f8efd6", "#ffd166"
RED, GREEN, CORK, WOOD, LILAC = "#c92f45", "#7bd389", "#b9875a", "#8a5a33", "#c9b8ff"
MIAU, PIXEL = "#8a6440", "#8b909e"
FRAME = 14

# ---------------------------------------------------------------- text

FONTS = {k: TTFont(HERE / "fonts" / f) for k, f in {"px": "Jersey15-Regular.ttf", "hand": "PatrickHand-Regular.ttf"}.items()}


def width(s, size, font="px"):
    f = FONTS[font]
    cmap, hmtx = f.getBestCmap(), f["hmtx"]
    return sum(hmtx[cmap[ord(c)]][0] for c in s) * size / f["head"].unitsPerEm


def text(s, x, y, size, fill=INK, font="px", anchor="start"):
    f = FONTS[font]
    glyphs, cmap, hmtx = f.getGlyphSet(), f.getBestCmap(), f["hmtx"]
    k = size / f["head"].unitsPerEm
    x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * width(s, size, font)
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
    for c in s:
        g = cmap[ord(c)]
        glyphs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += hmtx[g][0] * k
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def lines(rows, x, y, size, step, **kw):
    return "".join(text(r, x, y + i * step, size, **kw) for i, r in enumerate(rows))


# ---------------------------------------------------------------- pixel art (sprites from board-personal-project)

SIT = [
    ".kk......kk.....", ".kpk....kpk.....", ".kaakkkkaak.....", ".kaaawwaaak.....", ".kaeawwaeak.....",
    ".kawwnnwwak.....", "..kwwwwwwk......", "..kawwwwak..kk..", ".kaawwwwaak.kak.", ".kaawwwwaak.kak.",
    ".kawwaawwakkaak.", ".kwwkkkkwwkaak..", "..kk....kk.kk...",
]
SIT_TAIL = SIT[:7] + ["..kawwwwak...kk.", ".kaawwwwaak..kak", ".kaawwwwaak..kak", ".kawwaawwakkkaak", ".kwwkkkkwwkaaak.", "..kk....kk.kkk.."]
BODY = [
    "................", "................", "..........k...k.", ".kk......kpk.kpk", "kaak.....kaakaak", ".kak.....kaeaeak",
    "..kak....kaawnwk", "..kakkkkkkkwwwk.", "...kaaaaaaaakk..", "...kaawwwwaak...", "...kakkkkkkak...",
]
WALK = [BODY + ["..kwk.kk..kwk...", "..kk.......kk..."], BODY + ["....kwk..kwk....", "....kk...kk....."]]
SLEEP = ["................"] * 5 + [
    ".kk...kk........", ".kpkkkpk........", ".kaaaaakkkkkk...", "kaaaaaaakaaaaak.", "kakkakkakaaaaaak",
    "kawwnwwakaaaaaak", ".kwwwwkkkkkkaaak", "..kkkkkkkkkkkkk.",
]


def happy(m):
    return m[:4] + [".kakkwwkkak....."] + m[5:]


LICK = [
    happy(SIT)[:5] + [".kawwnnkaak.....", "..kwwwwpkaak....", "..kawwwkaak.kk.."] + SIT[8:],
    happy(SIT)[:5] + [".kawwnnwwak.....", "..kwwwpkkkk.....", "..kawwkaakk.kk.."] + SIT[8:],
]


def phones(m):
    return [m[0], ".kpkhhhhkpk.....", m[2], "hkaaawwaaakh....", "hkaeawwaeakh...."] + m[5:]


DANCE = [phones(SIT), phones(SIT_TAIL)]
PAW = ["..##.##..", "..##.##..", "##.....##", "##.###.##", "..#####..", ".#######.", ".#######.", "..##.##.."]
NOTES = [["..##.", "..#.#", "..#..", "###..", "###.."], [".#####", ".#...#", ".#...#", "##..##", "##..##"]]
ARROW = ["....#..", "....##.", "#######", "....##.", "....#.."]


def pixels(grid, pal, size=4):
    """One path per colour, joining neighbours on the same row."""
    out = []
    for key, color in pal.items():
        d = ""
        for y, row in enumerate(grid):
            x = 0
            while x < len(row):
                n = x
                while n < len(row) and row[n] == key:
                    n += 1
                if n > x:
                    d += f"M{x} {y}h{n - x}v1h{x - n}z"
                x = n + 1 if n == x else n
        if d:
            out.append(f'<path fill="{color}" d="{d}"/>')
    return f'<g transform="scale({size})" shape-rendering="crispEdges">{"".join(out)}</g>'


def cat(frames, coat, speed=0.5):
    pal = {"k": INK, "a": coat, "w": "#fff", "e": "#8ccf3f", "n": "#ef8fa0", "p": "#f4b4bd", "h": RED}
    if len(frames) == 1:
        return pixels(frames[0], pal)
    return "".join(f'<g class="f{i}" style="animation-duration:{speed}s">{pixels(f, pal)}</g>' for i, f in enumerate(frames))


def at(x, y, body, cls="", rot=0, css=""):
    r = f" rotate({rot})" if rot else ""
    inner = f'<g class="{cls}" style="{css}">{body}</g>' if cls else body
    return f'<g transform="translate({x} {y}){r}">{inner}</g>'


# ---------------------------------------------------------------- board pieces


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" {extra}/>'


def box(x, y, w, h, fill, b=4, shadow=True):
    """Pixel frame with notched corners, like the board's cards."""
    s = rect(x + 9, y + 11, w, h, INK, 'opacity=".32"') if shadow else ""
    return s + rect(x - b, y, w + 2 * b, h, INK) + rect(x, y - b, w, h + 2 * b, INK) + rect(x, y, w, h, fill)


def pin(x, y, color=RED):
    return rect(x - 6, y + 10, 16, 5, INK, 'opacity=".3"') + rect(x + 10, y - 4, 4, 19, INK, 'opacity=".3"') + box(x - 6, y - 6, 12, 12, color, shadow=False) + rect(x - 6, y - 6, 4, 4, "#fff", 'opacity=".4"')


def tape(x, y):
    return f'<g transform="translate({x} {y}) rotate(-3)">{rect(-43, -12, 86, 24, "#fff0c8", "opacity=" + chr(34) + ".75" + chr(34))}</g>'


def cork():
    rnd = random.Random(7)
    dots = {}
    for i in range(620):
        color = rnd.choice(["#a8764b", "#c4956a", "#ad7b50", "#94623c", "#d2a87b"][: 3 if i % 9 else 5])
        x, y, w = rnd.randrange(64) * 2, rnd.randrange(64) * 2, 4 if rnd.random() > 0.7 else 2
        dots[color] = dots.get(color, "") + f"M{x} {y}h{w}v2h-{w}z"
    return "".join(f'<path fill="{c}" d="{d}"/>' for c, d in dots.items())


def frame(w, h, sides):
    out = ""
    for side in sides:
        out += {
            "t": rect(0, 0, w, FRAME, WOOD) + rect(0, FRAME, w, 4, INK) + rect(0, FRAME + 4, w, 7, INK, 'opacity=".18"') + rect(0, 3, w, 3, "#a87040"),
            "b": rect(0, h - FRAME, w, FRAME, WOOD) + rect(0, h - FRAME - 4, w, 4, INK) + rect(0, h - 6, w, 3, "#6e4526"),
            "l": rect(0, 0, FRAME, h, WOOD) + rect(FRAME, FRAME if "t" in sides else 0, 4, h - (FRAME if "t" in sides else 0) - (FRAME if "b" in sides else 0), INK),
            "r": rect(w - FRAME, 0, FRAME, h, WOOD) + rect(w - FRAME - 4, FRAME if "t" in sides else 0, 4, h - (FRAME if "t" in sides else 0) - (FRAME if "b" in sides else 0), INK),
        }[side]
    return out


CSS = """
.f0,.f1{animation:f0 .5s step-end infinite}.f1{opacity:0;animation-name:f1}
@keyframes f0{0%{opacity:1}50%{opacity:0}}
@keyframes f1{0%{opacity:0}50%{opacity:1}}
.z{opacity:0;animation:z 3s linear infinite}
@keyframes z{0%{opacity:0;transform:translate(0,0)}25%{opacity:1}100%{opacity:0;transform:translate(14px,-34px)}}
"""


def save(name, w, h, label, body, sides="", css="", origin=(0, 0)):
    """`origin` is where the piece sits on the board, so the cork grain lines up across pieces."""
    ox, oy = -origin[0] % 128, -origin[1] % 128
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">'
        f"<style>{CSS}{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>"
        f'<defs><pattern id="c" width="128" height="128" patternUnits="userSpaceOnUse" patternTransform="translate({ox} {oy})">{cork()}</pattern></defs>'
        f'{rect(0, 0, w, h, CORK)}{rect(0, 0, w, h, "url(#c)")}{body}{frame(w, h, sides)}</svg>'
    )
    (HERE / f"{name}.svg").write_text(svg.replace("\n", ""), encoding="utf-8")
    print(f"{name}.svg  {len(svg) // 1024} KB")


def zzz(x, y):
    return "".join(at(x + i * 5, y - i * 3, text(c, 0, 0, 22 + i * 4, PAPER), "z", css=f"animation-delay:{i}s") for i, c in enumerate("zzZ"))


# ---------------------------------------------------------------- the pieces


def hero():
    px, py, pw, ph = 56, 118, 440, 176
    phrases = ["backend engineer, São Paulo", "queues, retries, no drama", "robots do the paperwork"]
    n, secs = len(phrases), 4
    typed = ""
    css = f"@keyframes p{{0%{{opacity:1}}{100 / n:.2f}%,100%{{opacity:0}}}}.p{{animation:p {n * secs}s step-end infinite}}@keyframes b{{50%{{opacity:0}}}}.b{{animation:b 1s step-end infinite}}"
    for i, s in enumerate(phrases):
        # a night-coloured lid slides off, one character at a time
        wd = width(s, 32)
        css += f".l{i}{{animation:l{i} {secs}s steps({len(s)}) infinite}}@keyframes l{i}{{0%{{transform:none}}35%,100%{{transform:translateX({wd:.0f}px)}}}}"
        lid = f'<g class="l{i}">{rect(wd if i == 0 else 0, -28, 400, 38, NIGHT)}<g class="b">{rect(wd + 4 if i == 0 else 4, -20, 12, 22, GREEN)}</g></g>'
        # static state (reduced motion): the first phrase, fully typed
        if i == 0:
            css += f"@media (prefers-reduced-motion:no-preference){{.s0{{transform:translateX(-{wd:.0f}px)}}}}"
            lid = f'<g class="s0">{lid}</g>'
        typed += at(px + 24, py + 142, f'<svg x="0" y="-30" width="400" height="44" viewBox="0 -30 400 44">{text(s, 0, 0, 32, PAPER)}{lid}</svg>', "p", css=f"opacity:{int(i == 0)};animation-delay:{i * secs - (n * secs if i else 0)}s")

    plate = box(px, py, pw, ph, NIGHT) + rect(px, py, pw, 34, "#34285a") + rect(px, py + 34, pw, 4, INK)
    plate += "".join(rect(px + 14 + i * 20, py + 11, 12, 12, c) for i, c in enumerate([RED, GOLD, GREEN]))
    plate += text("~/edu", px + pw - 14, py + 25, 24, LILAC, anchor="end") + text("Eduardo Marques", px + 22, py + 100, 62, GOLD) + typed

    # Miau: walks right, sits and talks, walks back, sits
    css += (
        "@keyframes w{0%,8%{transform:translateX(0)}40%,60%{transform:translateX(360px)}92%,100%{transform:translateX(0)}}.w{animation:w 20s linear infinite}"
        "@keyframes t{0%,49.9%{transform:none}50%,100%{transform:translateX(64px) scaleX(-1)}}.t{animation:t 20s step-end infinite}"
        "@keyframes go{0%{opacity:0}8%{opacity:1}40%{opacity:0}60%{opacity:1}92%{opacity:0}}.go{opacity:0;animation:go 20s step-end infinite}"
        "@keyframes st{0%{opacity:1}8%{opacity:0}40%{opacity:1}60%{opacity:0}92%{opacity:1}}.st{animation:st 20s step-end infinite}"
        "@keyframes sy{0%{opacity:0}42%{opacity:1}58%{opacity:0}}.sy{opacity:0;animation:sy 20s step-end infinite}"
    )
    miau = f'<g class="w"><g class="t"><g class="go">{cat(WALK, MIAU, .36)}</g><g class="st">{cat([SIT, SIT_TAIL], MIAU, 1.2)}</g></g></g>'
    say = box(238, 40, 166, 42, "#fff", shadow=False) + rect(408, 58, 8, 8, INK) + text("meow = retry", 321, 70, 28, anchor="middle")
    body = plate + f'<g class="sy">{say}</g>' + at(px + 6, py - 55, miau)

    note = box(0, 0, 214, 132, "#ffe48a") + tape(107, -3) + text("within arm's reach:", 14, 36, 23, RED, "hand")
    note += lines(["TypeScript, Python, Go", "Postgres, Redis", "RabbitMQ, Docker"], 14, 64, 23, 27, font="hand")
    body += at(566, 58, note, rot=2.5)

    body += box(560, 254, 214, 44, PAPER) + pin(574, 254) + text("do not wake up", 680, 285, 29, anchor="middle")
    body += at(640, 199, cat([SLEEP], PIXEL)) + zzz(704, 222)
    save("hero", 840, 330, "Eduardo Marques, backend engineer in Sao Paulo", body, "tlr", css)


def card(name, x, y, title, head, head_ink, paper, copy, stack, extra="", side="l", css="", hand=False, rot=0, origin=(0, 0)):
    w, h = 344, 208
    font = "hand" if hand else "px"
    c = box(0, 0, w, h, paper)
    if head:
        c += rect(0, 0, w, 44, head) + rect(0, 44, w, 4, INK)
    c += text(title, 16, 34, min(34, 34 * 278 / width(title, 34, font)), head_ink, font)
    c += pixels_at(ARROW, w - 34, 16, head_ink, 3)
    size = 27 if not hand else 25
    assert all(width(s, size, font) <= w - 28 for s in copy), f"{name}: line too long for the card"
    c += lines(copy, 16, 80, size, 29, font=font)
    c += rect(16, h - 38, w - 32, 2, INK, 'opacity=".2"') + text(stack, 16, h - 13, 22, "#5d4a3a", font)
    c += extra + (tape(w / 2, -3) if hand else pin(w / 2, -6))
    save(name, 420, 290, f"{title}: {' '.join(copy)}", at(x, y, c, rot=rot), side, css, origin)


def pixels_at(grid, x, y, color, size):
    return at(x, y, pixels(grid, {"#": color}, size))


def projects():
    dance = at(250, -56, cat(DANCE, PIXEL, .7)) + "".join(
        at(314 + i * 6, -30, pixels(NOTES[i], {"#": INK}, 3), "z", css=f"animation-delay:{i * 1.5}s") for i in range(2))
    card("board", 46, 66, "board-personal-project", NIGHT, GOLD, PAPER,
         ["My own corkboard. Every move", "is an event, so I can undo it.", "Includes MCP for AI agents!"],
         "Go · React · SQLite · MCP", dance, "l", rot=-.8, origin=(0, 330))

    css = "@keyframes k{0%,30%{opacity:0;transform:scale(2.4)}36%,94%{opacity:1;transform:none}100%{opacity:0;transform:none}}.k{animation:k 6s ease-in infinite}"
    stamp = at(254, 176, f'<rect x="-74" y="-20" width="148" height="40" fill="none" stroke="{RED}" stroke-width="4"/>' + text("APPROVED", 0, 12, 38, RED, anchor="middle"), "k", rot=-9)
    card("freeflow", 30, 66, "freeflow-agent", RED, "#fff", PAPER,
         ["A coding agent on a leash:", "it needs my OK three times", "before a change is done."],
         "Python · LangGraph", stamp, "r", css, rot=1, origin=(420, 330))

    css = "@keyframes d{0%{opacity:0}20%,100%{opacity:1}}" + "".join(
        f"@keyframes d{i}{{0%{{opacity:0}}{(i + 1) * 20}%{{opacity:1}}95%{{opacity:0}}}}.d{i}{{animation:d{i} 6s step-end infinite}}" for i in range(3))
    checks = ""
    for i, s in enumerate(["upload", "queue", "parsed"]):
        x = 18 + i * 110
        checks += box(x, 130, 18, 18, "#fff", 3, False) + f'<g class="d{i}">{rect(x, 130, 18, 18, GREEN)}{pixels_at(PAW, x + 2, 132, INK, 1.6)}</g>' + text(s, x + 28, 147, 25)
    card("parser", 46, 62, "document-parser", GREEN, INK, "#fff",
         ["Reads medical forms so nobody", "has to type them again."],
         "TypeScript · RabbitMQ · MongoDB", checks, "l", css, rot=.8, origin=(0, 620))

    css = "@keyframes q{0%{opacity:1}25%{opacity:0}}" + "".join(f".q{i}{{opacity:{int(i == 3)};animation:q 8s step-end infinite;animation-delay:{i * 2 - 8 if i else 0}s}}" for i in range(4))
    chat = "".join(f'<g class="q{i}">{text(s, 16, 150, 25, c, "hand")}</g>' for i, (s, c) in enumerate(
        [("writer: here's the draft", INK), ("reviewer: nope", RED), ("writer: ok, take two", INK), ("reviewer: fine. ship it", "#2f7d45")]))
    card("engine", 30, 62, "ai-content-engine", None, INK, "#ffe48a",
         ["One agent writes, another one", "complains. 100% on my machine."],
         "NestJS · Python · RAG · Ollama", chat, "r", css, True, -1, origin=(420, 620))


def calendar():
    query = "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionLevel}}}}}}"
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": {"u": USER}}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "readme-mural"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        sys.exit(f"GitHub API: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def activity():
    cal = calendar()
    step, x0, top, secs = 14, 49, 78, 26
    gx, gy = x0, top + 46
    colors = {"FIRST_QUARTILE": "#8fcf9a", "SECOND_QUARTILE": "#4fae68", "THIRD_QUARTILE": "#2f7d45", "FOURTH_QUARTILE": "#1b4d2c"}
    grid, month = "", None
    # the cat crosses the whole board; each week hops when it goes by
    span = 840 + 64
    for i, week in enumerate(cal["weeks"]):
        days = week["contributionDays"]
        cells = ""
        for d in days:
            y = d["weekday"] * step
            if d["contributionLevel"] in colors:
                cells += f'<use href="#p" y="{y}" fill="{colors[d["contributionLevel"]]}"/>'
            else:
                cells += rect(4, y + 4, 4, 4, INK, 'opacity=".16"')
        x = gx + i * step
        delay = (x + 32) / span * secs - secs
        grid += at(x, gy, cells, "h", css=f"animation-delay:{delay:.2f}s")
        first = date.fromisoformat(days[0]["date"])
        if first.month != month and first.day <= 7 and i < len(cal["weeks"]) - 2:
            grid += text(first.strftime("%b").lower(), x, gy - 7, 18, "#7a6a58")
        month = first.month
    css = (f"@keyframes h{{0%{{transform:none}}1.2%{{transform:translateY(-7px)}}2.6%,100%{{transform:none}}}}.h{{animation:h {secs}s ease-out infinite}}"
           f"@keyframes x{{from{{transform:translateX(-440px)}}to{{transform:translateX(464px)}}}}.x{{animation:x {secs}s linear infinite}}")
    body = f'<defs><g id="p"><g transform="translate(.6 1) scale(1.2)"><path d="{paw_path()}"/></g></g></defs>'
    body += box(38, top, 764, 160, PAPER) + pin(54, top - 2) + pin(786, top - 2)
    body += text(f"{cal['totalContributions']} contributions this past year", 78, top + 23, 24) + text("one paw = one active day", 762, top + 23, 24, RED, anchor="end")
    body += grid + at(376, top - 55, cat(WALK, MIAU, .36), "x")
    save("activity", 840, 262, "Contribution graph: a paw for each active day", body, "lr", css, origin=(0, 910))


def paw_path():
    return "".join(f"M{x} {y}h1v1h-1z" for y, r in enumerate(PAW) for x, c in enumerate(r) if c == "#")


def buttons():
    for name, s, color, side, x, ox in [("portfolio", "see the portfolio", GREEN, "lb", 46, 0), ("linkedin", "say hi on LinkedIn", GOLD, "rb", 30, 420)]:
        body = box(x, 18, 344, 54, color) + text(s, x + 20, 55, 34) + pixels_at(ARROW, x + 304, 35, INK, 4)
        save(name, 420, 112, s, body, side, origin=(ox, 1172))


if __name__ == "__main__":
    if sys.argv[1:] != ["activity"]:
        hero()
        projects()
        buttons()
    activity()
