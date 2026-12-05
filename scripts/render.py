#!/usr/bin/env python3
"""Draws the terminal-style profile cards (assets/contributions.svg, assets/whoami.svg).

Reads only totals from the GitHub GraphQL API: the contribution calendar and counts.
No repository names, titles or code are read or written.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

LOGIN = os.environ.get("PROFILE_LOGIN", "Raj9914")
TOKEN = os.environ["GH_TOKEN"]
OUT = sys.argv[1] if len(sys.argv) > 1 else "assets"

QUERY = """query($login:String!){ user(login:$login){
  contributionsCollection{
    totalCommitContributions totalPullRequestContributions
    totalPullRequestReviewContributions totalIssueContributions restrictedContributionsCount
    contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } }
  } } }"""

BG, PANEL, BORDER, DIM, TEXT, GREEN = "#0d1117", "#161b22", "#30363d", "#7d8590", "#e6edf3", "#3fb950"
SHADES = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors'][0].get('message')}")
    return data["data"]["user"]["contributionsCollection"]


def shade(n, top):
    if n == 0:
        return SHADES[0]
    return SHADES[min(4, 1 + int(3 * n / max(top, 1)))]


def window(w, h, title, inner):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">'
            f'<rect width="{w}" height="{h}" rx="10" fill="{BG}" stroke="{BORDER}"/>'
            f'<circle cx="18" cy="16" r="5" fill="#ff5f56"/><circle cx="34" cy="16" r="5" fill="#ffbd2e"/><circle cx="50" cy="16" r="5" fill="#27c93f"/>'
            f'<text x="{w/2}" y="20" fill="{DIM}" font-size="12" text-anchor="middle">{escape(title)}</text>{inner}</svg>')


def prompt(x, y, cmd):
    return (f'<text x="{x}" y="{y}" font-size="14" font-weight="700"><tspan fill="{GREEN}">{LOGIN.lower()}@github</tspan>'
            f'<tspan fill="{DIM}"> ~ $ </tspan><tspan fill="{TEXT}">{escape(cmd)}</tspan></text>')


def streaks(days):
    today = dt.date.today()
    counts = [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for d in days]
    counts = [c for c in counts if c[0] <= today]
    longest = run = 0
    for _, n in counts:
        run = run + 1 if n else 0
        longest = max(longest, run)
    current = 0
    for i, (day, n) in enumerate(reversed(counts)):
        if n:
            current += 1
        elif i == 0:  # today with nothing yet does not break the streak
            continue
        else:
            break
    return current, longest


def contributions_svg(cal):
    weeks = cal["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    top = sorted(d["contributionCount"] for d in days)[int(len(days) * 0.95)] or 1
    cell, gap, x0, y0 = 13, 3, 52, 78
    parts = [prompt(24, 52, "./contributions.sh")]
    last_month = None
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            date = dt.date.fromisoformat(d["date"])
            x, y = x0 + wi * (cell + gap), y0 + ((date.weekday() + 1) % 7) * (cell + gap)
            parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{shade(d["contributionCount"], top)}">'
                         f'<title>{d["date"]}: {d["contributionCount"]}</title></rect>')
        first = dt.date.fromisoformat(w["contributionDays"][0]["date"])
        if first.month != last_month and first.day <= 7:
            parts.append(f'<text x="{x0 + wi * (cell + gap)}" y="{y0 - 8}" fill="{DIM}" font-size="11">{first.strftime("%b")}</text>')
            last_month = first.month
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        parts.append(f'<text x="20" y="{y0 + row * (cell + gap) + 11}" fill="{DIM}" font-size="11">{label}</text>')
    w = x0 + len(weeks) * (cell + gap) + 20
    total = cal["contributionCalendar"]["totalContributions"]
    yb = y0 + 7 * (cell + gap) + 22
    parts.append(f'<text x="24" y="{yb}" fill="{TEXT}" font-size="13"><tspan fill="{GREEN}">✔</tspan> {total:,} contributions in the last year</text>')
    lx = w - 20 - 5 * 16
    parts.append(f'<text x="{lx - 34}" y="{yb}" fill="{DIM}" font-size="11">less</text>')
    parts += [f'<rect x="{lx + i * 16}" y="{yb - 11}" width="12" height="12" rx="2" fill="{c}"/>' for i, c in enumerate(SHADES)]
    parts.append(f'<text x="{lx + 84}" y="{yb}" fill="{DIM}" font-size="11">more</text>')
    return window(w + 30, yb + 22, f"{LOGIN.lower()}@github: ~", "".join(parts))


def whoami_svg(cal):
    days = [d for w in cal["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    total = cal["contributionCalendar"]["totalContributions"]
    current, longest = streaks(days)
    active = sum(1 for d in days if d["contributionCount"])
    best = max(days, key=lambda d: d["contributionCount"])
    tiles = [
        ("contributions / yr", f"{total:,}"),
        ("pull requests", f"{cal['totalPullRequestContributions']:,}"),
        ("commits", f"{cal['totalCommitContributions']:,}"),
        ("reviews", f"{cal['totalPullRequestReviewContributions']:,}"),
        ("current streak", f"{current} d"),
        ("longest streak", f"{longest} d"),
        ("avg / active day", f"{total / max(active, 1):.1f}"),
        ("best day", f"{best['contributionCount']}"),
    ]
    W, tw, th = 900, 198, 70
    parts = [prompt(24, 52, "whoami --stats")]
    for i, (label, value) in enumerate(tiles):
        x, y = 24 + (i % 4) * (tw + 14), 72 + (i // 4) * (th + 12)
        parts.append(f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="6" fill="{PANEL}" stroke="{BORDER}"/>'
                     f'<text x="{x + 12}" y="{y + 22}" fill="{DIM}" font-size="11">{escape(label)}</text>'
                     f'<text x="{x + 12}" y="{y + 54}" fill="{GREEN if i in (0, 4) else TEXT}" font-size="26" font-weight="700">{value}</text>')
    # contributions per month, last 12 months
    months = {}
    for d in days:
        key = d["date"][:7]
        months[key] = months.get(key, 0) + d["contributionCount"]
    keys = sorted(months)[-12:]
    top = max(months[k] for k in keys) or 1
    by, bh = 72 + 2 * (th + 12) + 30, 120
    parts.append(f'<text x="24" y="{by}" fill="{DIM}" font-size="12">contributions per month</text>')
    bw = (W - 48) / len(keys)
    for i, k in enumerate(keys):
        h = max(2, bh * months[k] / top)
        x = 24 + i * bw
        parts.append(f'<rect x="{x + 6:.1f}" y="{by + 14 + bh - h:.1f}" width="{bw - 12:.1f}" height="{h:.1f}" rx="2" fill="{GREEN}" opacity="{0.45 + 0.55 * months[k] / top:.2f}">'
                     f'<title>{k}: {months[k]}</title></rect>'
                     f'<text x="{x + bw / 2:.1f}" y="{by + bh + 30}" fill="{DIM}" font-size="10" text-anchor="middle">{dt.date.fromisoformat(k + "-01").strftime("%b")}</text>')
    note = f"updated {dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC · totals only, private work counted anonymously"
    parts.append(f'<text x="24" y="{by + bh + 54}" fill="{DIM}" font-size="10">{note}</text>')
    return window(W, by + bh + 70, f"{LOGIN.lower()}@github: ~", "".join(parts))


def main():
    cal = fetch()
    os.makedirs(OUT, exist_ok=True)
    for name, svg in (("contributions.svg", contributions_svg(cal)), ("whoami.svg", whoami_svg(cal))):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(svg)
    print("rendered", OUT)


if __name__ == "__main__":
    main()
