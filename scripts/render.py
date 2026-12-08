#!/usr/bin/env python3
"""
Renders the night's dispatch from the mined history:
  out/digest-YYYY-MM-DD.md   - the words (Slack / issue ready)
  out/card.html              - the gift, shareable in a browser
  out/latest.md, latest.html - stable paths for the automation to publish
"""

from __future__ import annotations

import html
import json
import os
import re
from datetime import date, datetime
from pathlib import Path

OUT = Path(os.environ.get("SWEEP_OUT", str(Path(__file__).resolve().parents[1])))
DATA = OUT / "data" / "history.json"
OUT_DIR = OUT / "out"

ORDINALS = ["zeroth", "first", "second", "third", "fourth", "fifth", "sixth",
            "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth"]


def ordn(n: int) -> str:
    if 1 <= n <= 12:
        return ORDINALS[n]
    return f"{n}th"


def num(n: int) -> str:
    return f"{n:,}"


def esc(s: str) -> str:
    return html.escape(str(s))


def nice(name: str) -> str:
    """A folder name, made presentable."""
    s = name.replace("_", " ").replace("-", " ").strip()
    s = re.sub(r"\s+", " ", s)
    return s.title() if s.islower() else s


def lang_of(exts: dict) -> str:
    for k in ("py", "ts", "tsx", "js", "go", "rs", "java", "kt", "rb", "swift", "c", "cpp"):
        if k in exts:
            return {"py": "Python", "ts": "TypeScript", "tsx": "TypeScript",
                    "js": "JavaScript", "go": "Go", "rs": "Rust",
                    "java": "Java", "kt": "Kotlin", "rb": "Ruby",
                    "swift": "Swift", "c": "C", "cpp": "C++"}[k]
    for k, v in exts.items():
        if k and k not in {"json", "md", "lock", "yml", "yaml", "txt", "npz", "npy", "png", "jpg"}:
            return k.upper()
    return "Mixed"


def ago(days: int) -> str:
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days} days ago"
    if days < 365:
        return f"{days // 30} months ago"
    return f"{days // 365} years ago"


# --------------------------------------------------------------------------
# narrative pieces
# --------------------------------------------------------------------------

def verse(top12: list[dict]) -> list[tuple[int, str, list[str]]]:
    """The Twelve Days of Your Code, built from the twelve projects you love most."""
    out = []
    running = 0
    for i, p in enumerate(top12, start=1):
        running += p["commits"]
        gifts = [f"{num(p['commits'])} commits from **{p['name']}**"]
        if i >= 4 and p.get("first"):
            gifts.append(f"first touched **{p['first']}**")
        if p.get("recent_30d"):
            n = p["recent_30d"]
            gifts.append(f"still warm ({n} commit{'s' if n != 1 else ''} this month)")
        out.append((i, ORDINALS[i - 1], gifts))
    return out


def headlines(g: dict, repos: list[dict]) -> list[tuple[str, str]]:
    out = []
    months = g.get("by_month", [])
    y2026 = sum(m["commits"] for m in months if m["month"].startswith("2026"))
    before = sum(m["commits"] for m in months if not m["month"].startswith("2026"))
    if y2026 > before:
        ratio = y2026 / max(before, 1)
        pct_more = round(100 * (y2026 - before) / max(before, 1))
        out.append((
            "You out-shipped your own history",
            f"{num(y2026)} commits in 2026 alone, against {num(before)} in every year before it. "
            f"That is {round(ratio, 1)}x your entire previous life in code, {pct_more}% more than it."))

    author, count = g.get("top_author", ["", 0])
    total = g.get("total_commits", 1)
    out.append((
        "You sign your work two ways",
        f"`{author}` owns {num(count)} commits ({round(100 * count / max(total, 1))}% of everything in the workshop), "
        f"and your second name covers the rest. Two identities, one workshop."))

    hour = g.get("peak_hour", {}).get("hour", 0)
    out.append((
        "Your golden hour",
        f"{hour:02d}:00 is when you commit most, with {num(g.get('peak_hour', {}).get('commits', 0))} commits. "
        f"You are a {g.get('peak_weekday', {}).get('name', '?')} person."))

    streak = g.get("best_streak", 0)
    out.append((
        "The long one",
        f"{streak} days without a break, ending {g.get('best_streak_end', '')}. "
        f"{g.get('active_days', 0)} days of your life have a commit on them."))

    folders = g.get("total_folders", 0)
    unversioned = g.get("folders_without_history", 0)
    out.append((
        "The workshop floor",
        f"{folders} project folders, {g.get('total_projects', 0)} of them with a git history, "
        f"and {unversioned} sitting there uncommitted, unwatched, still yours."))
    return out


def dynasties(g: dict) -> list[dict]:
    return [f for f in g.get("families", []) if len(f["members"]) >= 3][:4]


def ghosts(g: dict) -> list[dict]:
    return g.get("ghosts", [])[:5]


def quest(g: dict, census: list[dict]) -> tuple[str, list[str]]:
    """One concrete thing to do tonight, derived from the data."""
    unversioned = [c for c in census
                   if not c["has_git"] and c["files"] >= 3
                   and c["name"] != "guildmas" and not c["name"].startswith(".")]
    # Real work in progress beats a big pile of vendored data.
    unversioned.sort(key=lambda c: (c["has_readme"], c["mtime"], c["files"]),
                     reverse=True)
    if unversioned:
        picks = unversioned[:3]
        names = ", ".join(f"`{c['name']}`" for c in picks)
        return (
            f"Three of those unversioned folders are still in progress: {names}. "
            f"Give one of them a `git init` tonight and it becomes part of the record.",
            [f"{c['name']} - {c['files']}{'+' if c['files'] >= 6000 else ''} files, "
             f"last touched {c['mtime']}"
             + (" (has a README)" if c["has_readme"] else "")
             for c in picks])

    todo_lead = g.get("naughty", [])
    if todo_lead:
        n = todo_lead[0]
        return (f"`{n['name']}` is holding {n['todos']} TODO markers and {n['dirty_files']} uncommitted files. "
                f"One of them is probably the last thing you were thinking about.",
                [f"{x['name']}: {x['todos']} TODOs, {x['dirty_files']} dirty files" for x in todo_lead[:3]])
    return ("Nothing is overdue. Go and start something new.", [])


# --------------------------------------------------------------------------
# charts
# --------------------------------------------------------------------------

def svg_months(series: list[dict], w: int = 620, h: int = 150) -> str:
    if not series:
        return ""
    pad = 26
    bw = (w - pad * 2) / len(series)
    peak = max(s["commits"] for s in series) or 1
    bars = []
    for i, s in enumerate(series):
        bh = (h - 46) * s["commits"] / peak
        x = pad + i * bw
        y = h - 24 - bh
        label = s["month"][2:].replace("-", "/")
        gold = s["commits"] == peak
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw - 3:.1f}" height="{max(bh, 1):.1f}" '
            f'rx="2" fill="url(#gold)" opacity="{1 if gold else 0.55}"/>'
            f'<text x="{x + (bw - 3) / 2:.1f}" y="{h - 8}" class="ax">{label}</text>')
    return (f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="Commits per month">'
            f'<defs><linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="#f6d365"/><stop offset="100%" stop-color="#b8860b"/>'
            f'</linearGradient></defs>{"".join(bars)}</svg>')


def svg_hours(hours: dict, w: int = 300, h: int = 120) -> str:
    if not hours:
        return ""
    peak = max(hours.values()) or 1
    bw = w / 24
    bars = []
    for hh in range(24):
        v = hours.get(str(hh), 0)
        bh = (h - 34) * v / peak
        x = hh * bw
        y = h - 20 - bh
        hot = v == peak
        bars.append(f'<rect x="{x + 1:.1f}" y="{y:.1f}" width="{bw - 2:.1f}" height="{max(bh, 1):.1f}" '
                    f'rx="1.5" fill="{"#f6d365" if hot else "#5b6b8c"}" opacity="{1 if hot else 0.8}"/>')
    ticks = "".join(f'<text x="{hh * bw + bw / 2:.1f}" y="{h - 5}" class="ax">{hh}</text>'
                    for hh in range(0, 24, 4))
    return (f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="Commits by hour">'
            f'{"".join(bars)}{ticks}</svg>')


def svg_weekdays(days: dict, w: int = 300, h: int = 120) -> str:
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    vals = [days.get(str(i), 0) for i in range(7)]
    peak = max(vals) or 1
    bw = w / 7
    bars = []
    for i, v in enumerate(vals):
        bh = (h - 34) * v / peak
        x = i * bw
        y = h - 20 - bh
        hot = v == peak
        bars.append(f'<rect x="{x + 4:.1f}" y="{y:.1f}" width="{bw - 8:.1f}" height="{max(bh, 1):.1f}" '
                    f'rx="2" fill="{"#f6d365" if hot else "#5b6b8c"}" opacity="{1 if hot else 0.8}"/>'
                    f'<text x="{x + bw / 2:.1f}" y="{h - 5}" class="ax">{names[i]}</text>')
    return (f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="Commits by weekday">'
            f'{"".join(bars)}</svg>')


# --------------------------------------------------------------------------
# markdown
# --------------------------------------------------------------------------

def markdown(g: dict, repos: list[dict], night: int, today: date) -> str:
    top12 = g["top12"]
    census = g.get("census", [])
    q, q_items = quest(g, census)
    L: list[str] = []
    A = L.append

    A(f"# 'Twas the Night - Night {night} ({today.isoformat()})")
    A("")
    A(f"> {num(g['total_commits'])} commits. {g['total_projects']} projects with a history. "
      f"{g.get('total_folders', 0)} folders on the workshop floor. "
      f"{g['active_days']} days of your life with a commit on them.")
    A("")

    A("## Tonight's headlines")
    for title, text in headlines(g, repos):
        A(f"**{title}.** {text}")
        A("")

    A("## The Twelve Days of Your Code")
    A("")
    for i, _, gifts in verse(top12):
        A(f"On the {ordn(i).lower()} day of December, your history gave to you:")
        for gift in gifts:
            A(f"- {gift}")
        A("")
    A(f"*On the thirteenth morning, the workshop was quiet again: {num(g['total_commits'])} commits, "
      f"{g['total_projects']} projects, {g.get('total_folders', 0)} folders, and one night that was "
      f"not entirely asleep.*")
    A("")

    A("## The dynasties")
    A("")
    for f in dynasties(g):
        A(f"- **{f['theme']}** - {', '.join(f['members'])}")
    A("")

    A("## Naughty or nice")
    A("")
    naughty = g.get("naughty", [])[:5]
    clean = g.get("clean", [])[:5]
    A("**Naughty** (uncommitted work, TODO debt, or gone quiet):")
    for n in naughty:
        bits = []
        if n["todos"]:
            bits.append(f"{n['todos']} TODOs")
        if n["dirty_files"]:
            bits.append(f"{n['dirty_files']} changed files uncommitted")
        if n.get("untracked"):
            bits.append(f"{n['untracked']} untracked")
        if n["quiet_days"] > 60:
            bits.append(f"quiet {n['quiet_days']} days")
        A(f"- `{n['name']}` - {', '.join(bits)}")
    if not naughty:
        A("- Nothing on the list. The workshop is tidy.")
    A("")
    A("**Nice** (clean, versioned, and proud of it):")
    for c in clean:
        A(f"- `{c['name']}` - {num(c['commits'])} commits, nothing pending")
    if not clean:
        A("- No perfect rows yet. Every project has something left to finish.")
    A("")

    A("## The ghosts of the workshop")
    A("")
    for gh in ghosts(g):
        A(f"- `{gh['name']}` - {num(gh['commits'])} commits, last touched {gh['last']} "
          f"({ago(gh['quiet_days'])}). Last words: *{gh['subject'][:70]}*")
    A("")

    A("## Tonight's quest")
    A("")
    A(q)
    for item in q_items:
        A(f"- {item}")
    A("")
    A("---")
    A(f"*Swept {g.get('total_folders', 0)} folders in {g.get('root', '')} on {today.isoformat()} "
      f"by the Factory Night Sweep.*")
    return "\n".join(L)


# --------------------------------------------------------------------------
# html
# --------------------------------------------------------------------------

CSS = """
:root{
  --ink:#0a0e1a; --ink2:#111827; --line:rgba(246,211,101,.18);
  --gold:#f6d365; --gold2:#b8860b; --paper:#e8e6df; --dim:#8b93a7;
  --red:#e2725b; --green:#7bd3a4; --blue:#7aa7e8;
}
*{box-sizing:border-box}
body{margin:0;background:var(--ink);color:var(--paper);
  font-family:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;
  -webkit-font-smoothing:antialiased}
.wrap{max-width:960px;margin:0 auto;padding:44px 34px 64px}
.glow{position:fixed;inset:0;pointer-events:none;
  background:radial-gradient(900px 520px at 18% -8%,rgba(246,211,101,.13),transparent 62%),
             radial-gradient(760px 460px at 92% 4%,rgba(122,167,232,.10),transparent 60%)}
main{position:relative}
.kicker{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;letter-spacing:.34em;
  text-transform:uppercase;color:var(--gold);opacity:.85}
h1{font-size:62px;line-height:.98;margin:12px 0 6px;font-weight:400;letter-spacing:-.02em;
  background:linear-gradient(100deg,#fff8e2 6%,var(--gold) 46%,#8a5f10 92%);
  -webkit-background-clip:text;background-clip:text;color:transparent}
.sub{font-size:17px;color:var(--dim);max-width:640px;line-height:1.55}
.sub b{color:var(--paper);font-weight:600}
hr.rule{border:0;height:1px;background:linear-gradient(90deg,var(--gold),transparent);margin:26px 0 34px}
h2{font-size:13px;letter-spacing:.26em;text-transform:uppercase;font-family:ui-monospace,Menlo,monospace;
  color:var(--gold);font-weight:600;margin:40px 0 16px;display:flex;align-items:center;gap:12px}
h2::after{content:"";flex:1;height:1px;background:var(--line)}
p{line-height:1.62;font-size:16.5px;margin:0 0 12px}
.lede{font-size:20px;color:#dcd8cd}
.hl{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:8px}
.hl>div{background:linear-gradient(180deg,rgba(255,255,255,.045),rgba(255,255,255,.012));
  border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.hl h3{margin:0 0 7px;font-size:17px;color:var(--gold);font-weight:600}
.hl p{margin:0;font-size:14.5px;color:#c8c6bd;line-height:1.55}
.doors{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:6px}
.door{background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(255,255,255,.015));
  border:1px solid var(--line);border-radius:12px;padding:14px 14px 13px;position:relative;min-height:132px}
.door .n{font-family:ui-monospace,Menlo,monospace;font-size:10px;letter-spacing:.2em;color:var(--gold2)}
.door .nm{font-size:16px;margin:7px 0 4px;line-height:1.25;color:#f3efe3;word-break:break-word}
.door .mt{font-family:ui-monospace,Menlo,monospace;font-size:11.5px;color:var(--dim);line-height:1.65}
.door .mt em{color:var(--gold);font-style:normal}
.door.hot{border-color:rgba(246,211,101,.45);box-shadow:0 0 0 1px rgba(246,211,101,.1),0 10px 30px -18px rgba(246,211,101,.6)}
.verse{margin-top:8px}
.verse .day{display:grid;grid-template-columns:132px 1fr;gap:10px;padding:9px 0;border-bottom:1px dashed rgba(255,255,255,.07)}
.verse .day span{font-family:ui-monospace,Menlo,monospace;font-size:12px;color:var(--gold2);padding-top:3px}
.verse .day em{font-style:italic;color:#d9d5ca;font-size:15.5px}
.verse .day em b{color:var(--gold);font-style:normal;font-weight:600}
.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.panel{background:linear-gradient(180deg,rgba(255,255,255,.04),rgba(255,255,255,.01));
  border:1px solid var(--line);border-radius:12px;padding:15px 16px}
.panel h4{margin:0 0 10px;font-size:12px;letter-spacing:.2em;text-transform:uppercase;
  font-family:ui-monospace,Menlo,monospace;color:var(--dim);font-weight:600}
.chart{width:100%;height:auto;display:block}
text.ax{font-family:ui-monospace,Menlo,monospace;font-size:9px;fill:#6c7590;text-anchor:middle}
ul{list-style:none;padding:0;margin:0}
li{font-size:15px;line-height:1.6;padding:5px 0;color:#cfccc2}
li::before{content:"\\2192";color:var(--gold2);margin-right:9px}
li b{color:#f0ece1}
code{font-family:ui-monospace,Menlo,monospace;font-size:13.5px;color:var(--gold);
  background:rgba(246,211,101,.08);padding:1px 6px;border-radius:5px}
.dyn{display:flex;flex-wrap:wrap;gap:7px;margin-top:2px}
.dyn span{border:1px solid var(--line);border-radius:20px;padding:5px 12px;font-size:13.5px;color:#d6d3c9;
  background:rgba(255,255,255,.03)}
.naughty li::before{content:"\\25CF";color:var(--red)}
.nice li::before{content:"\\25C6";color:var(--green)}
.ghost li::before{content:"\\2733";color:#b7c6e6}
.quest{background:linear-gradient(120deg,rgba(246,211,101,.13),rgba(246,211,101,.02));
  border:1px solid rgba(246,211,101,.32);border-radius:14px;padding:20px 22px;margin-top:8px}
.quest p{font-size:17px;color:#f0ece1;margin:0}
footer{margin-top:46px;padding-top:18px;border-top:1px solid var(--line);
  font-family:ui-monospace,Menlo,monospace;font-size:11.5px;color:#5d6479;line-height:1.9}
"""


def html_card(g: dict, repos: list[dict], night: int, today: date) -> str:
    top12 = g["top12"]
    census = g.get("census", [])
    q, q_items = quest(g, census)
    peak12 = top12[0]["commits"] if top12 else 0

    doors = []
    for i, p in enumerate(top12, start=1):
        hot = " hot" if p["commits"] == peak12 else ""
        exts = p.get("extensions", {})
        doors.append(
            f'<div class="door{hot}"><div class="n">DAY {i}</div>'
            f'<div class="nm">{esc(nice(p["name"]))}</div>'
            f'<div class="mt"><em>{num(p["commits"])}</em> commits<br>'
            f'{esc(lang_of(exts))} &middot; {esc(p["last"])}</div></div>')

    verse_html = []
    for i, _, gifts in verse(top12):
        g2 = esc(", ".join(gifts))
        g2 = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", g2)
        verse_html.append(
            f'<div class="day"><span>on the {ordn(i).lower()}</span><em>{g2}</em></div>')
    verse_html.append(
        f'<div class="day"><span>on the thirteenth</span><em>The workshop was quiet again: '
        f'<b>{num(g["total_commits"])}</b> commits, <b>{g["total_projects"]}</b> projects, '
        f'<b>{g.get("total_folders", 0)}</b> folders, and one night that was not entirely asleep.'
        f'</em></div>')

    hl = ""
    for title, text in headlines(g, repos):
        hl += f"<div><h3>{esc(title)}</h3><p>{text}</p></div>"

    dyn = ""
    for f in dynasties(g):
        chips = "".join(f"<span>{esc(m)}</span>" for m in f["members"])
        dyn += (f'<div style="margin-bottom:14px"><div class="mt" style="font-family:ui-monospace,Menlo,monospace;'
                f'font-size:11px;letter-spacing:.2em;color:var(--gold2);text-transform:uppercase;margin-bottom:8px">'
                f'{esc(f["theme"])} dynasty</div><div class="dyn">{chips}</div></div>')

    naughty_rows = []
    for n in g.get("naughty", [])[:5]:
        bits = []
        if n["todos"]:
            bits.append(f"{n['todos']} TODOs")
        if n["dirty_files"]:
            bits.append(f"{n['dirty_files']} changed files uncommitted")
        if n.get("untracked"):
            bits.append(f"{n['untracked']} untracked")
        if n["quiet_days"] > 60:
            bits.append(f"quiet {n['quiet_days']} days")
        naughty_rows.append(f"<li><b>{esc(n['name'])}</b> - {', '.join(bits)}</li>")
    naughty = "".join(naughty_rows)
    clean = "".join(f"<li><b>{esc(c['name'])}</b> - {num(c['commits'])} commits, nothing pending</li>"
                    for c in g.get("clean", [])[:5])
    gh = "".join(
        f"<li><b>{esc(x['name'])}</b> - {num(x['commits'])} commits, last touched {esc(x['last'])} "
        f"({ago(x['quiet_days'])}). Last words: <i>{esc(x['subject'][:70])}</i></li>"
        for x in ghosts(g))

    root = g.get("root", "")
    parts = [p for p in root.split("/") if p]
    workshop = "/".join(parts[-2:]) if len(parts) >= 2 else root
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>'Twas the Night - Night {night} - Twelve Days of Your Code</title>
<style>{CSS}</style></head>
<body><div class="glow"></div><div class="wrap"><main>
<header>
  <div class="kicker">Night {night} &middot; {today.strftime('%B %d, %Y')}</div>
  <h1>'Twas the Night</h1>
  <p class="sub">Twelve Days of Your Code - a nightly sweep of <b>{g.get('total_folders', 0)}</b> folders
  in <b>{esc(workshop)}</b>: <b>{num(g['total_commits'])}</b> commits across <b>{g['total_projects']}</b>
  projects, alive on <b>{g['active_days']}</b> separate days.</p>
</header>
<hr class="rule">
<h2>Tonight's headlines</h2>
<div class="hl">{hl}</div>
<h2>The twelve doors</h2>
<div class="doors">{''.join(doors)}</div>
<h2>The verse</h2>
<div class="verse">{''.join(verse_html)}</div>
<h2>The shape of the year</h2>
<div class="two">
  <div class="panel"><h4>Commits per month</h4>{svg_months(g.get('by_month', []))}</div>
  <div class="panel"><h4>Your golden hour</h4>{svg_hours(g.get('by_hour', {}))}</div>
</div>
<div class="two" style="margin-top:16px">
  <div class="panel"><h4>Weekly rhythm</h4>{svg_weekdays(g.get('by_weekday', {}))}</div>
  <div class="panel"><h4>Dynasties - the same idea, many folders</h4>{dyn}</div>
</div>
<h2>Naughty or nice</h2>
<div class="two">
  <div class="panel"><h4>Naughty</h4><ul class="naughty">{naughty or '<li>Nothing. Tidy workshop.</li>'}</ul></div>
  <div class="panel"><h4>Nice</h4><ul class="nice">{clean or '<li>No perfect rows yet.</li>'}</ul></div>
</div>
<h2>The ghosts of the workshop</h2>
<ul class="ghost">{gh}</ul>
<h2>Tonight's quest</h2>
<div class="quest"><p>{q}</p>
<ul style="margin-top:10px">{''.join(f'<li>{esc(i)}</li>' for i in q_items)}</ul></div>
<footer>
Swept {g.get('total_folders', 0)} folders &middot; {num(g['total_commits'])} commits &middot;
first commit {g.get('first_commit', '')} &middot; latest {g.get('last_commit', '')} &middot;
golden hour {g.get('peak_hour', {}).get('hour', 0):02d}:00 &middot;
longest streak {g.get('best_streak', 0)} days<br>
Built by the Factory Night Sweep - a Factory Automation that reads your workshop while you sleep.
</footer>
</main></div>
<script>window.addEventListener("load",function(){{document.title="H"+document.documentElement.scrollHeight;}});</script>
</body></html>"""


def main() -> int:
    snap = json.loads(DATA.read_text())
    g = snap["globals"]
    g.setdefault("root", snap.get("root", ""))
    repos = snap["repos"]
    today = date.today()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    existing = sorted({p.stem.replace("digest-", "") for p in OUT_DIR.glob("digest-*.md")})
    night = len(existing) + (0 if today.isoformat() in existing else 1)

    md = markdown(g, repos, night, today)
    card = html_card(g, repos, night, today)
    (OUT_DIR / f"digest-{today.isoformat()}.md").write_text(md)
    (OUT_DIR / "latest.md").write_text(md)
    (OUT_DIR / f"card-{today.isoformat()}.html").write_text(card)
    (OUT_DIR / "latest.html").write_text(card)
    print(f"night {night}: wrote digest + card for {today}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
