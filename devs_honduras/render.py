"""Build the static site in site/ from data/profiles.json."""

from __future__ import annotations

import argparse
import hashlib
import datetime as dt
import html
import json
import re
import shutil
import unicodedata
from pathlib import Path
from urllib.parse import quote

from . import score
from .collect import load_excluded

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
REPO_URL = "https://github.com/Dio77799/top-github-users-honduras"
DEFAULT_BASE = "https://dio77799.github.io/top-github-users-honduras/"
SITE_NAME = "Top GitHub Users Honduras"

TABS = [
    ("impact", "Impacto", "Mezcla de aportes a otros proyectos, estrellas propias y revisiones.", "impact"),
    ("contrib", "Aportes open source", "PRs fusionados en proyectos de otras personas, pesados por las estrellas del proyecto.", "contrib"),
    ("build", "Proyectos propios", "Estrellas en repos propios, sin contar forks.", "stars_total"),
    ("reviews", "Revisores", "Revisiones de código hechas en los últimos 12 meses.", "reviews_last_year"),
    ("gems", "Joyas ocultas", f"Mucho impacto y menos de {score.HIDDEN_GEM_MAX_FOLLOWERS} seguidores.", "impact"),
    ("new", "Talento nuevo", f"Cuentas creadas en los últimos {score.NEW_TALENT_YEARS} años.", "impact"),
]

METRIC_LABEL = {
    "impact": "Impacto",
    "contrib": "Aportes",
    "stars_total": "Estrellas",
    "reviews_last_year": "Revisiones",
    "followers": "Seguidores",
}

# One page per ranking, each answering a different search: who has most followers, who
# contributes to open source, who has the most starred projects, and so on. Every page has
# its own list, text and questions, so none of them repeats the home page.
RANKING_PAGES = [
    ("mas-seguidos.html", "followers", "followers",
     "Usuarios de GitHub más seguidos de Honduras",
     "Los desarrolladores hondureños con más seguidores en GitHub.",
     "Seguidores no es lo mismo que impacto: aquí está quién tiene más audiencia. El ranking principal ordena por lo que "
     "cada persona construye y aporta.",
     [("¿Quién es el usuario de GitHub con más seguidores en Honduras?",
       "Hoy es {top}, con {value} seguidores. La lista se actualiza cada lunes."),
      ("¿Por qué el ranking principal no ordena por seguidores?",
       "Porque los seguidores miden audiencia, no trabajo. El ranking principal mira PRs aceptados en proyectos ajenos, "
       "estrellas en proyectos propios y revisiones de código.")]),
    ("open-source.html", "contrib", "contrib",
     "Contribuidores open source de Honduras",
     "Desarrolladores de Honduras con más pull requests aceptados en proyectos open source de otras personas.",
     "Cuenta PRs fusionados en repos ajenos, con más peso cuando el proyecto tiene más estrellas. Los PRs a repos propios "
     "no suman aquí.",
     [("¿Quién aporta más al open source desde Honduras?",
       "Según los PRs fusionados en proyectos de otras personas, hoy es {top}. Puedes ver en qué proyectos aporta en su perfil."),
      ("¿Cómo empiezo a contribuir al open source?",
       "Busca issues con la etiqueta good first issue en proyectos que uses, comenta antes de empezar y sigue el "
       "CONTRIBUTING del repo. Cada PR que se fusione cuenta en este ranking.")]),
    ("mas-estrellas.html", "build", "stars_total",
     "Desarrolladores de Honduras con más estrellas en GitHub",
     "Programadores hondureños cuyos proyectos propios suman más estrellas en GitHub, sin contar forks.",
     "Suma las estrellas de los repos propios de cada persona. Los forks no cuentan.",
     [("¿Qué desarrollador de Honduras tiene más estrellas en GitHub?",
       "Hoy es {top}, con {value} estrellas en proyectos propios."),
      ("¿Cuáles son los proyectos open source más populares hechos en Honduras?",
       "Están en la página de proyectos, ordenados por estrellas.")]),
    ("revisores-de-codigo.html", "reviews", "reviews_last_year",
     "Revisores de código de Honduras en GitHub",
     "Desarrolladores de Honduras que más revisiones de código hicieron en GitHub en los últimos 12 meses.",
     "Revisar código es trabajo que casi nadie ve. Esta lista cuenta las revisiones de pull requests del último año.",
     [("¿Quién revisa más código en GitHub desde Honduras?",
       "En los últimos 12 meses, {top}, con {value} revisiones."),
      ("¿Por qué cuentan las revisiones?",
       "Porque mantener un proyecto también es revisar lo que otros envían. Pesan el 15% del impacto.")]),
    ("joyas-ocultas.html", "gems", "impact",
     "Programadores de Honduras por descubrir",
     "Desarrolladores hondureños con mucho impacto en GitHub y todavía pocos seguidores.",
     f"Impacto alto y menos de {score.HIDDEN_GEM_MAX_FOLLOWERS} seguidores: gente que vale la pena seguir antes que el resto.",
     [("¿Qué es una joya oculta en este ranking?",
       f"Una persona con impacto real y menos de {score.HIDDEN_GEM_MAX_FOLLOWERS} seguidores. Hoy encabeza la lista {{top}}."),
      ("¿Sirve para buscar talento en Honduras?",
       "Sí: cada perfil muestra en qué proyectos aporta y en qué lenguajes trabaja.")]),
    ("talento-nuevo.html", "new", "impact",
     "Talento nuevo de Honduras en GitHub",
     f"Desarrolladores de Honduras con cuentas de GitHub de menos de {score.NEW_TALENT_YEARS} años, ordenados por impacto.",
     f"Cuentas creadas en los últimos {score.NEW_TALENT_YEARS} años. Para estudiantes y gente que recién empieza.",
     [("¿Quiénes son los desarrolladores nuevos con más impacto en Honduras?",
       "Hoy encabeza la lista {top}."),
      ("Soy estudiante, ¿cómo aparezco?",
       "Escribe Honduras o tu ciudad en la ubicación de tu perfil y ten al menos un repo público. Entras el lunes siguiente.")]),
]


def e(text) -> str:
    return html.escape(str(text if text is not None else ""), quote=True)


def slug(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text)
    s = "".join(c for c in norm if not unicodedata.combining(c)).lower()
    s = s.replace("+", "plus").replace("#", "sharp")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "otro"


# Small inline icons instead of emoji or symbol characters.
STAR = ('<svg class="i-star" viewBox="0 0 16 16" width="14" height="14" role="img" aria-label="estrellas">'
        '<path d="M8 1.2l2 4.2 4.6.6-3.4 3.2.9 4.6L8 11.5l-4.1 2.3.9-4.6L1.4 6l4.6-.6z"/></svg>')
# The flag of Honduras as the site mark: turquoise, white, turquoise, and the
# five stars in an X on the white band (1:2, like the official flag).
MARK = ('<svg class="mark" viewBox="0 0 72 36" width="42" height="21" aria-hidden="true">'
        '<defs><path id="hn-star" d="M0.000,-1.000L0.225,-0.309L0.951,-0.309L0.363,0.118L0.588,0.809L0.000,0.382L-0.588,0.809L-0.363,0.118L-0.951,-0.309L-0.225,-0.309Z"/></defs>'
        '<rect width="72" height="36" class="mark-blue"/><rect y="12" width="72" height="12" fill="#ffffff"/>'
        '<g class="mark-stars"><use href="#hn-star" transform="translate(36 18) scale(2.8)"/><use href="#hn-star" transform="translate(26 14.8) scale(2.8)"/><use href="#hn-star" transform="translate(26 21.2) scale(2.8)"/><use href="#hn-star" transform="translate(46 14.8) scale(2.8)"/><use href="#hn-star" transform="translate(46 21.2) scale(2.8)"/></g></svg>')


def asset_version() -> str:
    """Short hash of the CSS and JS, added to their links so browsers never
    keep an old stylesheet after a redesign."""
    digest = hashlib.sha256()
    for name in ("style.css", "app.js"):
        digest.update((STATIC / name).read_bytes())
    return digest.hexdigest()[:10]


ASSET_VERSION = asset_version()


def ld_json(data) -> str:
    """JSON for a script tag. '<', '>' and '&' become escapes, so text like
    '</script>' or '<!--' inside a name cannot change how the tag parses."""
    text = json.dumps(data, ensure_ascii=False)
    return text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")


def avatar(url: str, size: int) -> str:
    return f"{url}{'&' if '?' in url else '?'}s={size}"


def fmt(n) -> str:
    if isinstance(n, float):
        return f"{n:,.1f}"
    return f"{n:,}"


class Site:
    def __init__(self, out: Path, base: str, people: list[dict], updated: str):
        self.out = out
        self.base = base if base.endswith("/") else base + "/"
        self.people = people
        self.updated = updated
        self.pages: list[str] = []
        self.with_page = {q["login"] for q in people if q["impact"] > 0}

    # ---------- helpers ----------

    def url(self, path: str) -> str:
        return self.base + path

    def rel(self, depth: int) -> str:
        return "../" * depth

    def write(self, path: str, body: str, *, title: str, description: str, depth: int,
              jsonld: dict | list | None = None, lang: str = "es", alternates: dict | None = None) -> None:
        canonical = self.url(path.removesuffix("index.html"))
        r = self.rel(depth)
        blocks = jsonld if isinstance(jsonld, list) else [jsonld] if jsonld else []
        ld = "".join(
            f'<script type="application/ld+json">{ld_json(b)}</script>' for b in blocks
        )
        alt = "".join(f'<link rel="alternate" hreflang="{k}" href="{e(v)}">' for k, v in (alternates or {}).items())
        page = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(canonical)}">
{alt}
<meta property="og:locale" content="{'es_HN' if lang == 'es' else 'en_US'}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(canonical)}">
<meta name="twitter:card" content="summary">
<link rel="icon" href="{r}favicon.svg" type="image/svg+xml">
<link rel="preload" href="{r}fonts/space-grotesk-latin-700-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{r}style.css?v={ASSET_VERSION}">
{ld}
</head>
<body>
<header class="top">
  <a class="brand" href="{r}index.html">{MARK}<span>{SITE_NAME}</span></a>
  <nav>
    <a href="{r}index.html">Rankings</a>
    <a href="{r}rankings.html">Todas las listas</a>
    <a href="{r}ciudades/index.html">Ciudades</a>
    <a href="{r}lenguajes/index.html">Lenguajes</a>
    <a href="{r}proyectos.html">Proyectos</a>
    <a href="{r}destinos.html">Dónde aportan</a>
    <a href="{r}metodologia.html">Cómo se calcula</a>
  </nav>
</header>
<main>
{body}
</main>
<footer>
  <p>Datos públicos de GitHub, actualizados el {e(self.updated)}. Código abierto en
  <a href="{REPO_URL}">GitHub</a>: <a href="{REPO_URL}/issues?q=is%3Aopen+label%3A%22good+first+issue%22">ayuda a mejorarlo</a>.
  ¿No quieres aparecer? <a href="{REPO_URL}/issues/new?template=remove-me.yml">Pide que te quitemos</a>.</p>
</footer>
<script src="{r}app.js?v={ASSET_VERSION}" defer></script>
</body>
</html>
"""
        target = self.out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page, encoding="utf-8")
        self.pages.append(path.removesuffix("index.html"))

    def person_link(self, q: dict, depth: int) -> str:
        label = e(q["name"] or q["login"])
        if q["login"] in self.with_page:
            return f'<a href="{self.rel(depth)}u/{quote(q["login"])}.html">{label}</a>'
        return f'<a href="https://github.com/{quote(q["login"])}" rel="nofollow">{label}</a>'

    def why(self, q: dict) -> str:
        """One line that says where the score comes from."""
        bits = []
        ext = [x for x in q["external"] if x["stars"] > 0][:2]
        if ext:
            bits.append("aportó a " + ", ".join(e(x["repo"]) for x in ext))
        if q["repos"] and q["repos"][0]["stars"] > 0:
            r = q["repos"][0]
            bits.append(f"creó {e(r['name'])} ({fmt(r['stars'])} estrellas)")
        if q["reviews_last_year"]:
            bits.append(f"{fmt(q['reviews_last_year'])} revisiones en el año")
        return " · ".join(bits)

    def table(self, rows: list[dict], metric: str, depth: int, numbered: bool = True) -> str:
        if not rows:
            return '<p class="empty">Todavía no hay nadie en esta lista.</p>'
        out = ['<ol class="board">' if numbered else '<ul class="board">']
        for q in rows:
            langs = "".join(f'<span class="tag">{e(l)}</span>' for l in q["languages"])
            out.append(
                f"""<li data-city="{e(q['city'])}" data-langs="{e(' '.join(q['languages']))}">
  <img src="{e(avatar(q['avatar'], 80))}" alt="" width="40" height="40" loading="lazy">
  <div class="who">
    <div class="name">{self.person_link(q, depth)} <span class="login">@{e(q['login'])}</span></div>
    <div class="meta">{e(q['city'])} {langs}</div>
    <div class="why">{self.why(q)}</div>
  </div>
  <div class="metric"><b>{fmt(q[metric])}</b><span>{METRIC_LABEL[metric]}</span></div>
</li>"""
            )
        out.append("</ol>" if numbered else "</ul>")
        return "\n".join(out)

    # ---------- pages ----------

    def ranking_pages(self, ranks: dict[str, list[dict]]) -> None:
        others = "".join(f'<li><a href="{path}">{e(title)}</a></li>' for path, _, _, title, *_ in RANKING_PAGES)
        for path, key, metric, title, description, hint, questions in RANKING_PAGES:
            rows = ranks.get(key, [])
            top = f"{rows[0]['name'] or rows[0]['login']} (@{rows[0]['login']})" if rows else "nadie todavía"
            value = fmt(rows[0][metric]) if rows else "0"
            qa = [(q, a.format(top=top, value=value)) for q, a in questions]
            faq = '<section class="faq"><h2>Preguntas frecuentes</h2>' + "".join(
                f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in qa) + "</section>"
            body = f"""
<h1>{e(title)}</h1>
<p class="sub">{e(description)} {fmt(len(rows))} perfiles, actualizado el {e(self.updated)}.</p>
<p class="hint">{e(hint)} <a href="metodologia.html">Cómo se calcula</a> · <a href="index.html">Ranking principal por impacto</a>.</p>
{self.table(rows, metric, 0)}
{faq}
<section><h2>Otras listas de Honduras en GitHub</h2><ul class="links">{others}</ul></section>
"""
            self.write(path, body, title=f"{title} | Top GitHub Users Honduras", description=description, depth=0,
                       jsonld=[{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                           {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]},
                           {"@context": "https://schema.org", "@type": "ItemList", "name": title, "itemListElement": [
                               {"@type": "ListItem", "position": i, "url": self.url(f"u/{quote(q['login'])}.html"),
                                "name": q["name"] or q["login"]} for i, q in enumerate(rows[:50], 1)]}])
        lista = "".join(f'<li><a href="{path}">{e(title)}</a>: {e(description)}</li>'
                        for path, _, _, title, description, *_ in RANKING_PAGES)
        self.write(
            "rankings.html",
            f"""<h1>Rankings de GitHub en Honduras</h1>
<p class="sub">Todas las listas de desarrolladores y programadores de Honduras en GitHub, cada una con su criterio.</p>
<ul class="links"><li><a href="index.html">Top GitHub users de Honduras por impacto</a>: el ranking principal.</li>{lista}
<li><a href="ciudades/index.html">Por ciudad</a>: Tegucigalpa, San Pedro Sula, La Ceiba y más.</li>
<li><a href="lenguajes/index.html">Por lenguaje</a>: Python, JavaScript, Java, Go y más.</li>
<li><a href="proyectos.html">Proyectos open source hechos en Honduras</a>.</li></ul>""",
            title="Rankings de GitHub en Honduras: todas las listas | Top GitHub Users Honduras",
            description="Todas las listas de desarrolladores de Honduras en GitHub: por impacto, seguidores, open source, "
                        "estrellas, revisiones, ciudad y lenguaje.",
            depth=0,
        )

    def index(self, ranks: dict[str, list[dict]]) -> None:
        total = len(self.people)
        cities = len({q["city"] for q in self.people})
        stars = sum(q["stars_total"] for q in self.people)
        merged = sum(q["external_merged"] for q in self.people)
        tabs = "".join(
            f'<button role="tab" data-tab="{key}" aria-selected="{str(i == 0).lower()}">{label}</button>'
            for i, (key, label, _, _) in enumerate(TABS)
        )
        panels = "".join(
            f"""<section class="panel" id="{key}" role="tabpanel">
  <h2>{label}</h2><p class="hint">{e(hint)}</p>
  {self.table(ranks[key], metric, 0)}
</section>"""
            for key, label, hint, metric in TABS
        )
        faq_html, faq_ld = self.faq(ranks, "es")
        city_opts = "".join(f"<option>{e(c)}</option>" for c in score.by_city(self.people))
        body = f"""
<section class="hero">
  <h1>Top GitHub users de Honduras</h1>
  <p class="sub">Usuarios top de GitHub en Honduras (HN): programadores y desarrolladores hondureños ordenados por impacto real. <a href="rankings.html">Ver todas las listas</a>. <a href="en/index.html" hreflang="en">English version</a>.</p>
  <p>Un ranking que mira el valor de lo que se construye, no la cantidad de commits: aportes que otros proyectos aceptaron,
  proyectos propios que la gente usa y revisiones de código. Con fórmula pública y
  <a href="metodologia.html">explicada paso a paso</a>.</p>
  <dl class="stats">
    <div><dt>Perfiles</dt><dd>{fmt(total)}</dd></div>
    <div><dt>Ciudades</dt><dd>{fmt(cities)}</dd></div>
    <div><dt>Estrellas en proyectos propios</dt><dd>{fmt(stars)}</dd></div>
    <div><dt>PRs fusionados en proyectos ajenos</dt><dd>{fmt(merged)}</dd></div>
  </dl>
</section>
<div class="filters">
  <input type="search" id="q" placeholder="Buscar por nombre, usuario o lenguaje" aria-label="Buscar">
  <select id="city" aria-label="Ciudad"><option value="">Todas las ciudades</option>{city_opts}</select>
</div>
<div class="tabs" role="tablist">{tabs}</div>
{panels}
{faq_html}
"""
        self.write(
            "index.html",
            body,
            title="Top GitHub Users Honduras: ranking de programadores y desarrolladores hondureños en GitHub (HN)",
            description=f"Top GitHub users de Honduras: ranking de {fmt(total)} usuarios y desarrolladores de GitHub en Honduras (HN) por impacto real: aportes open source, proyectos con estrellas y revisiones de código. Tegucigalpa, San Pedro Sula y más.",
            depth=0,
            alternates=self.alternates(),
            jsonld=[faq_ld, {
                "@context": "https://schema.org",
                "@type": "ItemList",
                "name": "Desarrolladores de Honduras en GitHub por impacto",
                "itemListElement": [
                    {"@type": "ListItem", "position": i, "url": self.url(f"u/{quote(q['login'])}.html"), "name": q["name"] or q["login"]}
                    for i, q in enumerate(ranks["impact"][:50], 1)
                ],
            }],
        )

    def faq(self, ranks: dict[str, list[dict]], lang: str) -> tuple[str, dict]:
        top = ranks["impact"][:3]
        names = ", ".join(f"{q['name'] or q['login']} (@{q['login']})" for q in top) or "-"
        total = fmt(len(self.people))
        if lang == "es":
            qa = [
                ("¿Quiénes son los usuarios top de GitHub en Honduras?",
                 f"Según este ranking por impacto, los primeros puestos hoy son {names}. La lista completa tiene {total} perfiles y se actualiza cada semana."),
                ("¿En qué se diferencia de otros rankings de GitHub en Honduras?",
                 "Otros rankings cuentan commits o contribuciones diarias, que se pueden inflar. Este mide PRs aceptados en proyectos de otras personas (pesados por estrellas), estrellas en proyectos propios y revisiones de código, con la fórmula publicada."),
                ("¿Cómo aparezco en el ranking?",
                 "Escribe Honduras o tu ciudad en el campo de ubicación de tu perfil de GitHub y ten al menos un repo público. Entras en la siguiente actualización semanal."),
                ("¿Cómo salgo del ranking?",
                 "Abre el issue Remove me en el repo del proyecto y te quitamos en la próxima actualización."),
            ]
            title = "Preguntas frecuentes"
        else:
            qa = [
                ("Who are the top GitHub users in Honduras?",
                 f"By impact, the top spots right now are {names}. The full list has {total} profiles and updates every week."),
                ("How is this different from other GitHub rankings for Honduras?",
                 "Other rankings count commits or daily contributions, which are easy to pad. This one counts pull requests merged into other people's projects (weighted by stars), stars on original repos and code reviews, with a public formula."),
                ("How do I get listed?",
                 "Put Honduras or your city in the location field of your GitHub profile and have at least one public repo. You show up after the next weekly update."),
                ("How do I get removed?",
                 "Open the Remove me issue in the project repo and you are removed in the next update."),
            ]
            title = "FAQ"
        html_out = f'<section class="faq"><h2>{title}</h2>' + "".join(
            f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in qa
        ) + "</section>"
        ld = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa
            ],
        }
        return html_out, ld

    def index_en(self, ranks: dict[str, list[dict]]) -> None:
        total = len(self.people)
        faq_html, faq_ld = self.faq(ranks, "en")
        body = f"""
<section class="hero">
  <h1>Top GitHub users in Honduras</h1>
  <p>A ranking of {fmt(total)} GitHub developers from Honduras (HN) by real impact, not commit counts: pull requests other
  projects accepted, original projects people star, and code reviews. <a href="../index.html" hreflang="es">Versión en español</a>.</p>
</section>
<h2>Top 100 by impact</h2>
{self.table(ranks["impact"], "impact", 1)}
<p><a href="../metodologia.html">How the score works (Spanish)</a> · <a href="../ciudades/index.html">By city</a> ·
<a href="../lenguajes/index.html">By language</a> · <a href="../proyectos.html">Top projects made in Honduras</a></p>
{faq_html}
"""
        self.write(
            "en/index.html",
            body,
            title="Top GitHub Users in Honduras: developer ranking by impact (HN)",
            description=f"Top GitHub users in Honduras: {fmt(total)} developers from Tegucigalpa, San Pedro Sula and more, ranked by merged open source pull requests, stars and code reviews.",
            depth=1,
            lang="en",
            alternates=self.alternates(),
            jsonld=faq_ld,
        )

    def alternates(self) -> dict:
        return {"es": self.url(""), "en": self.url("en/"), "x-default": self.url("")}

    def profile(self, q: dict) -> None:
        name = q["name"] or q["login"]
        repos = [r for r in q["repos"] if r["stars"] > 0][:8] or q["repos"][:4]
        repo_rows = "".join(
            f"""<li><a href="https://github.com/{quote(q['login'])}/{quote(r['name'])}">{e(r['name'])}</a>
  <span class="tag">{e(r['language'] or '')}</span> <b>{fmt(r['stars'])}{STAR}</b><p>{e(r['description'])}</p></li>"""
            for r in repos
        )
        ext_rows = "".join(
            f"""<li><a href="https://github.com/{e(x['repo'])}/pulls?q=is%3Apr+is%3Amerged+author%3A{quote(q['login'])}">{e(x['repo'])}</a>
  <span class="tag">{e(x.get('language') or '')}</span> {fmt(x['merged'])} PR{'s' if x['merged'] != 1 else ''} fusionado{'s' if x['merged'] != 1 else ''} · {fmt(x['stars'])}{STAR}</li>"""
            for x in q["external"][:12]
        )
        badge = (
            f"[![Top GitHub Users Honduras #{q['rank']}](https://img.shields.io/badge/Top_GitHub_Users_Honduras-%23{q['rank']}-0073cf)]"
            f"({self.url('u/' + quote(q['login']) + '.html')})"
        )
        bio = f"<p class=\"bio\">{e(q['bio'])}</p>" if q["bio"] else ""
        body = f"""
<article class="profile">
  <header>
    <img src="{e(avatar(q['avatar'], 240))}" alt="Foto de perfil de {e(name)}" width="120" height="120">
    <div>
      <h1>{e(name)}</h1>
      <p class="login"><a href="https://github.com/{quote(q['login'])}">@{e(q['login'])} en GitHub</a> · {e(q['location'])}</p>
      {bio}
    </div>
  </header>
  <dl class="stats">
    <div><dt>Puesto por impacto</dt><dd>#{fmt(q['rank'])} de {fmt(len(self.people))}</dd></div>
    <div><dt>Impacto</dt><dd>{fmt(q['impact'])}</dd></div>
    <div><dt>PRs fusionados en proyectos ajenos</dt><dd>{fmt(q['external_merged'])}</dd></div>
    <div><dt>Estrellas propias</dt><dd>{fmt(q['stars_total'])}</dd></div>
    <div><dt>Revisiones (12 meses)</dt><dd>{fmt(q['reviews_last_year'])}</dd></div>
  </dl>
  <h2>Proyectos de otras personas donde aportó</h2>
  {f'<ul class="list">{ext_rows}</ul>' if ext_rows else '<p class="empty">Sin PRs fusionados en proyectos ajenos entre los 100 más recientes.</p>'}
  <h2>Proyectos propios</h2>
  {f'<ul class="list">{repo_rows}</ul>' if repo_rows else '<p class="empty">Sin repos públicos propios.</p>'}
  <h2>Insignia para tu README</h2>
  <pre class="badge"><code>{e(badge)}</code></pre>
  <p class="hint">Datos del {e(q['fetched'][:10])}. <a href="../metodologia.html">Cómo se calcula</a>.
  ¿Algo no cuadra? <a href="{REPO_URL}/issues/new?template=data-problem.yml">Avísanos</a>.</p>
</article>
"""
        langs = ", ".join(q["languages"])
        self.write(
            f"u/{q['login']}.html",
            body,
            title=f"{name} (@{q['login']}): #{q['rank']} top GitHub user de Honduras ({q['city']})",
            description=f"{name}: puesto #{q['rank']} entre desarrolladores de Honduras en GitHub. {fmt(q['external_merged'])} PRs fusionados en proyectos ajenos, {fmt(q['stars_total'])} estrellas propias. {langs}.",
            depth=1,
            jsonld={
                "@context": "https://schema.org",
                "@type": "ProfilePage",
                "mainEntity": {
                    "@type": "Person",
                    "name": name,
                    "alternateName": q["login"],
                    "url": f"https://github.com/{q['login']}",
                    "image": q["avatar"],
                    "homeLocation": {"@type": "Place", "name": f"{q['city']}, Honduras" if q["city"] != "Honduras" else "Honduras"},
                    "knowsAbout": q["languages"],
                },
            },
        )

    def groups(self, kind: str, groups: dict[str, list[dict]], title: str, noun: str) -> None:
        cards = "".join(
            f'<li><a href="{slug(k)}.html">{e(k)}</a> <span>{fmt(len(v))} perfiles</span></li>' for k, v in groups.items()
        )
        self.write(
            f"{kind}/index.html",
            f'<h1>{e(title)}</h1><ul class="grid">{cards}</ul>',
            title=f"{title} | Top GitHub Users Honduras",
            description=f"{title}: rankings de desarrolladores de Honduras en GitHub por {noun}.",
            depth=1,
        )
        for k, v in groups.items():
            top = sorted(v, key=lambda q: q["rank"])[:100]
            label = f"de {k}" if kind == "ciudades" else f"que programan en {k}"
            h1 = f"Top GitHub users {label}" if kind == "ciudades" else f"Top GitHub users de Honduras {label}"
            body = f'<h1>{e(h1)}</h1><p class="hint">{fmt(len(v))} perfiles, ordenados por impacto. <a href="../metodologia.html">Cómo se calcula</a>.</p>{self.table(top, "impact", 1)}'
            self.write(
                f"{kind}/{slug(k)}.html",
                body,
                title=f"{h1}, Honduras: ranking de desarrolladores en GitHub" if kind == "ciudades" else f"{h1}: ranking por impacto",
                description=f"Los {min(len(v), 100)} desarrolladores {label} con más impacto en GitHub, según aportes open source, estrellas y revisiones.",
                depth=1,
            )

    def projects(self, rows: list[dict]) -> None:
        items = "".join(
            f"""<li><div><a href="https://github.com/{quote(r['owner'])}/{quote(r['name'])}">{e(r['owner'])}/{e(r['name'])}</a>
  <span class="tag">{e(r['language'] or '')}</span><p>{e(r['description'])}</p></div><b>{fmt(r['stars'])}{STAR}</b></li>"""
            for r in rows
        )
        self.write(
            "proyectos.html",
            f'<h1>Proyectos open source hechos en Honduras</h1><p class="hint">Los repos con más estrellas de desarrolladores de Honduras. Buen lugar para usar, aprender o aportar.</p><ol class="list">{items}</ol>',
            title="Proyectos open source hechos en Honduras | Top GitHub Users Honduras",
            description="Los proyectos open source con más estrellas creados por desarrolladores de Honduras en GitHub.",
            depth=0,
        )

    def destinations(self, rows: list[dict]) -> None:
        items = "".join(
            f"""<li><div><a href="https://github.com/{e(r['repo'])}">{e(r['repo'])}</a> <span class="tag">{e(r.get('language') or '')}</span>
  <p>{', '.join(f'<a href="u/{quote(p)}.html">@{e(p)}</a>' if p in self.with_page else '@' + e(p) for p in r['people'][:8])}</p></div>
  <b>{fmt(len(r['people']))} {'persona' if len(r['people']) == 1 else 'personas'}</b></li>"""
            for r in rows
        )
        self.write(
            "destinos.html",
            f'<h1>Dónde aportan los desarrolladores de Honduras</h1><p class="hint">Proyectos de otras personas u organizaciones donde gente de Honduras tiene PRs fusionados. Ideal si buscas un primer proyecto donde aportar.</p><ol class="list">{items}</ol>',
            title="Proyectos open source donde aportan desarrolladores de Honduras | Top GitHub Users Honduras",
            description="Proyectos open source del mundo donde desarrolladores hondureños tienen pull requests aceptados.",
            depth=0,
        )

    def methodology(self) -> None:
        w = score.WEIGHTS
        body = f"""
<article class="prose">
<h1>Cómo se calcula</h1>
<p>Los commits y las contribuciones diarias se pueden inflar sin aportar nada. Aquí se mide lo que otra persona tuvo que aceptar o usar.</p>
<h2>Quién aparece</h2>
<p>Perfiles públicos de GitHub cuya ubicación menciona Honduras o una de sus ciudades y que tienen al menos un repo público.
Se usan solo datos públicos de la API de GitHub. Para salir de la lista, abre el issue
<a href="{REPO_URL}/issues/new?template=remove-me.yml">Remove me</a> y te quitamos en la próxima actualización.</p>
<h2>Las tres partes</h2>
<ol>
<li><b>Aportes open source.</b> Para cada proyecto ajeno con PRs fusionados (entre los 100 PRs fusionados más recientes):
<code>log10(1 + estrellas del proyecto) × √(PRs fusionados, hasta {score.MERGE_CAP})</code>. Un proyecto sin estrellas suma 0,
así no se puede inflar con repos de amigos. La raíz premia aportar en varios proyectos más que repetir en uno.</li>
<li><b>Proyectos propios.</b> <code>log2(1 + total de estrellas)</code>, donde el total suma los 50 repos propios con más estrellas, sin forks.</li>
<li><b>Revisiones.</b> Revisiones de PR hechas en los últimos 12 meses, según GitHub.</li>
</ol>
<h2>Impacto</h2>
<p>Cada parte se pasa a percentil entre los perfiles que tienen algo en esa parte (qué parte de ellos queda en ese valor o por debajo) y se combina:
<code>Impacto = 100 × ({w['contrib']} × aportes + {w['build']} × proyectos + {w['reviews']} × revisiones)</code>.
Un valor de 0 en una parte da 0 en esa parte.</p>
<h2>Listas especiales</h2>
<ul>
<li><b>Joyas ocultas:</b> mucho impacto con menos de {score.HIDDEN_GEM_MAX_FOLLOWERS} seguidores.</li>
<li><b>Talento nuevo:</b> cuentas con menos de {score.NEW_TALENT_YEARS} años.</li>
<li><b>Lenguajes:</b> hasta tres por persona, según las estrellas de sus repos y sus aportes.</li>
</ul>
<h2>Lo que no se ve</h2>
<p>Trabajo en repos privados, en otras plataformas o fuera del código. Ningún número describe a una persona entera:
úsalo para descubrir gente y proyectos, no para juzgar.</p>
<p>¿Ideas para medir mejor? <a href="{REPO_URL}/issues">Propón un cambio</a>.</p>
</article>
"""
        self.write(
            "metodologia.html",
            body,
            title="Cómo se calcula el ranking de desarrolladores de Honduras | Top GitHub Users Honduras",
            description="Fórmula pública del ranking: aportes open source pesados por estrellas, proyectos propios y revisiones de código.",
            depth=0,
        )

    def extras(self) -> None:
        for name in ("style.css", "app.js", "favicon.svg"):
            shutil.copy(STATIC / name, self.out / name)
        shutil.copytree(STATIC / "fonts", self.out / "fonts")
        # Search engine ownership files (Google Search Console, Bing) live at the site root.
        for proof in (list(STATIC.glob("google*.html")) + list(STATIC.glob("BingSiteAuth.xml"))
                      + list(STATIC.glob("indexnow-*.txt"))):
            shutil.copy(proof, self.out / proof.name)
        (self.out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {self.url('sitemap.xml')}\n", encoding="utf-8")
        today = dt.date.today().isoformat()
        urls = "".join(f"<url><loc>{e(self.url(p))}</loc><lastmod>{today}</lastmod></url>" for p in sorted(set(self.pages)))
        (self.out / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n',
            encoding="utf-8",
        )
        (self.out / ".nojekyll").write_text("", encoding="utf-8")


def build(profiles: dict, out: Path, base: str, excluded: set[str] | None = None) -> Site:
    """The opt out list always wins, even over data saved before someone asked."""
    excluded = {x.lower() for x in (excluded or set())}
    profiles = {k: v for k, v in profiles.items() if k.lower() not in excluded}
    people = score.enrich(profiles)
    updated = max((p.get("fetched", "")[:10] for p in profiles.values() if not p.get("skip")), default="")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    site = Site(out, base, people, updated)
    ranks = score.rankings(people)
    site.index(ranks)
    site.index_en(ranks)
    site.ranking_pages(ranks)
    for q in people:
        if q["login"] in site.with_page:
            site.profile(q)
    site.groups("ciudades", score.by_city(people), "Desarrolladores por ciudad", "ciudad")
    site.groups("lenguajes", score.by_language(people), "Desarrolladores por lenguaje", "lenguaje")
    site.projects(score.top_projects(people))
    site.destinations(score.destinations(people))
    site.methodology()
    site.extras()
    return site


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=ROOT / "data" / "profiles.json")
    ap.add_argument("--out", type=Path, default=ROOT / "site")
    ap.add_argument("--base", default=DEFAULT_BASE)
    args = ap.parse_args()
    profiles = json.loads(args.data.read_text(encoding="utf-8"))
    site = build(profiles, args.out, args.base, load_excluded())
    print(f"{len(site.pages)} pages in {args.out}")


if __name__ == "__main__":
    main()
