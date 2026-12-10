# Top GitHub Users Honduras

**Top GitHub users in Honduras, ranked by real impact.** Site: https://dio77799.github.io/top-github-users-honduras/

Most GitHub rankings count commits or daily contributions. Those are easy to pad and say little about the work.
This one looks at what someone else had to accept or use:

1. **Open source contributions**: pull requests merged into other people's projects, weighted by the stars of each project. A repo with no stars adds nothing, so it cannot be padded with friends' repos.
2. **Original projects**: stars on your own repos, forks left out.
3. **Code reviews** done in the last 12 months.

The formula is public and explained on the site ([Cómo se calcula](https://dio77799.github.io/top-github-users-honduras/metodologia.html)).

## What you get on the site

| Page | What it shows |
|---|---|
| Rankings | Impact, most followed, open source contributions, original projects, reviewers, hidden gems (high impact, few followers) and new talent, each on its own page |
| Profile pages | Where each person got PRs merged, their best projects and a badge for their README |
| Cities | Top GitHub users in Tegucigalpa, San Pedro Sula, La Ceiba, Comayagua and more |
| Languages | Top developers in Honduras per language |
| Projects | The most starred open source projects made in Honduras |
| Where we contribute | Outside projects where people from Honduras have merged PRs, a good place to find your first contribution |

## En español

Ranking de **usuarios top de GitHub en Honduras**: programadores y desarrolladores hondureños ordenados por impacto real,
no por commits. Listas:

- [Top GitHub users de Honduras por impacto](https://dio77799.github.io/top-github-users-honduras/)
- [Usuarios de GitHub más seguidos de Honduras](https://dio77799.github.io/top-github-users-honduras/mas-seguidos.html)
- [Contribuidores open source de Honduras](https://dio77799.github.io/top-github-users-honduras/open-source.html)
- [Desarrolladores de Honduras con más estrellas en GitHub](https://dio77799.github.io/top-github-users-honduras/mas-estrellas.html)
- [Revisores de código de Honduras](https://dio77799.github.io/top-github-users-honduras/revisores-de-codigo.html)
- [Programadores de Honduras por descubrir](https://dio77799.github.io/top-github-users-honduras/joyas-ocultas.html)
- [Talento nuevo de Honduras en GitHub](https://dio77799.github.io/top-github-users-honduras/talento-nuevo.html)
- [Por ciudad: Tegucigalpa, San Pedro Sula, La Ceiba y más](https://dio77799.github.io/top-github-users-honduras/ciudades/index.html) · [Por lenguaje](https://dio77799.github.io/top-github-users-honduras/lenguajes/index.html)
- [Proyectos open source hechos en Honduras](https://dio77799.github.io/top-github-users-honduras/proyectos.html)

Para aparecer: escribe Honduras o tu ciudad en la ubicación de tu perfil de GitHub y ten al menos un repo público.

## How to show up

Write **Honduras** or your city in the location field of your GitHub profile and have at least one public repo.
The data refreshes every Monday.

Don't want to be listed? Open the [Remove me](https://github.com/Dio77799/top-github-users-honduras/issues/new?template=remove-me.yml) issue and you are out in the next update.

## Run it yourself

Python 3.12 or newer, standard library only.

```sh
python -m unittest discover -s tests -t .
python -m devs_honduras.render --data tests/sample_profiles.json --out site   # no token needed
GITHUB_TOKEN=... python -m devs_honduras.collect                                # real data
python -m devs_honduras.render
```

| Path | What it is |
|---|---|
| `devs_honduras/collect.py` | Finds profiles with the GitHub search API and fetches them with GraphQL |
| `devs_honduras/places.py` | Cities and how people write them |
| `devs_honduras/score.py` | Every score and list |
| `devs_honduras/render.py` | The static site, sitemap and structured data |
| `data/exclude.txt` | People who asked to be left out |

## Contributing

Ideas, fixes and new views are welcome. Start with an issue labeled
[`good first issue`](https://github.com/Dio77799/top-github-users-honduras/issues?q=is%3Aopen+label%3A%22good+first+issue%22)
or [`help wanted`](https://github.com/Dio77799/top-github-users-honduras/issues?q=is%3Aopen+label%3A%22help+wanted%22),
and read [CONTRIBUTING.md](CONTRIBUTING.md).

## En español

Ranking de los usuarios top de GitHub en Honduras (HN) por impacto real, no por cantidad de commits: PRs aceptados en
proyectos de otras personas, estrellas en proyectos propios y revisiones de código. Hay rankings por ciudad y por
lenguaje, una página por perfil y la lista de proyectos open source hechos en Honduras. Para aparecer, pon Honduras o tu
ciudad en la ubicación de tu perfil de GitHub. Los issues y PRs en español son bienvenidos.

## Contributors

Thank you to everyone who helps build this project. When your pull request is merged, a maintainer adds you here with what you did.

- [@Dio77799](https://github.com/Dio77799): author and maintainer

## License

MIT
