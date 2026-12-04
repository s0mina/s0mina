#!/usr/bin/env python3
"""Render assets/stats-{light,dark}.svg from public GitHub data (no third-party service).

Two fixed-colour files, picked by a <picture> element in the README, because
GitHub matches <picture> to the viewer's GitHub theme, while a media query
inside an SVG <img> only sees the OS theme.

Reads only public repos (privacy: PUBLIC) so private repo names or
languages can never end up on the card, whatever token runs it.
Needs GH_TOKEN in the environment (the workflow's built-in token is enough).
"""
import json
import os
import pathlib
import urllib.request
from html import escape

LOGIN = "s0mina"
ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
THEMES = {
    "light": {"main": "#1f2328", "muted": "#59636e"},
    "dark": {"main": "#f0f6fc", "muted": "#9198a1"},
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
      nodes { stargazerCount }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar { totalContributions }
    }
  }
}
"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={
            "Authorization": "bearer " + os.environ["GH_TOKEN"],
            "Content-Type": "application/json",
            "User-Agent": "profile-stats-card",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        raise SystemExit("GraphQL error: " + json.dumps(body["errors"]))
    return body["data"]["user"]


def render(user, main, muted):
    cc = user["contributionsCollection"]
    rows = [
        ("contributions (last year)", cc["contributionCalendar"]["totalContributions"]),
        ("commits", cc["totalCommitContributions"]),
        ("pull requests", cc["totalPullRequestContributions"]),
        ("issues", cc["totalIssueContributions"]),
        ("stars earned", sum(n["stargazerCount"] for n in user["repositories"]["nodes"])),
    ]
    w, top, step = 360, 74, 24
    h = top + step * len(rows) + 6
    lines = []
    for i, (label, value) in enumerate(rows):
        y = top + i * step
        lines.append(
            f'<text class="l" x="24" y="{y}">{escape(label)}</text>'
            f'<text class="v" x="{w - 24}" y="{y}" text-anchor="end">{value:,}</text>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub stats for {LOGIN}">
<style>
  text {{ font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; fill: {main}; }}
  .t {{ font-size: 16px; font-weight: 600; }}
  .s {{ font-size: 11px; fill: {muted}; }}
  .l {{ font-size: 13px; fill: {muted}; }}
  .v {{ font-size: 13px; font-weight: 600; }}
</style>
<text class="t" x="24" y="28">somina's github stats</text>
<text class="s" x="24" y="44">updated daily by a bot (not me)</text>
{''.join(lines)}
</svg>
"""


if __name__ == "__main__":
    ASSETS.mkdir(parents=True, exist_ok=True)
    user = fetch()
    for name, colours in THEMES.items():
        out = ASSETS / f"stats-{name}.svg"
        out.write_text(render(user, **colours))
        print(f"wrote assets/{out.name}")
