"""Gera uma faixa de troféus do perfil em SVG (substitui github-profile-trophy.vercel.app).

Chamado por activity_graph.py; também pode rodar sozinho:
GH_TOKEN=... GH_USER=jwsallesbr python3 trophies.py saida.svg
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from xml.sax.saxutils import escape

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection { totalCommitContributions restrictedContributionsCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes { stargazerCount }
    }
  }
}
"""

RANKS = ["SSS", "SS", "S", "AAA", "AA", "A", "B", "C"]
# Limites mínimos para cada rank, na ordem de RANKS.
THRESHOLDS = {
    "Stars": [2000, 700, 200, 100, 50, 30, 10, 1],
    "Commits": [4000, 2000, 1000, 500, 200, 100, 10, 1],
    "Followers": [1000, 400, 200, 100, 50, 20, 10, 1],
    "Repositories": [50, 45, 40, 35, 30, 20, 10, 1],
    "PullRequests": [1000, 500, 200, 100, 50, 20, 10, 1],
    "Issues": [1000, 500, 200, 100, 50, 20, 10, 1],
    "Experience": [20, 15, 10, 7, 5, 3, 1, 0.1],
}
LABELS = {
    "Stars": "Stars", "Commits": "Commits", "Followers": "Followers",
    "Repositories": "Repositórios", "PullRequests": "Pull Requests",
    "Issues": "Issues", "Experience": "Experiência",
}
BG, BORDER, TEXT, MUTED = "#0D1117", "#21262D", "#C9D1D9", "#8B949E"
RANK_COLORS = {"S": "#FFD700", "A": "#2AA889", "B": "#58A6FF", "C": "#8B949E", "?": "#484F58"}


def fetch(user, token):
    body = json.dumps({"query": QUERY, "variables": {"login": user}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-trophies"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit(f"Erro da API do GitHub: {data['errors']}")
    u = data["data"]["user"]
    created = datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    years = (datetime.now(timezone.utc) - created).days / 365.25
    cc = u["contributionsCollection"]
    return {
        "Stars": sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
        "Commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "Followers": u["followers"]["totalCount"],
        "Repositories": u["repositories"]["totalCount"],
        "PullRequests": u["pullRequests"]["totalCount"],
        "Issues": u["issues"]["totalCount"],
        "Experience": years,
    }


def rank_of(key, value):
    for rank, minimum in zip(RANKS, THRESHOLDS[key]):
        if value >= minimum:
            return rank
    return "?"


def fmt(key, value):
    if key == "Experience":
        return f"{value:.1f} anos"
    return f"{value / 1000:.1f}k" if value >= 1000 else str(int(value))


def render(stats):
    cw, ch, gap = 110, 110, 10
    keys = list(THRESHOLDS)
    w = len(keys) * cw + (len(keys) - 1) * gap
    font = 'font-family="Segoe UI,Ubuntu,sans-serif"'
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{ch}" '
           f'viewBox="0 0 {w} {ch}">']
    for i, key in enumerate(keys):
        x = i * (cw + gap)
        rank = rank_of(key, stats[key])
        color = RANK_COLORS[rank[0]]
        cx = x + cw / 2
        out += [
            f'<rect x="{x + 0.5}" y="0.5" width="{cw - 1}" height="{ch - 1}" rx="8" '
            f'fill="{BG}" stroke="{BORDER}"/>',
            # medalha
            f'<circle cx="{cx}" cy="36" r="22" fill="{color}" fill-opacity="0.15" '
            f'stroke="{color}" stroke-width="2"/>',
            f'<text x="{cx}" y="{43 if len(rank) < 3 else 41}" fill="{color}" {font} '
            f'font-size="{20 if len(rank) < 3 else 15}" font-weight="700" '
            f'text-anchor="middle">{rank}</text>',
            f'<text x="{cx}" y="78" fill="{TEXT}" {font} font-size="12" font-weight="600" '
            f'text-anchor="middle">{escape(LABELS[key])}</text>',
            f'<text x="{cx}" y="96" fill="{MUTED}" {font} font-size="11" '
            f'text-anchor="middle">{escape(fmt(key, stats[key]))}</text>',
        ]
    out.append("</svg>")
    return "\n".join(out)


def write(user, token, path):
    svg = render(fetch(user, token))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("uso: trophies.py saida.svg")
    write(os.environ.get("GH_USER", "jwsallesbr"), os.environ["GH_TOKEN"], sys.argv[1])
