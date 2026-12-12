"""Collect public GitHub profiles located in Honduras.

Only the Python standard library is used. The token comes from GITHUB_TOKEN.
Profiles are cached in data/profiles.json and refreshed when older than
--max-age-days, so a run can stop at --budget and continue next time.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .places import SEARCH_TERMS, city_of

API = "https://api.github.com"
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PROFILES = DATA / "profiles.json"
EXCLUDE = DATA / "exclude.txt"

# GitHub search returns at most 1000 results per query, so big queries are
# split by account creation date.
YEAR_SLICES = [
    ("2008-01-01", "2013-12-31"),
    ("2014-01-01", "2016-12-31"),
    ("2017-01-01", "2018-12-31"),
    ("2019-01-01", "2019-12-31"),
    ("2020-01-01", "2020-12-31"),
    ("2021-01-01", "2021-12-31"),
    ("2022-01-01", "2022-12-31"),
    ("2023-01-01", "2023-12-31"),
    ("2024-01-01", "2024-12-31"),
    ("2025-01-01", "2030-12-31"),
]

BATCH = 8

USER_FIELDS = """
  login name avatarUrl bio location company websiteUrl createdAt
  followers { totalCount }
  repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 50,
               orderBy: {field: STARGAZERS, direction: DESC}) {
    totalCount
    nodes { name description stargazerCount forkCount primaryLanguage { name } pushedAt }
  }
  pullRequests(states: MERGED, first: 100, orderBy: {field: CREATED_AT, direction: DESC}) {
    totalCount
    nodes { mergedAt repository { nameWithOwner stargazerCount isPrivate owner { login } primaryLanguage { name } } }
  }
  contributionsCollection { totalPullRequestReviewContributions }
"""


def token() -> str:
    tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if not tok:
        sys.exit("GITHUB_TOKEN is not set")
    return tok


def request(url: str, body: dict | None = None, tries: int = 4) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {token()}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "devs-honduras",
        },
    )
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as err:
            if err.code in (403, 429, 502, 503, 504) and attempt < tries - 1:
                wait = 60
                reset = err.headers.get("x-ratelimit-reset")
                if err.headers.get("x-ratelimit-remaining") == "0" and reset:
                    wait = max(1, int(reset) - int(time.time()) + 2)
                print(f"  HTTP {err.code}, waiting {wait}s", file=sys.stderr)
                time.sleep(min(wait, 900))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < tries - 1:
                time.sleep(10)
                continue
            raise
    raise RuntimeError("unreachable")


def search_query(q: str) -> tuple[set[str], int]:
    """Logins for one search query (up to 1000) and GitHub's total count."""
    logins: set[str] = set()
    total = 0
    page = 1
    while page <= 10:
        params = urllib.parse.urlencode({"q": q, "per_page": 100, "page": page})
        res = request(f"{API}/search/users?{params}")
        total = res.get("total_count", 0)
        items = res.get("items", [])
        logins.update(i["login"] for i in items if i.get("type") == "User")
        time.sleep(2.2)  # the search API allows 30 requests per minute
        if len(items) < 100:
            break
        page += 1
    return logins, total


def search_logins() -> set[str]:
    """Logins of users whose profile location names Honduras or one of its cities."""
    logins: set[str] = set()
    for term in SEARCH_TERMS:
        base = f'location:"{term}" repos:>=1'
        found, total = search_query(base)
        if total > len(found) and total > 1000:
            # Over the 1000 cap: split by account creation date.
            for start, end in YEAR_SLICES:
                found |= search_query(f"{base} created:{start}..{end}")[0]
        logins |= found
        print(f"  {term}: {len(logins)} logins so far", file=sys.stderr)
    return logins


class BatchError(RuntimeError):
    """GraphQL answered, but not with usable data (rate limit, server error)."""


def fetch_batch(logins: list[str]) -> dict[str, dict | None]:
    """Profiles by login. None means GitHub says the account does not exist.

    Any other GraphQL error raises BatchError, so a rate limit that comes back
    as HTTP 200 never looks like a deleted account."""
    parts = [f"u{i}: user(login: {json.dumps(l)}) {{ {USER_FIELDS} }}" for i, l in enumerate(logins)]
    res = request(f"{API}/graphql", {"query": "query {" + "\n".join(parts) + "}"})
    data = res.get("data")
    errors = res.get("errors") or []
    if data is None or any(err.get("type") != "NOT_FOUND" for err in errors):
        kinds = sorted({str(err.get("type")) for err in errors}) or ["no data"]
        raise BatchError(", ".join(kinds))
    missing = {err["path"][0] for err in errors if err.get("path")}
    out = {}
    for i, login in enumerate(logins):
        user = data.get(f"u{i}")
        if user is None and f"u{i}" not in missing:
            raise BatchError(f"no data for {login}")
        out[login] = user
    return out


def slim(user: dict) -> dict:
    """Keep only what the site shows, so the cache stays small."""
    login = user["login"]
    repos = [
        {
            "name": r["name"],
            "description": (r.get("description") or "")[:200],
            "stars": r["stargazerCount"],
            "forks": r["forkCount"],
            "language": (r.get("primaryLanguage") or {}).get("name"),
            "pushed": (r.get("pushedAt") or "")[:10],
        }
        for r in user["repositories"]["nodes"]
    ]
    external: dict[str, dict] = {}
    for pr in user["pullRequests"]["nodes"]:
        repo = pr.get("repository")
        if not repo or repo.get("isPrivate") or repo["owner"]["login"].lower() == login.lower():
            continue
        entry = external.setdefault(
            repo["nameWithOwner"],
            {
                "repo": repo["nameWithOwner"],
                "stars": repo["stargazerCount"],
                "language": (repo.get("primaryLanguage") or {}).get("name"),
                "merged": 0,
                "last": "",
            },
        )
        entry["merged"] += 1
        entry["last"] = max(entry["last"], (pr.get("mergedAt") or "")[:10])
    return {
        "login": login,
        "name": user.get("name") or "",
        "avatar": user["avatarUrl"],
        "bio": (user.get("bio") or "")[:300],
        "location": user.get("location") or "",
        "city": city_of(user.get("location") or ""),
        "company": user.get("company") or "",
        "website": user.get("websiteUrl") or "",
        "created": user["createdAt"][:10],
        "followers": user["followers"]["totalCount"],
        "public_repos": user["repositories"]["totalCount"],
        "repos": repos,
        "merged_prs_total": user["pullRequests"]["totalCount"],
        "external": sorted(external.values(), key=lambda e: (-e["stars"], e["repo"])),
        "reviews_last_year": user["contributionsCollection"]["totalPullRequestReviewContributions"],
    }


def load_excluded() -> set[str]:
    if not EXCLUDE.exists():
        return set()
    return {
        line.strip().lower()
        for line in EXCLUDE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def save(cache: dict) -> None:
    PROFILES.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--budget", type=int, default=4000, help="most profiles to refresh in this run")
    ap.add_argument("--max-age-days", type=int, default=6)
    ap.add_argument("--skip-search", action="store_true", help="only refresh cached profiles")
    args = ap.parse_args()

    DATA.mkdir(exist_ok=True)
    cache: dict[str, dict] = json.loads(PROFILES.read_text(encoding="utf-8")) if PROFILES.exists() else {}
    excluded = load_excluded()

    if args.skip_search:
        logins = set(cache)
    else:
        print("searching users", file=sys.stderr)
        logins = search_logins()
    logins = {l for l in logins if l.lower() not in excluded}

    # Profiles that left the search (moved, renamed, opted out) leave the site.
    cache = {l: p for l, p in cache.items() if l in logins}

    now = dt.datetime.now(dt.timezone.utc)
    cutoff = (now - dt.timedelta(days=args.max_age_days)).isoformat()
    stale = sorted(logins, key=lambda l: cache.get(l, {}).get("fetched", ""))
    stale = [l for l in stale if cache.get(l, {}).get("fetched", "") < cutoff][: args.budget]
    print(f"{len(logins)} profiles, refreshing {len(stale)}", file=sys.stderr)

    for i in range(0, len(stale), BATCH):
        chunk = stale[i : i + BATCH]
        try:
            users = fetch_batch(chunk)
        except (BatchError, urllib.error.URLError, TimeoutError, ConnectionError) as err:
            # Keep the cached profiles as they are; they are retried next run.
            print(f"  batch failed ({err}), keeping {chunk} as cached", file=sys.stderr)
            continue
        for login, user in users.items():
            if user is None:
                cache.pop(login, None)
                continue
            profile = slim(user)
            if profile["city"] is None:
                # The location does not point to Honduras (another country's
                # El Progreso, for example). Remember it so it is not fetched
                # again every run; the site leaves it out.
                profile = {"login": login, "skip": True}
            profile["fetched"] = now.isoformat()
            cache[login] = profile
        if (i // BATCH) % 25 == 0:
            print(f"  {i + len(chunk)}/{len(stale)}", file=sys.stderr)
            save(cache)

    save(cache)
    print(f"saved {len(cache)} profiles", file=sys.stderr)


if __name__ == "__main__":
    main()
