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
# Só as categorias listadas aqui viram troféus (Seguidores, PRs e Issues foram removidos).
THRESHOLDS = {
    "Stars": [2000, 700, 200, 100, 50, 30, 10, 1],
    "Commits": [4000, 2000, 1000, 500, 200, 100, 10, 1],
    "Repositories": [50, 45, 40, 35, 30, 20, 10, 1],
    "Experience": [20, 15, 10, 7, 5, 3, 1, 0.1],
}
LABELS = {
    "Stars": "Stars", "Commits": "Commits", "Followers": "Seguidores",
    "Repositories": "Repositórios", "PullRequests": "Pull Requests",
    "Issues": "Issues", "Experience": "Experiência",
}
# Ícones 16x16 (traços simples, desenhados em volta de 0,0).
ICONS = {
    "Stars": '<path d="M0,-7 L2.1,-2.3 L7,-1.9 L3.3,1.5 L4.3,6.5 L0,3.9 L-4.3,6.5 L-3.3,1.5 L-7,-1.9 L-2.1,-2.3 Z"/>',
    "Commits": '<circle r="3"/><line x1="-8" y1="0" x2="-3" y2="0"/><line x1="3" y1="0" x2="8" y2="0"/>',
    "Followers": '<circle cx="0" cy="-3" r="3"/><path d="M-6,7 C-6,1 6,1 6,7"/>',
    "Repositories": '<path d="M-5,-7 H5 V7 H-3 A2,2 0 0 1 -5,5 Z"/><line x1="-5" y1="4" x2="5" y2="4"/>',
    "PullRequests": '<circle cx="-4" cy="-5" r="2"/><circle cx="-4" cy="5" r="2"/><circle cx="4" cy="5" r="2"/><line x1="-4" y1="-3" x2="-4" y2="3"/><path d="M4,3 V-3 H0"/>',
    "Issues": '<circle r="6.5"/><circle r="1.2"/>',
    "Experience": '<circle r="6.5"/><path d="M0,-4 V0 L3,2"/>',
}
TIERS = {  # cor principal, cor clara do gradiente
    "S": ("#F2C94C", "#FFE8A3"),
    "A": ("#2AA889", "#7EE0C3"),
    "B": ("#58A6FF", "#A5CDFF"),
    "C": ("#8B949E", "#C9D1D9"),
    "?": ("#30363D", "#484F58"),
}
BG, CARD, BORDER, TEXT, MUTED = "#0D1117", "#161B22", "#21262D", "#E6EDF3", "#8B949E"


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
    graphql_commits = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
    # Contagem direta por repositório: inclui privados mesmo com token fine-grained.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import commit_history
    rest_commits = sum(commit_history.commit_days(user, token).values())
    return {
        "Stars": sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
        "Commits": max(graphql_commits, rest_commits),
        "Followers": u["followers"]["totalCount"],
        "Repositories": u["repositories"]["totalCount"],
        "PullRequests": u["pullRequests"]["totalCount"],
        "Issues": u["issues"]["totalCount"],
        "Experience": years,
    }


def rank_of(key, value):
    for idx, (rank, minimum) in enumerate(zip(RANKS, THRESHOLDS[key])):
        if value >= minimum:
            return rank, idx
    return "?", len(RANKS)


def progress(key, value, idx):
    """Fração do caminho até o próximo rank (1.0 no topo)."""
    t = THRESHOLDS[key]
    if idx == 0:
        return 1.0
    lo = t[idx] if idx < len(t) else 0
    hi = t[idx - 1]
    return max(0.0, min(1.0, (value - lo) / (hi - lo))) if hi > lo else 1.0


def fmt(key, value):
    if key == "Experience":
        return f"{value:.1f} anos".replace(".", ",")
    return f"{value / 1000:.1f}k".replace(".", ",") if value >= 1000 else str(int(value))


def trophy(cx, color, light, gid, locked):
    """Taça desenhada em volta de (cx, 0)."""
    fill = f"url(#{gid})"
    op = ' opacity="0.55"' if locked else ""
    return (
        f'<g transform="translate({cx},0)"{op}>'
        f'<path d="M-17,-22 H17 V-8 A17,17 0 0 1 -17,-8 Z" fill="{fill}"/>'  # copa
        f'<path d="M-17,-18 H-24 V-12 A9,9 0 0 0 -15,-3" fill="none" stroke="{color}" stroke-width="3"/>'
        f'<path d="M17,-18 H24 V-12 A9,9 0 0 1 15,-3" fill="none" stroke="{color}" stroke-width="3"/>'
        f'<rect x="-3" y="8" width="6" height="7" fill="{color}"/>'  # haste
        f'<rect x="-12" y="15" width="24" height="5" rx="1.5" fill="{color}"/>'  # base
        f'<path d="M-11,-19 H-6 V-9 A9,9 0 0 1 -11,-12 Z" fill="#FFFFFF" fill-opacity="0.25"/>'  # brilho
        "</g>"
    )


def render(stats):
    cw, ch, gap = 112, 150, 10
    keys = list(THRESHOLDS)
    w = len(keys) * cw + (len(keys) - 1) * gap
    font = 'font-family="Segoe UI,Ubuntu,sans-serif"'
    defs, body = [], []
    for i, key in enumerate(keys):
        value = stats[key]
        rank, idx = rank_of(key, value)
        color, light = TIERS[rank[0]]
        locked = rank == "?"
        x = i * (cw + gap)
        cx = x + cw / 2
        gid = f"g{i}"
        defs.append(f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
                    f'<stop offset="0" stop-color="{light}"/><stop offset="1" stop-color="{color}"/>'
                    f'</linearGradient>')
        top = idx <= 2  # SSS, SS, S ganham brilho extra
        body.append(f'<rect x="{x + 0.5}" y="0.5" width="{cw - 1}" height="{ch - 1}" rx="10" '
                    f'fill="{CARD}" stroke="{color if top else BORDER}"'
                    f'{" stroke-opacity=\"0.8\"" if top else ""}/>')
        # faixa de cor no topo
        body.append(f'<rect x="{x + 10}" y="0.5" width="{cw - 20}" height="3" rx="1.5" '
                    f'fill="{color}" opacity="{0.25 if locked else 0.9}"/>')
        body.append(f'<g transform="translate(0,44)">{trophy(cx, color, light, gid, locked)}</g>')
        label = "—" if locked else rank
        body.append(f'<text x="{cx}" y="44" fill="{BG if not locked else MUTED}" {font} '
                    f'font-size="{13 if len(label) < 3 else 10}" font-weight="800" '
                    f'text-anchor="middle">{label}</text>')
        # ícone + título, centralizados juntos
        tw = len(LABELS[key]) * 6.9
        gx = cx - (14 + 5 + tw) / 2
        body.append(f'<g transform="translate({gx + 7:.1f},85)" fill="none" stroke="{MUTED}" '
                    f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
                    f'<g transform="scale(0.85)">{ICONS[key]}</g></g>')
        body.append(f'<text x="{gx + 19:.1f}" y="89" fill="{TEXT}" {font} font-size="12" '
                    f'font-weight="600">{escape(LABELS[key])}</text>')
        body.append(f'<text x="{cx}" y="110" fill="{TEXT if not locked else MUTED}" {font} '
                    f'font-size="16" font-weight="700" text-anchor="middle">'
                    f'{escape(fmt(key, value))}</text>')
        # barra de progresso até o próximo rank
        bw = cw - 28
        pw = bw * progress(key, value, idx)
        body.append(f'<rect x="{x + 14}" y="124" width="{bw}" height="5" rx="2.5" fill="{BORDER}"/>')
        if pw > 0:
            body.append(f'<rect x="{x + 14}" y="124" width="{pw:.1f}" height="5" rx="2.5" '
                        f'fill="url(#{gid})"/>')
        nxt = "máximo" if idx == 0 else f"próx.: {RANKS[idx - 1]}"
        body.append(f'<text x="{cx}" y="142" fill="{MUTED}" {font} font-size="9.5" '
                    f'text-anchor="middle">{nxt}</text>')
    return "\n".join(
        [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{ch}" viewBox="0 0 {w} {ch}">',
         "<defs>" + "".join(defs) + "</defs>"] + body + ["</svg>"])


def write(user, token, path):
    svg = render(fetch(user, token))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("uso: trophies.py saida.svg")
    write(os.environ.get("GH_USER", "jwsallesbr"), os.environ["GH_TOKEN"], sys.argv[1])
