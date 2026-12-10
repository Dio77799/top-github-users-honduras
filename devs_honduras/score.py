"""Scores and rankings built from data/profiles.json.

Every number here is explained on the methodology page. Keep both in sync.
"""

from __future__ import annotations

import datetime as dt
import math
from collections import Counter, defaultdict

# Weights of the Impact score. They add up to 1.
WEIGHTS = {"contrib": 0.50, "build": 0.35, "reviews": 0.15}
# A pull request series into one repo stops counting after this many merges,
# so one busy repo cannot outweigh contributions across many projects.
MERGE_CAP = 25
HIDDEN_GEM_MAX_FOLLOWERS = 25
NEW_TALENT_YEARS = 2


def repo_weight(stars: int) -> float:
    """0 for a repo nobody starred, 1 at 9 stars, 2 at 99, 3 at 999, ..."""
    return math.log10(1 + max(0, stars))


def contrib_score(profile: dict) -> float:
    return sum(repo_weight(e["stars"]) * math.sqrt(min(e["merged"], MERGE_CAP)) for e in profile["external"])


def stars_total(profile: dict) -> int:
    return sum(r["stars"] for r in profile["repos"])


def percentiles(values: dict[str, float]) -> dict[str, float]:
    """Percentile among the profiles that have something in this part.

    Most profiles have 0 reviews or 0 stars. Ranking against everyone would put
    a handful of reviews at the 95th percentile, so zeros are left out: 0 stays
    0, the lowest value above 0 is close to 0 and the best value is 1."""
    nonzero = sorted(v for v in values.values() if v > 0)
    n = len(nonzero)
    out = {}
    for login, v in values.items():
        if v <= 0:
            out[login] = 0.0
            continue
        lo, hi = 0, n
        while lo < hi:  # first index with nonzero[i] > v
            mid = (lo + hi) // 2
            if nonzero[mid] <= v:
                lo = mid + 1
            else:
                hi = mid
        out[login] = lo / n
    return out


def languages(profile: dict) -> list[str]:
    """Main languages, weighted by stars on own repos plus merged contributions."""
    weight: Counter = Counter()
    for r in profile["repos"]:
        if r.get("language"):
            weight[r["language"]] += 1 + r["stars"]
    for e in profile["external"]:
        if e.get("language"):
            weight[e["language"]] += 2 * min(e["merged"], MERGE_CAP)
    return [lang for lang, _ in weight.most_common(3)]


def enrich(profiles: dict[str, dict], today: dt.date | None = None) -> list[dict]:
    """Profiles with their scores and ranks, best Impact first."""
    today = today or dt.date.today()
    people = [p for p in profiles.values() if not p.get("skip")]
    raw = {
        "contrib": {p["login"]: contrib_score(p) for p in people},
        "build": {p["login"]: math.log2(1 + stars_total(p)) for p in people},
        "reviews": {p["login"]: float(p["reviews_last_year"]) for p in people},
    }
    pct = {k: percentiles(v) for k, v in raw.items()}
    out = []
    for p in people:
        login = p["login"]
        q = dict(p)
        q["contrib"] = round(raw["contrib"][login], 2)
        q["stars_total"] = stars_total(p)
        q["external_merged"] = sum(e["merged"] for e in p["external"])
        q["external_repos"] = len([e for e in p["external"] if e["stars"] > 0])
        q["impact"] = round(100 * sum(WEIGHTS[k] * pct[k][login] for k in WEIGHTS), 1)
        q["languages"] = languages(p)
        q["new"] = (today - dt.date.fromisoformat(p["created"])).days <= 365 * NEW_TALENT_YEARS
        out.append(q)
    out.sort(key=lambda q: (-q["impact"], -q["contrib"], -q["stars_total"], q["login"].lower()))
    for i, q in enumerate(out, 1):
        q["rank"] = i
    return out


def rankings(people: list[dict], size: int = 100) -> dict[str, list[dict]]:
    def top(key, pred=lambda q: True):
        return sorted((q for q in people if pred(q) and key(q) > 0), key=lambda q: (-key(q), q["rank"]))[:size]

    return {
        "impact": top(lambda q: q["impact"]),
        "contrib": top(lambda q: q["contrib"]),
        "build": top(lambda q: q["stars_total"]),
        "reviews": top(lambda q: q["reviews_last_year"]),
        "gems": top(lambda q: q["impact"], lambda q: q["followers"] < HIDDEN_GEM_MAX_FOLLOWERS),
        "new": top(lambda q: q["impact"], lambda q: q["new"]),
        "followers": top(lambda q: q["followers"]),
    }


def top_projects(people: list[dict], size: int = 100) -> list[dict]:
    rows = [
        {**r, "owner": q["login"], "owner_name": q["name"]}
        for q in people
        for r in q["repos"]
        if r["stars"] > 0
    ]
    rows.sort(key=lambda r: (-r["stars"], -r["forks"], r["owner"].lower(), r["name"]))
    return rows[:size]


def destinations(people: list[dict], size: int = 100) -> list[dict]:
    """Outside projects that Honduran developers got pull requests merged into."""
    by_repo: dict[str, dict] = {}
    contributors: dict[str, set] = defaultdict(set)
    for q in people:
        for e in q["external"]:
            if e["stars"] <= 0:
                continue
            row = by_repo.setdefault(e["repo"], {"repo": e["repo"], "stars": e["stars"], "language": e.get("language"), "merged": 0})
            row["merged"] += e["merged"]
            contributors[e["repo"]].add(q["login"])
    rows = list(by_repo.values())
    for r in rows:
        r["people"] = sorted(contributors[r["repo"]], key=str.lower)
    rows.sort(key=lambda r: (-len(r["people"]), -r["stars"], r["repo"].lower()))
    return rows[:size]


def by_city(people: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for q in people:
        out[q["city"]].append(q)
    return dict(sorted(out.items(), key=lambda kv: -len(kv[1])))


def by_language(people: list[dict], min_people: int = 5) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for q in people:
        for lang in q["languages"]:
            out[lang].append(q)
    return {k: v for k, v in sorted(out.items(), key=lambda kv: -len(kv[1])) if len(v) >= min_people}
