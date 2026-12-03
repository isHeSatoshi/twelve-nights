#!/usr/bin/env python3
"""
The Night Sweep - mines git history across every project in the workshop and
writes a machine-readable history snapshot.

No third party dependencies. Reads only; never writes inside the scanned repos.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(os.environ.get("SWEEP_ROOT", "/run/media/adi/winadi/Project"))
OUT = Path(os.environ.get("SWEEP_OUT", str(Path(__file__).resolve().parents[1])))
DATA_DIR = OUT / "data"
OUT_DIR = OUT / "out"
GIT_USER = os.environ.get("SWEEP_GIT_USER", "ishesatoshi")

# Words too generic to be a family name.
NOISE = {
    "repo", "main", "master", "dev", "test", "tests", "new", "old", "the",
    "app", "api", "web", "src", "final", "copy", "backup", "proj",
    "project", "code", "data", "mvp", "v2", "v1", "fix", "edit", "demo",
    "envs", "python", "droid", "open", "tool", "tools", "model",
    "models", "agent", "agents", "sd", "os", "ml", "ai", "gpt", "http",
    "2024", "2025", "2026", "exp", "lab", "utils", "util", "demo",
}


def git(repo: Path, *args: str, timeout: int = 60) -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True, text=True, timeout=timeout,
        )
        return res.stdout
    except Exception:
        return ""


def git_ok(repo: Path, *args: str) -> bool:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True, text=True, timeout=60,
        )
        return res.returncode == 0
    except Exception:
        return False


def parse_remote(url: str) -> tuple[str, str]:
    """Return (owner, repo) from a github remote url, or ("", "")."""
    url = url.strip()
    if not url:
        return ("", "")
    url = re.sub(r"\.git$", "", url)
    m = re.search(r"github\.com[:/]+([^/]+)/([^/]+)$", url)
    if not m:
        return ("", "")
    return (m.group(1), m.group(2))


MY_HANDLES = {"ishesatoshi", "adityaprocoder"}


def is_mine(owner: str, repo: str) -> bool:
    o = owner.lower()
    return o in MY_HANDLES or any(h in o for h in MY_HANDLES)


VENDOR_GLOBS = [
    ":(exclude,glob)**/node_modules/**",
    ":(exclude,glob)**/.repos/**",
    ":(exclude,glob)**/vendor/**",
    ":(exclude,glob)**/third_party/**",
    ":(exclude,glob)**/dist/**",
    ":(exclude,glob)**/build/**",
    ":(exclude,glob)**/.venv/**",
    ":(exclude,glob)**/site-packages/**",
    ":(exclude,glob)**/*.min.js",
    ":(exclude,glob)**/*.map",
    ":(exclude,glob)**/*.lock",
    ":(exclude,glob)**/package-lock.json",
    ":(exclude,glob)**/poetry.lock",
]


def count_todos(repo: Path) -> tuple[int, list[str]]:
    """TODO-ish markers in tracked text files, ignoring vendored code."""
    out = git(repo, "grep", "-I", "-n", "-E",
              r"\b(TODO|FIXME|HACK|XXX)\b", "HEAD", "--", ".", *VENDOR_GLOBS,
              timeout=180)
    if not out:
        return (0, [])
    lines = [l for l in out.splitlines() if l.strip()]
    samples = []
    for line in lines[:6]:
        parts = line.split(":", 2)
        if len(parts) == 3:
            samples.append(f"{parts[0].replace('HEAD:', '')}: {parts[2].strip()[:110]}")
    return (len(lines), samples)


def real_dirty(repo: Path) -> tuple[int, int]:
    """(files with real content changes, untracked entries).

    Whitespace-only and line-ending-only diffs are ignored: a repo that shows
    2,783 "changed" files because someone converted CRLF to LF has no
    unfinished work, it has a line ending.
    """
    changed = 0
    for args in (("diff",), ("diff", "--cached")):
        out = git(repo, *args, "--ignore-all-space", "--ignore-cr-at-eol",
                  "--numstat", timeout=180)
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            added, deleted = parts[0], parts[1]
            if added == "-" or deleted == "-":
                changed += 1
            else:
                try:
                    if int(added) + int(deleted) > 0:
                        changed += 1
                except ValueError:
                    changed += 1
    status = git(repo, "status", "--porcelain", timeout=120)
    untracked = len([l for l in status.splitlines() if l.startswith("??")])
    return (changed, untracked)


def top_extensions(repo: Path, limit: int = 20000) -> dict[str, int]:
    files = git(repo, "ls-files", timeout=60).splitlines()
    counter = Counter()
    for f in files[:limit]:
        name = os.path.basename(f)
        if name in {"package-lock.json", "yarn.lock", "poetry.lock", "Cargo.lock"}:
            continue
        ext = os.path.splitext(name)[1].lower()
        if not ext:
            ext = os.path.splitext(f)[1].lower()
        if not ext:
            continue
        counter[ext.lstrip(".")] += 1
    return dict(counter.most_common(8))


def scan_repo(path: Path) -> dict | None:
    if not (path / ".git").exists():
        return None
    if not git_ok(path, "rev-parse", "HEAD"):
        return None

    name = path.name
    remote_url = git(path, "config", "--get", "remote.origin.url").strip()
    owner, rname = parse_remote(remote_url)

    log = git(path, "log", "--date=format:%Y-%m-%dT%H:%M:%S",
              "--pretty=format:%ad\t%an\t%H\t%s", timeout=180)
    rows = []
    for line in log.splitlines():
        parts = line.split("\t", 3)
        if len(parts) < 4:
            continue
        stamp = parts[0]
        day, _, clock = stamp.partition("T")
        try:
            hour = int(clock[:2])
        except ValueError:
            hour = 0
        rows.append({"date": day, "hour": hour, "author": parts[1],
                     "sha": parts[2][:7], "subject": parts[3]})
    if not rows:
        return None

    by_date = Counter(r["date"] for r in rows)
    by_author = Counter(r["author"] for r in rows)
    by_hour = Counter()
    by_weekday = Counter()
    by_month = Counter()
    for r in rows:
        d = r["date"]
        by_month[d[:7]] += 1
        by_hour[r["hour"]] += 1
        try:
            by_weekday[datetime.strptime(d, "%Y-%m-%d").weekday()] += 1
        except ValueError:
            pass

    today = date.today()

    def within(days: int) -> int:
        cutoff = (today - timedelta(days=days)).isoformat()
        return sum(n for d, n in by_date.items() if d >= cutoff)

    dates = sorted(by_date)
    todos, todo_samples = count_todos(path)
    dirty, untracked = real_dirty(path)
    branches = []
    for line in git(path, "branch",
                    "--format=%(refname:short)|%(committerdate:short)",
                    timeout=60).splitlines():
        if "|" in line:
            b, d = line.split("|", 1)
            branches.append({"name": b, "last": d})

    return {
        "name": name,
        "path": str(path),
        "remote": remote_url,
        "owner": owner,
        "remote_repo": rname,
        "is_mine": is_mine(owner, rname),
        "commits": len(rows),
        "first": dates[0],
        "last": dates[-1],
        "active_days": len(by_date),
        "busiest_day": Counter(by_date).most_common(1)[0][0],
        "commits_by_date": dict(by_date),
        "commits_by_month": dict(by_month),
        "commits_by_hour": {str(h): n for h, n in sorted(by_hour.items())},
        "commits_by_weekday": {str(w): n for w, n in sorted(by_weekday.items())},
        "authors": [{"name": a, "commits": n} for a, n in by_author.most_common(5)],
        "recent_7d": within(7),
        "recent_30d": within(30),
        "recent_90d": within(90),
        "todos": todos,
        "todo_samples": todo_samples,
        "dirty_files": dirty,
        "untracked": untracked,
        "branches": branches,
        "tracked_files": len(git(path, "ls-files", timeout=60).splitlines()),
        "extensions": top_extensions(path),
        "last_subject": rows[-1]["subject"],
        "last_sha": rows[-1]["sha"],
        "longest_subject": max(rows, key=lambda r: len(r["subject"]))["subject"],
    }


def census(root: Path, max_files: int = 6000) -> list[dict]:
    """Every folder in the workshop, git or not. The workshop has history too."""
    out = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        files = 0
        size = 0
        kinds: Counter = Counter()
        has_readme = False
        try:
            for dirpath, dirnames, filenames in os.walk(child):
                dirnames[:] = [d for d in dirnames
                               if d not in SKIP_DIR_NAMES and not d.startswith(".")]
                for fn in filenames:
                    files += 1
                    ext = os.path.splitext(fn)[1].lower().lstrip(".")
                    if ext:
                        kinds[ext] += 1
                    elif fn.lower().startswith(("readme", "dockerfile", "makefile")):
                        kinds["*"] += 1
                    if fn.lower().startswith("readme"):
                        has_readme = True
                    if files >= max_files:
                        break
                if files >= max_files:
                    break
        except OSError:
            pass
        try:
            st = child.stat()
            size = st.st_size
            mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
        except OSError:
            mtime = ""
        out.append({
            "name": child.name,
            "has_git": (child / ".git").exists(),
            "files": files,
            "size": size,
            "mtime": mtime,
            "has_readme": has_readme,
            "kinds": dict(kinds.most_common(5)),
        })
    return out


SKIP_DIR_NAMES = {".git", "node_modules", "__pycache__", ".venv", "venv",
                   ".mypy_cache", "dist", "build", ".next", "target", ".idea",
                   ".gradle", "site-packages", ".cache", "models", "weights"}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def find_families(repos: list[dict], folders: list[str]) -> list[dict]:
    """Folders that are obviously the same idea in different guises.

    A stem only counts as a family if it sits at the start or the end of every
    member's name - that is how people actually name a second attempt.
    """
    norm = {f: re.sub(r"[^a-z0-9]", "", f.lower()) for f in folders}
    norm = {k: v for k, v in norm.items() if len(v) >= 3}
    git_names = {r["name"] for r in repos}

    def edges(n: str, stem: str) -> bool:
        return n.startswith(stem) or n.endswith(stem)

    seen: dict[str, set[str]] = {}
    for name, n in norm.items():
        for size in range(3, 9):
            for i in range(len(n) - size + 1):
                stem = n[i:i + size]
                if not edges(n, stem):
                    continue
                seen.setdefault(stem, set()).add(name)

    candidates = []
    for stem, members in seen.items():
        if stem in NOISE or len(members) < 2 or len(members) > 8:
            continue
        if not any(ch.isalpha() for ch in stem):
            continue
        # A three letter stem has to show up more often to count, otherwise
        # "bui" in openwebui starts a family with the build-with-me-buddy repos.
        if len(stem) < 4 and len(members) < 3:
            continue
        candidates.append((len(members) ** 2 * len(stem), len(members), stem, members))
    candidates.sort(key=lambda c: (-c[0], -len(c[2])))

    chosen: dict[str, str] = {}
    for _, _, stem, members in candidates:
        fresh = [m for m in sorted(members) if m not in chosen]
        if len(fresh) < 2:
            continue
        for m in fresh:
            chosen[m] = stem

    groups: dict[str, list[str]] = defaultdict(list)
    for name, stem in chosen.items():
        groups[stem].append(name)

    families = []
    for stem, members in groups.items():
        if len(members) < 2:
            continue
        families.append({
            "theme": stem,
            "kind": "same idea",
            "members": sorted(members),
            "git_members": sorted(m for m in members if m in git_names),
        })
    families.sort(key=lambda f: (-len(f["members"]), f["theme"]))
    return families[:10]


def longest_common_substring(a: str, b: str, minlen: int = 4) -> str:
    a, b = a.lower(), b.lower()
    best = ""
    prev = [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                if cur[j] > len(best):
                    best = a[i - cur[j]:i]
        prev = cur
    return best if len(best) >= minlen else ""


def remote_lineage(repos: list[dict]) -> list[dict]:
    """Two folders pointing at the same upstream are the same bloodline."""
    by_remote: dict[str, list[dict]] = defaultdict(list)
    for r in repos:
        if r["remote"] and r["owner"]:
            by_remote[r["remote"].replace(".git", "")].append(r)
    out = []
    for remote, group in by_remote.items():
        if len(group) > 1:
            out.append({
                "theme": remote.rstrip("/").split("/")[-1],
                "kind": "same upstream",
                "members": [g["name"] for g in group],
                "git_members": [g["name"] for g in group],
            })
    return out


def build_globals(repos: list[dict], folders: list[str]) -> dict:
    today = date.today()
    all_dates: Counter = Counter()
    by_month: Counter = Counter()
    by_hour: Counter = Counter()
    by_weekday: Counter = Counter()
    authors: Counter = Counter()
    for r in repos:
        all_dates.update(r["commits_by_date"])
        by_month.update(r["commits_by_month"])
        by_hour.update({int(k): v for k, v in r["commits_by_hour"].items()})
        by_weekday.update({int(k): v for k, v in r["commits_by_weekday"].items()})
        for a in r["authors"]:
            authors[a["name"]] += a["commits"]

    days = sorted(datetime.strptime(d, "%Y-%m-%d").date() for d in all_dates)
    best = cur = 0
    best_end = days[0] if days else today
    for i, d in enumerate(days):
        if i and (d - days[i - 1]).days == 1:
            cur += 1
        else:
            cur = 1
        if cur > best:
            best, best_end = cur, d

    def days_ago(iso: str) -> int:
        try:
            return (today - datetime.strptime(iso, "%Y-%m-%d").date()).days
        except ValueError:
            return 9999

    ghosts = [
        {"name": r["name"], "commits": r["commits"], "last": r["last"],
         "quiet_days": days_ago(r["last"]), "subject": r["last_subject"]}
        for r in repos
        if r["commits"] >= 3 and days_ago(r["last"]) > 60
    ]
    ghosts.sort(key=lambda g: (-g["commits"], -g["quiet_days"]))

    alive = [
        {"name": r["name"], "commits": r["commits"], "recent": r["recent_30d"],
         "last": r["last"], "subject": r["last_subject"]}
        for r in repos if r["recent_30d"] > 0
    ]
    alive.sort(key=lambda a: -a["recent"])

    naughty = [
        {"name": r["name"], "todos": r["todos"], "dirty_files": r["dirty_files"],
         "untracked": r["untracked"], "branches": len(r["branches"]),
         "quiet_days": days_ago(r["last"])}
        for r in repos
        if r["todos"] or r["dirty_files"] > 3
    ]
    naughty.sort(key=lambda n: -(n["todos"] + n["dirty_files"]))

    ranked = sorted(repos, key=lambda r: -r["commits"])
    top12 = ranked[:12]

    months = sorted(by_month)
    series = [{"month": m, "commits": by_month[m]} for m in months[-24:]]

    peak_hour = max(by_hour.items(), key=lambda kv: kv[1]) if by_hour else (0, 0)
    peak_wday = max(by_weekday.items(), key=lambda kv: kv[1]) if by_weekday else (0, 0)
    wday_names = ["Monday", "Tuesday", "Wednesday", "Thursday",
                  "Friday", "Saturday", "Sunday"]

    return {
        "total_commits": sum(r["commits"] for r in repos),
        "total_projects": len(repos),
        "own_projects": sum(1 for r in repos if r["is_mine"]),
        "active_days": len(all_dates),
        "first_commit": min(all_dates) if all_dates else "",
        "last_commit": max(all_dates) if all_dates else "",
        "top_author": authors.most_common(1)[0] if authors else ("", 0),
        "authors": authors.most_common(5),
        "best_streak": best,
        "best_streak_end": best_end.isoformat(),
        "peak_hour": {"hour": peak_hour[0], "commits": peak_hour[1]},
        "peak_weekday": {"name": wday_names[peak_wday[0] % 7], "commits": peak_wday[1]},
        "by_month": series,
        "by_hour": {str(h): by_hour[h] for h in sorted(by_hour)},
        "by_weekday": {str(w): by_weekday[w] for w in sorted(by_weekday)},
        "commits_by_date": dict(all_dates),
        "top12": [{"name": r["name"], "commits": r["commits"], "last": r["last"],
                   "first": r["first"], "extensions": r["extensions"],
                   "subject": r["last_subject"], "recent_30d": r["recent_30d"]}
                  for r in top12],
        "ghosts": ghosts,
        "alive": alive,
        "naughty": naughty,
        "clean": [{"name": r["name"], "commits": r["commits"]}
                  for r in repos
                  if not r["todos"] and r["dirty_files"] <= 3 and r["commits"] >= 3],
        "families": find_families(repos, folders) + remote_lineage(repos),
        "longest_subjects": sorted(
            [{"name": r["name"], "subject": r["longest_subject"],
              "commits": r["commits"]} for r in repos],
            key=lambda x: -len(x["subject"]))[:3],
    }


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    repos = []
    for child in sorted(ROOT.iterdir()):
        if not child.is_dir():
            continue
        rec = scan_repo(child)
        if rec:
            repos.append(rec)
            print(f"  scanned {rec['name']:<38} {rec['commits']:>4} commits", flush=True)

    print("\ncensusing every folder in the workshop...", flush=True)
    folders = census(ROOT)
    folder_names = [f["name"] for f in folders]

    g = build_globals(repos, folder_names)
    g["total_folders"] = len(folders)
    g["folders_without_history"] = sum(1 for f in folders if not f["has_git"])
    g["census"] = folders
    snapshot = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "root": str(ROOT),
        "repos": repos,
        "globals": g,
    }
    path = DATA_DIR / "history.json"
    path.write_text(json.dumps(snapshot, indent=2))
    print(f"\nwrote {path} ({path.stat().st_size/1024:.1f} KB)")
    print(f"{g['total_commits']} commits across {g['total_projects']} projects, "
          f"{g['active_days']} active days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
