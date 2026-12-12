"""Honduran places used to find profiles and group them by city."""

from __future__ import annotations

import re
import unicodedata

# Terms passed to GitHub's location search. Cities are searched on their own
# because many people write only the city.
SEARCH_TERMS = [
    "Honduras",
    "Tegucigalpa",
    "San Pedro Sula",
    "La Ceiba",
    "Comayagua",
    "Choluteca",
    "El Progreso",
    "Puerto Cortes",
    "Danli",
    "Siguatepeque",
    "Juticalpa",
    "Santa Rosa de Copan",
    "Choloma",
    "Villanueva Cortes",
    "Roatan",
    "Comayaguela",
    "La Lima",
    "Tela",
    "Olanchito",
    "Catacamas",
    "Tocoa",
    "La Esperanza",
    "Marcala",
    "Gracias",
    # Some people write only the department.
    "Francisco Morazan",
    "Olancho",
    "Yoro",
    "Atlantida",
    "Copan",
    "Intibuca",
    "Ocotepeque",
    "Islas de la Bahia",
]

# City shown on the site -> spellings people use in their location.
CITIES = {
    "Tegucigalpa": ["tegucigalpa", "tegus", "comayaguela", "distrito central", "tgu"],
    "San Pedro Sula": ["san pedro sula", "sps", "s.p.s"],
    "La Ceiba": ["la ceiba", "ceiba"],
    "Comayagua": ["comayagua"],
    "Choluteca": ["choluteca"],
    "El Progreso": ["el progreso"],
    "Puerto Cortés": ["puerto cortes"],
    "Danlí": ["danli"],
    "Siguatepeque": ["siguatepeque"],
    "Juticalpa": ["juticalpa"],
    "Santa Rosa de Copán": ["santa rosa de copan"],
    "Choloma": ["choloma"],
    "Villanueva": ["villanueva"],
    "Roatán": ["roatan", "islas de la bahia", "bay islands"],
    "Tela": ["tela"],
    "Olanchito": ["olanchito"],
    "Catacamas": ["catacamas"],
    "Santa Bárbara": ["santa barbara"],
    "La Esperanza": ["la esperanza"],
    "Gracias": ["gracias, lempira", "gracias lempira"],
    "La Lima": ["la lima"],
    "Tocoa": ["tocoa"],
    "Marcala": ["marcala"],
}

OTHER = "Honduras"

# Department names that only make sense in Honduras. One of them next to an
# ambiguous city ("Villanueva, Cortés") is enough to place it.
DEPARTMENTS = [
    "atlantida", "cortes", "francisco morazan", "gracias a dios", "intibuca", "islas de la bahia",
    "lempira", "ocotepeque", "olancho", "yoro", "el paraiso", "copan",
]

# Spellings that also name places in other countries. They count only when
# the location says Honduras (or HN) too.
AMBIGUOUS = {
    "tela", "sps", "s.p.s", "tgu", "tegus", "ceiba", "la ceiba", "villanueva", "santa barbara",
    "la esperanza", "el progreso", "distrito central", "la lima",
}

# Departments that, written alone, still point to Honduras. Atlántida (a city
# in Uruguay) and Copán need Honduras or HN next to them.
DEPARTMENTS_ALONE = {
    "francisco morazan", "olancho", "yoro", "intibuca", "ocotepeque", "islas de la bahia", "gracias a dios",
}


def fold(text: str) -> str:
    """Lowercase and drop accents: 'Danlí' -> 'danli'."""
    norm = unicodedata.normalize("NFKD", text)
    return "".join(c for c in norm if not unicodedata.combining(c)).lower()


def in_honduras(loc: str, city: str) -> bool:
    if "honduras" in loc or re.search(r"(?<![a-z])hn(?![a-z])", loc):
        return True
    rest = loc.replace(city, " ")
    return any(re.search(rf"(?<![a-z]){d}(?![a-z])", rest) for d in DEPARTMENTS)


def city_of(location: str) -> str | None:
    """City for a profile location, OTHER for Honduras without a known city,
    or None when the location does not point to Honduras."""
    loc = fold(location)
    for city, names in CITIES.items():
        for name in names:
            if re.search(rf"(?<![a-z]){re.escape(name)}(?![a-z])", loc):
                if name in AMBIGUOUS and not in_honduras(loc, name):
                    continue
                return city
    if "honduras" in loc or re.search(r"(?<![a-z])hn(?![a-z])", loc) and re.search(r"(?<![a-z])(atlantida|copan)(?![a-z])", loc):
        return OTHER
    if any(re.search(rf"(?<![a-z]){d}(?![a-z])", loc) for d in DEPARTMENTS_ALONE):
        return OTHER
    return None
