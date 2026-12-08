"""Conta os commits do usuário repositório por repositório (API REST).

O calendário de contribuições da API GraphQL não mostra atividade privada para
tokens fine-grained. Esta contagem direta funciona com um token somente leitura
(Contents: Read + Metadata: Read) e inclui os repositórios privados.
"""
import json
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo("America/Sao_Paulo")
except Exception:  # sem base de fusos: usa o deslocamento fixo de Brasília
    LOCAL_TZ = timezone(timedelta(hours=-3))

_cache = {}


def _get(url, token):
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "profile-cards",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r), r.headers.get("Link", "")


def _paginate(url, token):
    while url:
        data, link = _get(url, token)
        yield from data
        url = None
        for part in link.split(","):
            if 'rel="next"' in part:
                url = part[part.find("<") + 1:part.find(">")]


def commit_days(user, token, days=365):
    """Retorna um Counter {data local 'AAAA-MM-DD': nº de commits} do período."""
    key = (user, days)
    if key in _cache:
        return _cache[key]
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    counts = Counter()
    seen = set()
    try:
        repos = list(_paginate(
            "https://api.github.com/user/repos?affiliation=owner&per_page=100", token))
    except urllib.error.HTTPError:
        repos = []  # token sem acesso a /user (ex.: GITHUB_TOKEN padrão)
    for repo in repos:
        if repo.get("fork") or repo.get("size", 0) == 0:
            continue
        url = (f"https://api.github.com/repos/{repo['full_name']}/commits"
               f"?author={user}&since={since}&per_page=100")
        try:
            for c in _paginate(url, token):
                if c["sha"] in seen:
                    continue
                seen.add(c["sha"])
                stamp = c["commit"]["author"]["date"]
                when = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(LOCAL_TZ)
                counts[when.date().isoformat()] += 1
        except urllib.error.HTTPError as e:
            if e.code not in (404, 409):  # 409 = repositório vazio
                raise
    _cache[key] = counts
    return counts
