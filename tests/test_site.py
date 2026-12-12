import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from unittest import mock

from devs_honduras import collect, places, render, score


def person(login, *, city="Tegucigalpa", stars=(), external=(), reviews=0, followers=0, created="2015-01-01", bio=""):
    return {
        "login": login,
        "name": login.title(),
        "avatar": f"https://avatars.githubusercontent.com/u/1?u={login}&v=4",
        "bio": bio,
        "location": f"{city}, Honduras",
        "city": city,
        "company": "",
        "website": "",
        "created": created,
        "followers": followers,
        "public_repos": len(stars),
        "repos": [
            {"name": f"repo{i}", "description": "", "stars": s, "forks": 0, "language": "Python", "pushed": "2026-01-01"}
            for i, s in enumerate(stars)
        ],
        "merged_prs_total": sum(m for _, _, m in external),
        "external": [{"repo": r, "stars": s, "language": "Go", "merged": m, "last": "2026-01-01"} for r, s, m in external],
        "reviews_last_year": reviews,
        "fetched": "2026-12-08T00:00:00+00:00",
    }


class PlacesTest(unittest.TestCase):
    def test_city_of(self):
        self.assertEqual(places.city_of("Tegucigalpa, Honduras"), "Tegucigalpa")
        self.assertEqual(places.city_of("SPS, HN"), "San Pedro Sula")
        self.assertEqual(places.city_of("Danlí"), "Danlí")
        self.assertEqual(places.city_of("Honduras"), "Honduras")
        self.assertIsNone(places.city_of("El Progreso, Guatemala"))
        self.assertIsNone(places.city_of("Santa Barbara, CA"))
        self.assertIsNone(places.city_of("Madrid"))
        self.assertEqual(places.city_of("Villanueva, Cortés"), "Villanueva")

    def test_city_of_departments_and_new_places(self):
        self.assertEqual(places.city_of("Olancho"), "Honduras")
        self.assertEqual(places.city_of("Francisco Morazán"), "Honduras")
        self.assertEqual(places.city_of("Juticalpa, Olancho"), "Juticalpa")
        self.assertEqual(places.city_of("La Lima, Cortés"), "La Lima")
        self.assertEqual(places.city_of("Tocoa, Colón"), "Tocoa")
        self.assertEqual(places.city_of("Atlántida, HN"), "Honduras")
        self.assertIsNone(places.city_of("Atlántida, Uruguay"))
        self.assertIsNone(places.city_of("La Lima"))
        self.assertIsNone(places.city_of("Lima, Peru"))
        self.assertIsNone(places.city_of("Hanoi, HN"))
        self.assertEqual(places.city_of("El Progreso, Yoro"), "El Progreso")
        self.assertEqual(places.city_of("Gracias, Lempira"), "Gracias")
        self.assertIsNone(places.city_of("Villanueva, Zacatecas"))


class FetchBatchTest(unittest.TestCase):
    def fetch(self, response):
        with mock.patch.object(collect, "request", return_value=response):
            return collect.fetch_batch(["ana", "gone"])

    def test_rate_limit_with_http_200_raises(self):
        with self.assertRaises(collect.BatchError):
            self.fetch({"data": None, "errors": [{"type": "RATE_LIMITED", "message": "limit"}]})

    def test_partial_data_without_not_found_raises(self):
        with self.assertRaises(collect.BatchError):
            self.fetch({"data": {"u0": {"login": "ana"}, "u1": None}})

    def test_missing_account_is_none(self):
        out = self.fetch({"data": {"u0": {"login": "ana"}, "u1": None},
                          "errors": [{"type": "NOT_FOUND", "path": ["u1"]}]})
        self.assertEqual(out, {"ana": {"login": "ana"}, "gone": None})


class ScoreTest(unittest.TestCase):
    def test_zero_star_repo_adds_nothing(self):
        p = person("a", external=[("friend/repo", 0, 50)])
        self.assertEqual(score.contrib_score(p), 0)

    def test_merges_into_one_repo_are_capped(self):
        many = person("a", external=[("big/repo", 999, 500)])
        capped = person("b", external=[("big/repo", 999, score.MERGE_CAP)])
        self.assertEqual(score.contrib_score(many), score.contrib_score(capped))

    def test_spread_beats_repetition(self):
        spread = person("a", external=[("x/one", 99, 1), ("x/two", 99, 1), ("x/three", 99, 1), ("x/four", 99, 1)])
        repeat = person("b", external=[("x/one", 99, 4)])
        self.assertGreater(score.contrib_score(spread), score.contrib_score(repeat))

    def test_percentiles_keep_zero(self):
        pct = score.percentiles({"a": 0, "b": 1, "c": 5})
        self.assertEqual(pct["a"], 0)
        self.assertLess(pct["b"], pct["c"])

    def test_enrich_orders_and_skips(self):
        profiles = {
            "low": person("low", stars=[1]),
            "high": person("high", stars=[500], external=[("big/repo", 5000, 3)], reviews=40),
            "gone": {"login": "gone", "skip": True},
        }
        people = score.enrich(profiles, today=dt.date(2026, 12, 8))
        self.assertEqual([q["login"] for q in people], ["high", "low"])
        self.assertEqual(people[0]["rank"], 1)
        self.assertGreater(people[0]["impact"], people[1]["impact"])

    def test_destinations_count_people(self):
        people = score.enrich({
            "a": person("a", external=[("big/repo", 100, 1)]),
            "b": person("b", external=[("big/repo", 100, 2)]),
        })
        rows = score.destinations(people)
        self.assertEqual(rows[0]["repo"], "big/repo")
        self.assertEqual(rows[0]["people"], ["a", "b"])
        self.assertEqual(rows[0]["merged"], 3)


class RenderTest(unittest.TestCase):
    def build(self, profiles):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "site"
        site = render.build(profiles, out, "https://example.test/hn/")
        return out, site

    def test_pages_and_sitemap(self):
        out, site = self.build({
            "ana": person("ana", stars=[30], external=[("big/repo", 2000, 2)]),
            "beto": person("beto", city="San Pedro Sula", stars=[2]),
        })
        for page in ["index.html", "en/index.html", "u/ana.html", "ciudades/tegucigalpa.html",
                     "ciudades/san-pedro-sula.html", "proyectos.html", "destinos.html", "metodologia.html",
                     "sitemap.xml", "robots.txt", "style.css", "app.js",
                     # Google Search Console checks this file; deleting it drops the verification.
                     "google9c3bd41f1b55674a.html"]:
            self.assertTrue((out / page).exists(), page)
        sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("https://example.test/hn/u/ana.html", sitemap)
        self.assertIn("<loc>https://example.test/hn/</loc>", sitemap)
        index = (out / "index.html").read_text(encoding="utf-8")
        self.assertIn("Top GitHub Users Honduras", index)
        self.assertIn('hreflang="en"', index)
        self.assertIn('"FAQPage"', index)

    def test_ranking_pages_each_have_their_own_list(self):
        out, _ = self.build({
            "ana": person("ana", stars=[30], external=[("big/repo", 2000, 2)], followers=5),
            "beto": person("beto", stars=[400], followers=900, reviews=12),
        })
        sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
        for path, *_ in render.RANKING_PAGES + [("rankings.html",)]:
            self.assertTrue((out / path).exists(), path)
            self.assertIn(f"https://example.test/hn/{path}", sitemap)
        seguidos = (out / "mas-seguidos.html").read_text(encoding="utf-8")
        self.assertLess(seguidos.index("@beto"), seguidos.index("@ana"))  # 900 seguidores antes que 5
        self.assertIn("Beto (@beto), con 900 seguidores", seguidos)
        self.assertIn('"FAQPage"', seguidos)
        titles = {(out / path).read_text(encoding="utf-8").split("<title>")[1].split("</title>")[0]
                  for path, *_ in render.RANKING_PAGES}
        self.assertEqual(len(titles), len(render.RANKING_PAGES))  # ninguna página repite el título de otra
        key = next(render.STATIC.glob("indexnow-*.txt"))
        self.assertEqual((out / key.name).read_text(), key.stem.removeprefix("indexnow-"))

    def test_profile_text_is_escaped(self):
        evil = '<script>alert(1)</script>"><img src=x onerror=alert(2)>'
        out, _ = self.build({"eve": person("eve", stars=[10], bio=evil)})
        page = (out / "u" / "eve.html").read_text(encoding="utf-8")
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;script&gt;", page)

    def test_jsonld_cannot_close_script(self):
        p = person("eve", stars=[10])
        p["name"] = "</script><script>alert(1)</script>"
        out, _ = self.build({"eve": p})
        page = (out / "u" / "eve.html").read_text(encoding="utf-8")
        self.assertNotIn("</script><script>alert", page)
        blocks = page.split('<script type="application/ld+json">')[1:]
        for b in blocks:
            json.loads(b.split("</script>")[0])

    def test_jsonld_survives_html_comment_in_name(self):
        p = person("eve", stars=[10])
        p["name"] = "<!--<script>"
        out, _ = self.build({"eve": p, "ana": person("ana", stars=[50])})
        for page in ("u/eve.html", "index.html"):
            text = (out / page).read_text(encoding="utf-8")
            for block in text.split('<script type="application/ld+json">')[1:]:
                body = block.split("</script>")[0]
                self.assertNotIn("<", body)
                json.loads(body)

    def test_excluded_people_never_render(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "site"
        render.build({"ana": person("ana", stars=[50]), "beto": person("beto", stars=[5])}, out,
                     "https://example.test/", excluded={"ANA"})
        self.assertFalse((out / "u" / "ana.html").exists())
        self.assertNotIn("@ana", (out / "index.html").read_text(encoding="utf-8"))

    def test_profile_without_impact_has_no_page(self):
        out, site = self.build({"zero": person("zero", stars=[0]), "one": person("one", stars=[5])})
        self.assertFalse((out / "u" / "zero.html").exists())
        self.assertTrue((out / "u" / "one.html").exists())


if __name__ == "__main__":
    unittest.main()
