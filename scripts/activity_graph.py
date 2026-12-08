"""Gera um gráfico de contribuições dos últimos 31 dias em SVG (sem dependências).

Uso: GH_TOKEN=... GH_USER=jwsallesbr python3 activity_graph.py saida.svg
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

DAYS = 31
W, H = 1000, 300
PAD_L, PAD_R, PAD_T, PAD_B = 55, 25, 55, 45
BG, LINE, POINT, TEXT, GRID = "#0D1117", "#2AA889", "#FFFFFF", "#C9D1D9", "#21262D"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def fetch(user, token):
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=DAYS - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    body = json.dumps({
        "query": QUERY,
        "variables": {"login": user, "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                      "to": now.strftime("%Y-%m-%dT%H:%M:%SZ")},
    }).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "activity-graph"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit(f"Erro da API do GitHub: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    days.sort(key=lambda d: d["date"])
    return days[-DAYS:]


def merge_commits(user, token, days):
    """Completa o calendário com a contagem direta de commits (vê os privados
    mesmo com token fine-grained). Em cada dia fica o maior dos dois valores."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import commit_history
    commits = commit_history.commit_days(user, token)
    for d in days:
        d["contributionCount"] = max(d["contributionCount"], commits.get(d["date"], 0))
    return days


def render(user, days):
    counts = [d["contributionCount"] for d in days]
    top = max(max(counts), 4)
    step = max(1, -(-top // 4))  # arredonda para cima
    ymax = step * 4
    pw, ph = W - PAD_L - PAD_R, H - PAD_T - PAD_B
    n = len(days)

    def x(i):
        return PAD_L + (pw * i / (n - 1) if n > 1 else pw / 2)

    def y(v):
        return PAD_T + ph - ph * v / ymax

    pts = [(x(i), y(c)) for i, c in enumerate(counts)]
    line = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    area = f"{PAD_L:.1f},{PAD_T + ph:.1f} {line} {pts[-1][0]:.1f},{PAD_T + ph:.1f}"

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        f'<rect width="100%" height="100%" rx="6" fill="{BG}"/>',
        f'<text x="{W / 2}" y="32" fill="{LINE}" font-family="Segoe UI,Ubuntu,sans-serif" '
        f'font-size="20" font-weight="600" text-anchor="middle">'
        f'{escape(user)}\'s Contribution Graph</text>',
    ]
    for k in range(5):
        v = step * k
        gy = y(v)
        out.append(f'<line x1="{PAD_L}" y1="{gy:.1f}" x2="{W - PAD_R}" y2="{gy:.1f}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{PAD_L - 10}" y="{gy + 4:.1f}" fill="{TEXT}" font-size="12" '
                   f'font-family="Segoe UI,Ubuntu,sans-serif" text-anchor="end">{v}</text>')
    for i, d in enumerate(days):
        out.append(f'<text x="{x(i):.1f}" y="{PAD_T + ph + 20}" fill="{TEXT}" font-size="11" '
                   f'font-family="Segoe UI,Ubuntu,sans-serif" text-anchor="middle">'
                   f'{int(d["date"][8:10])}</text>')
    out.append(f'<text x="{W / 2}" y="{H - 6}" fill="{TEXT}" font-size="12" '
               f'font-family="Segoe UI,Ubuntu,sans-serif" text-anchor="middle">Dias</text>')
    out.append(f'<polygon points="{area}" fill="{LINE}" fill-opacity="0.25"/>')
    out.append(f'<polyline points="{line}" fill="none" stroke="{LINE}" stroke-width="2" '
               f'stroke-linejoin="round"/>')
    for (px, py), d, c in zip(pts, days, counts):
        out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="{POINT}">'
                   f'<title>{d["date"]}: {c} contribuições</title></circle>')
    out.append("</svg>")
    return "\n".join(out)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("uso: activity_graph.py saida.svg")
    user = os.environ.get("GH_USER", "jwsallesbr")
    token = os.environ["GH_TOKEN"]
    svg = render(user, merge_commits(user, token, fetch(user, token)))
    os.makedirs(os.path.dirname(sys.argv[1]) or ".", exist_ok=True)
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        f.write(svg)

    # Troféus: gerados na mesma execução, na mesma pasta do gráfico.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import trophies
    trophies.write(user, token, os.path.join(os.path.dirname(sys.argv[1]) or ".", "trophies.svg"))


if __name__ == "__main__":
    main()
