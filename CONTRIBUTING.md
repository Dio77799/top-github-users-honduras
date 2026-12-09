# Contributing

Thanks for helping. Issues and PRs in English or Spanish are welcome.

## Before you start

1. Pick an open issue and comment that you are taking it, so two people don't do the same work.
2. For something new, open an issue first and say what you want to add and why.

## Making a change

1. Fork the repo and create a branch.
2. Build the site from the sample data, no token needed:
   `python -m devs_honduras.render --data tests/sample_profiles.json --out site`
   and open `site/index.html`.
3. Add or update a test in `tests/` for what you changed, then run `python -m unittest discover -s tests -t .`
4. Keep the standard library only. A new dependency needs an issue first.
5. If you change a score, update the methodology page in `render.py` in the same PR.

## Ground rules

1. Only public GitHub data. No emails, no scraping other sites.
2. Anyone can ask to be removed, and `data/exclude.txt` always wins.
3. No score that rewards activity anyone can fake (commit counts, streaks, follow for follow).

Work made with AI tools is fine, as long as you have run it and can explain it.
