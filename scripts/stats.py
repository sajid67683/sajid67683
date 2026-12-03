"""Draw the profile's stats and language cards as SVG (dark and light).

Runs daily in .github/workflows/profile.yml with the workflow's own GITHUB_TOKEN.
Local test:  GITHUB_TOKEN=$(gh auth token) python scripts/stats.py
"""
import json
import os
import sys
import urllib.request
from datetime import date, timedelta
from html import escape

LOGIN = os.environ.get("PROFILE_LOGIN", "sajid67683")
OUT = os.environ.get("OUT_DIR", "dist")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""

THEMES = {
    "dark": dict(bg="#0d1117", border="#30363d", title="#58a6ff", text="#c9d1d9", muted="#8b949e",
                 accent="#a371f7", track="#21262d"),
    "light": dict(bg="#ffffff", border="#d0d7de", title="#0969da", text="#1f2328", muted="#656d76",
                  accent="#8250df", track="#eaeef2"),
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def fetch():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GraphQL errors: {body['errors']}")
    return body["data"]["user"]


def streaks(days):
    """Current and longest daily streaks over the calendar's year."""
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, run)
    current = 0
    today = date.today().isoformat()
    for i, d in enumerate(reversed(days)):
        if d["contributionCount"] > 0:
            current += 1
        elif i == 0 and d["date"] == today:
            continue  # today isn't over yet
        else:
            break
    return current, longest


def card(width, height, theme, title, body):
    t = THEMES[theme]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">
<style>
  .t {{ font: 600 17px {FONT}; fill: {t['title']}; }}
  .l {{ font: 400 13px {FONT}; fill: {t['muted']}; }}
  .v {{ font: 700 15px {FONT}; fill: {t['text']}; }}
  .big {{ font: 800 34px {FONT}; fill: {t['text']}; }}
  .row {{ opacity: 0; animation: in .5s ease-out forwards; }}
  @keyframes in {{ from {{ opacity: 0; transform: translateX(-6px); }} to {{ opacity: 1; transform: none; }} }}
  @media (prefers-reduced-motion: reduce) {{ .row {{ animation: none; opacity: 1; }} }}
</style>
<rect x="0.5" y="0.5" rx="10" width="{width - 1}" height="{height - 1}" fill="{t['bg']}" stroke="{t['border']}"/>
<text x="24" y="36" class="t">{escape(title)}</text>
{body}
</svg>"""


def stats_svg(u, theme):
    t = THEMES[theme]
    c = u["contributionsCollection"]
    days = [d for w in c["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    current, longest = streaks(days)
    rows = [
        ("Public commits", c["totalCommitContributions"]),
        ("Private contributions", c["restrictedContributionsCount"]),
        ("Pull requests", c["totalPullRequestContributions"]),
        ("Public repositories", u["repositories"]["totalCount"]),
        ("Longest streak", f"{longest} days"),
    ]
    body = []
    for i, (label, value) in enumerate(rows):
        y = 70 + i * 25
        body.append(
            f'<g class="row" style="animation-delay:{i * 120}ms">'
            f'<circle cx="30" cy="{y - 4}" r="3.5" fill="{t["accent"]}"/>'
            f'<text x="44" y="{y}" class="l">{label}</text>'
            f'<text x="250" y="{y}" class="v" text-anchor="end">{value}</text></g>'
        )
    total = c["contributionCalendar"]["totalContributions"]
    # ring showing the current streak against the longest
    r, cx, cy = 52, 380, 112
    circ = 2 * 3.14159 * r
    frac = (current / longest) if longest else 0
    body.append(
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["track"]}" stroke-width="9"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["accent"]}" stroke-width="9" stroke-linecap="round" '
        f'stroke-dasharray="{circ * frac:.1f} {circ:.1f}" transform="rotate(-90 {cx} {cy})"/>'
        f'<text x="{cx}" y="{cy + 6}" class="big" text-anchor="middle">{total}</text>'
        f'<text x="{cx}" y="{cy + 26}" class="l" text-anchor="middle" style="font-size:11px">contributions</text>'
        f'<text x="{cx}" y="{cy + 76}" class="l" text-anchor="middle">current streak: {current} days</text>'
    )
    return card(495, 200, theme, "GitHub activity, past year", "\n".join(body))


def langs_svg(u, theme):
    t = THEMES[theme]
    sizes, colors = {}, {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            sizes[n] = sizes.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"] or t["muted"]
    total = sum(sizes.values()) or 1
    top = sorted(sizes.items(), key=lambda kv: -kv[1])[:6]
    other = total - sum(s for _, s in top)
    if other > 0:
        top.append(("Other", other))
        colors["Other"] = t["muted"]

    body = [f'<clipPath id="bar"><rect x="24" y="56" width="447" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">']
    x = 24.0
    for name, size in top:
        w = 447 * size / total
        body.append(f'<rect x="{x:.2f}" y="56" width="{w + 0.5:.2f}" height="10" fill="{colors[name]}"/>')
        x += w
    body.append("</g>")
    for i, (name, size) in enumerate(top):
        col, row = i % 2, i // 2
        x, y = 30 + col * 230, 98 + row * 26
        body.append(
            f'<g class="row" style="animation-delay:{i * 100}ms">'
            f'<circle cx="{x}" cy="{y - 4}" r="5" fill="{colors[name]}"/>'
            f'<text x="{x + 14}" y="{y}" class="v" style="font-weight:600;font-size:13px">{escape(name)}</text>'
            f'<text x="{x + 200}" y="{y}" class="l" text-anchor="end">{100 * size / total:.1f}%</text></g>'
        )
    return card(495, 200, theme, "Languages in public repositories", "\n".join(body))


def main():
    u = fetch()
    os.makedirs(OUT, exist_ok=True)
    for theme in THEMES:
        for name, fn in (("stats", stats_svg), ("langs", langs_svg)):
            path = os.path.join(OUT, f"{name}-{theme}.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(fn(u, theme))
            print("wrote", path)


if __name__ == "__main__":
    main()
