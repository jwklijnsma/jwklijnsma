#!/usr/bin/env python3
"""Render the profile hero (dark + light SVG) from the GitHub GraphQL API.

Nobody draws this picture: the numbers come from the API, the layout from
this file. Run nightly by .github/workflows/hero.yml.

Usage:
  GITHUB_TOKEN=... python tools/render_hero.py --user jwklijnsma --out .
  python tools/render_hero.py --data sample.json --out .   # offline test
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape

API = "https://api.github.com/graphql"

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    login
    name
    createdAt
    followers { totalCount }
    following { totalCount }
    repositories(first: 100, after: $after, ownerAffiliations: OWNER,
                 isFork: false, privacy: PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        stargazerCount
        forkCount
        pushedAt
        primaryLanguage { name color }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
      totalRepositoriesWithContributedCommits
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


# --------------------------------------------------------------------------- data

def gql(token: str, variables: dict) -> dict:
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if body.get("errors"):
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]["user"]


def fetch(login: str, token: str) -> dict:
    user, repos, after = None, [], None
    while True:
        page = gql(token, {"login": login, "after": after})
        user = user or page
        repos += page["repositories"]["nodes"]
        info = page["repositories"]["pageInfo"]
        if not info["hasNextPage"]:
            break
        after = info["endCursor"]
    cc = user["contributionsCollection"]
    days = [(d["date"], d["contributionCount"])
            for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    return {
        "login": user["login"],
        "name": user["name"] or user["login"],
        "since": user["createdAt"][:4],
        "followers": user["followers"]["totalCount"],
        "following": user["following"]["totalCount"],
        "repos": [{
            "name": r["name"],
            "stars": r["stargazerCount"],
            "forks": r["forkCount"],
            "pushed": r["pushedAt"][:10] if r["pushedAt"] else "",
            "lang": (r["primaryLanguage"] or {}).get("name"),
            "color": (r["primaryLanguage"] or {}).get("color"),
        } for r in repos],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "reviews": cc["totalPullRequestReviewContributions"],
        "repos_committed": cc["totalRepositoriesWithContributedCommits"],
        "days": days,
    }


UA = {"User-Agent": "profile-hero-renderer"}


def public_calendar(login: str) -> list[tuple[str, int]]:
    """Read the public contribution calendar from the profile page.

    It includes private contributions when "Private contributions" is on in
    the profile settings, which the workflow token cannot see through GraphQL.
    """
    import re
    req = urllib.request.Request(f"https://github.com/users/{login}/contributions", headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", "replace")
    ids: dict[str, str] = {}
    for tag in re.findall(r"<td\b[^>]*\bdata-date=[^>]*>", html):
        date = re.search(r'data-date="([\d-]+)"', tag)
        cid = re.search(r'\bid="([^"]+)"', tag)
        if date and cid:
            ids[cid.group(1)] = date.group(1)
    days: dict[str, int] = {}
    for tag, text in re.findall(r"(<tool-tip\b[^>]*>)([^<]*)</tool-tip>", html):
        target = re.search(r'\bfor="([^"]+)"', tag)
        if not target or target.group(1) not in ids:
            continue
        m = re.match(r"\s*(No|[\d,]+) contributions?", text)
        if m:
            days[ids[target.group(1)]] = 0 if m.group(1) == "No" else int(m.group(1).replace(",", ""))
    return sorted(days.items())


def search_count(token: str, q: str, kind: str = "issues") -> int | None:
    from urllib.parse import quote
    req = urllib.request.Request(
        f"https://api.github.com/search/{kind}?per_page=1&q={quote(q)}",
        headers={**UA, "Authorization": f"bearer {token}", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)["total_count"]
    except Exception as e:  # search is a nice-to-have; never fail the render on it
        print(f"search failed for {q!r}: {e}", file=sys.stderr)
        return None


def enrich(raw: dict, login: str, token: str) -> dict:
    """Replace token-limited numbers with fuller public ones where we can."""
    try:
        cal = public_calendar(login)
        if len(cal) > 300 and sum(c for _, c in cal) >= sum(c for _, c in raw["days"]):
            raw["days"] = cal
    except Exception as e:
        print(f"public calendar unavailable, keeping API calendar: {e}", file=sys.stderr)
    since = (dt.date.today() - dt.timedelta(days=365)).isoformat()
    for key, q, kind in (
        ("prs", f"author:{login} type:pr created:>={since}", "issues"),
        ("issues", f"author:{login} type:issue created:>={since}", "issues"),
        ("reviews", f"reviewed-by:{login} -author:{login} type:pr updated:>={since}", "issues"),
        ("commits", f"author:{login} author-date:>={since}", "commits"),
    ):
        n = search_count(token, q, kind)
        if n is not None and n > raw.get(key, 0):
            raw[key] = n
    return raw


def derive(d: dict, today: dt.date) -> dict:
    days = sorted(d["days"])
    counts = [c for _, c in days]
    total = sum(counts)

    # weekly sums, newest week last (calendar weeks start on Sunday)
    weeks: list[int] = []
    for i in range(0, len(counts), 7):
        weeks.append(sum(counts[i:i + 7]))
    weeks = weeks[-53:]

    # streaks: today with zero contributions does not break the current streak yet
    cur = 0
    for date, c in reversed(days):
        if c > 0:
            cur += 1
        elif date == today.isoformat() and cur == 0:
            continue
        else:
            break
    best = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        best = max(best, run)

    busiest = max(days, key=lambda x: x[1]) if days else ("", 0)
    active_days = sum(1 for c in counts if c > 0)
    last30 = sum(counts[-30:])

    repos = d["repos"]
    stars = sum(r["stars"] for r in repos)
    forks = sum(r["forks"] for r in repos)
    top = sorted(repos, key=lambda r: (-r["stars"], r["name"].lower()))[:3]

    langs: dict[str, list] = {}
    for r in repos:
        if r["lang"]:
            entry = langs.setdefault(r["lang"], [0, r["color"] or "#8b949e"])
            entry[0] += 1
    lang_list = sorted(langs.items(), key=lambda kv: -kv[1][0])

    recent = sorted((r for r in repos if r["pushed"]), key=lambda r: r["pushed"], reverse=True)
    shipping_30d = sum(1 for r in recent
                       if r["pushed"] >= (today - dt.timedelta(days=30)).isoformat())

    return {
        **d,
        "total": total, "weeks": weeks, "cur_streak": cur, "best_streak": best,
        "busiest": busiest, "active_days": active_days, "last30": last30,
        "stars": stars, "forks": forks, "top": top, "langs": lang_list,
        "repo_count": len(repos), "shipping_30d": shipping_30d,
        "today": today.isoformat(),
    }


# ----------------------------------------------------------------------- drawing

THEMES = {
    "dark": dict(bg="#0d1117", panel="#11161d", border="#2b333d", text="#e6edf3",
                 dim="#8b949e", faint="#30363d", accent="#f0883e", accent2="#3fb950",
                 grid="#1c232c"),
    "light": dict(bg="#ffffff", panel="#f6f8fa", border="#d0d7de", text="#1f2328",
                  dim="#59636e", faint="#d8dee4", accent="#bc4c00", accent2="#1a7f37",
                  grid="#eaeef2"),
}

FONT = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"


def fmt(n: int) -> str:
    return f"{n:,}"


def _rows(s: dict) -> list[tuple[str, str]]:
    top = "  ".join(f"{r['name']} ★{r['stars']}" for r in s["top"]) or "-"
    b_date, b_count = s["busiest"]
    return [
        ("profile", f"{s['repo_count']} public repos  ★{fmt(s['stars'])}  ⑂{fmt(s['forks'])}  {s['followers']} followers"),
        ("top repos", top),
        ("last year", f"{fmt(s['total'])} contributions on {s['active_days']} days"),
        ("breakdown", f"{fmt(s['commits'])} commits  {fmt(s['prs'])} PRs  {fmt(s['reviews'])} reviews  {fmt(s['issues'])} issues"),
        ("streak", f"{s['cur_streak']} d now  ·  best {s['best_streak']} d"),
        ("busiest", f"{fmt(b_count)} on {b_date}" if b_count else "-"),
        ("momentum", f"{fmt(s['last30'])} in 30 d  ·  {s['shipping_30d']} repos pushed"),
        ("on github", f"since {s['since']}"),
    ]


def render(s: dict, theme: str, mobile: bool = False) -> str:
    t = THEMES[theme]
    W = 560 if mobile else 1000
    pad = 22
    rows = _rows(s)
    row_h = 21

    # layout: desktop = table left, chart right; mobile = stacked
    if mobile:
        table_x, table_y = pad, 64
        chart_x, chart_w = pad, W - 2 * pad
        chart_y = table_y + len(rows) * row_h + 26
        chart_h = 96
        H = chart_y + chart_h + 96
    else:
        table_x, table_y = pad, 64
        chart_x = 560
        chart_w = W - chart_x - pad
        chart_y = 64
        chart_h = 104
        H = max(64 + len(rows) * row_h + 30, chart_y + 16 + chart_h + 34 + 9 + 24 + 20)

    out: list[str] = []
    a = out.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
      f'xml:space="preserve" role="img" aria-label="GitHub profile data for {escape(s["login"])}">')
    a(f'<style>text{{font-family:{FONT};}} .k{{fill:{t["dim"]};font-size:12px}} '
      f'.v{{fill:{t["text"]};font-size:12.5px}} .h{{fill:{t["text"]};font-size:14px;font-weight:700}} '
      f'.s{{fill:{t["dim"]};font-size:11px}} '
      f'@media (prefers-reduced-motion:no-preference){{.live{{animation:p 2.4s ease-in-out infinite}}}} '
      f'@keyframes p{{0%,100%{{opacity:1}}50%{{opacity:.25}}}}</style>')
    a(f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{t["panel"]}" stroke="{t["border"]}"/>')

    # title bar
    live = s["last30"] > 0
    dot = t["accent2"] if live else t["faint"]
    a(f'<circle class="{"live" if live else ""}" cx="{pad+5}" cy="29" r="5" fill="{dot}"/>')
    a(f'<text x="{pad+18}" y="34" class="h">{escape(s["login"])}</text>')
    a(f'<text x="{pad+18 + 9*len(s["login"]) + 14}" y="34" class="s">data as of {s["today"]} · rendered from the GitHub API</text>')
    a(f'<line x1="{pad}" y1="46" x2="{W-pad}" y2="46" stroke="{t["border"]}"/>')

    # key/value table
    for i, (k, v) in enumerate(rows):
        y = table_y + 12 + i * row_h
        a(f'<text x="{table_x}" y="{y}" class="k">{escape(k.upper())}</text>')
        a(f'<text x="{table_x + 96}" y="{y}" class="v">{escape(v)}</text>')

    # weekly bar chart
    weeks = s["weeks"] or [0]
    peak = max(weeks) or 1
    a(f'<text x="{chart_x}" y="{chart_y + 4}" class="k">CONTRIBUTIONS PER WEEK</text>')
    a(f'<text x="{chart_x + chart_w}" y="{chart_y + 4}" class="s" text-anchor="end">peak {fmt(peak)}</text>')
    base = chart_y + 16 + chart_h
    for g in range(1, 4):
        gy = base - chart_h * g / 4
        a(f'<line x1="{chart_x}" y1="{gy:.1f}" x2="{chart_x+chart_w}" y2="{gy:.1f}" stroke="{t["grid"]}"/>')
    n = len(weeks)
    slot = chart_w / n
    bw = max(2.0, slot * 0.7)
    for i, w in enumerate(weeks):
        h = 0 if w == 0 else max(2.0, chart_h * w / peak)
        x = chart_x + i * slot + (slot - bw) / 2
        last = i == n - 1
        color = t["accent"] if last else t["accent2"]
        op = 1 if w else 0.35
        if w == 0:
            a(f'<rect x="{x:.1f}" y="{base-1:.1f}" width="{bw:.1f}" height="1" fill="{t["faint"]}"/>')
        else:
            a(f'<rect x="{x:.1f}" y="{base-h:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="1" fill="{color}" opacity="{op}"/>')
    a(f'<line x1="{chart_x}" y1="{base}" x2="{chart_x+chart_w}" y2="{base}" stroke="{t["border"]}"/>')
    a(f'<text x="{chart_x}" y="{base + 15}" class="s">52 weeks ago</text>')
    a(f'<text x="{chart_x + chart_w}" y="{base + 15}" class="s" text-anchor="end">this week</text>')

    # language bar
    ly = base + 34
    a(f'<text x="{chart_x}" y="{ly}" class="k">LANGUAGES · BY REPO</text>')
    total_l = sum(v[0] for _, v in s["langs"]) or 1
    x = chart_x
    by = ly + 9
    for name, (cnt, color) in s["langs"]:
        w = chart_w * cnt / total_l
        a(f'<rect x="{x:.1f}" y="{by}" width="{max(w-1.5, 1):.1f}" height="8" rx="2" fill="{color}"/>')
        x += w
    lx = chart_x
    leg_y = by + 24
    for name, (cnt, color) in s["langs"][:5]:
        label = f"{name} {round(100*cnt/total_l)}%"
        a(f'<circle cx="{lx+4}" cy="{leg_y-4}" r="4" fill="{color}"/>')
        a(f'<text x="{lx+12}" y="{leg_y}" class="s">{escape(label)}</text>')
        lx += 12 + 7 * len(label) + 14
    a('</svg>')
    return "\n".join(out)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER"))
    p.add_argument("--out", default=".")
    p.add_argument("--data", help="read a saved JSON instead of calling the API")
    p.add_argument("--save", help="also write the fetched data to this JSON file")
    args = p.parse_args()

    if args.data:
        with open(args.data) as f:
            raw = json.load(f)
    else:
        token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token or not args.user:
            print("need --user and GITHUB_TOKEN", file=sys.stderr)
            return 2
        raw = enrich(fetch(args.user, token), args.user, token)
        if args.save:
            with open(args.save, "w") as f:
                json.dump(raw, f, indent=1)

    today = dt.datetime.now(dt.timezone.utc).date()
    s = derive(raw, today)
    for theme in THEMES:
        for mobile, suffix in ((False, ""), (True, "-m")):
            path = os.path.join(args.out, f"hero{suffix}-{theme}.svg")
            with open(path, "w") as f:
                f.write(render(s, theme, mobile))
            print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
