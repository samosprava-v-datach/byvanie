# byvanie

Pages about flats, residents, kindergartens and schools of Slovak cities, one for every city, and
an overview. All of them from open data. The eight regional capitals: Bratislava, Trnava, Trenčín,
Nitra, Žilina, Banská Bystrica, Prešov and Košice. Bratislava has a page for each of its 17
boroughs, Košice for each of its 22. Published at <https://samosprava-v-datach.github.io/byvanie/>.

You need Python 3.11 or newer. The scripts for schools and maps also need
[uv](https://docs.astral.sh/uv/).

```bash
python update.py                   # collect the data of all cities
python cities/trnava/collect.py    # or of one city
python build.py                    # write the pages to site/
python -m unittest discover tests
python -m http.server -d site
```

`--stored` repeats the calculation from `data/raw/` without a download. When a city fails, its
last valid `housing.json` stays and the other cities go on.

About once a year:

```bash
python homes.py                    # finished flats (a new year in spring) and what the flats are like
uv run schools.py 2026             # December: new files of the state education centre (CVTI), all cities
uv run cities/trnava/map.py        # new streets or schools
uv run cities/bratislava/map.py    # new borders of boroughs, the same for the other cities
```

A push to `main` runs the tests, builds the pages and publishes `site/`.

## Layout

| Path | What it does |
|---|---|
| `cities/<city>/collect.py` | collects the data of one city and writes its `housing.json` |
| `cities/<city>/map.py` | draws the map of the city, writes `map.json` |
| `cities/<city>/page.py` | sections and sentences of the page |
| `site/<city>/style.css` | colours and marks of the map, and what only this page has |
| `schools.py` | kindergartens and schools, the same source for every city |
| `homes.py`, `common/homes.py` | finished flats and what the flats are like, the same source for every city |
| `common/compare.py` | the page that compares the cities |
| `common/` | charts, tables, checks and shared texts |
| `common/statdata.py` | flats, residents and ages of any municipality from the Statistical Office |
| `common/town.py` | collector and page of a city without boroughs: Trenčín, Nitra, Žilina, Banská Bystrica, Prešov |
| `common/streetmap.py`, `site/streets.css` | map of these cities from OpenStreetMap |
| `common/egov.py` | exports of the CG eGOV portal, which several cities use |
| `site/map.js`, `site/table.js` | controls of the map and search in the table, for every city |
| `build.py` | the frame of the pages, the links between them and the overview |

Cities publish different data, so every city writes its own sections. Only the parts that are
the same are shared.

## Add a city

A city without boroughs needs only its names and sources, see `cities/zilina/`. Its `places.json`
has positions of schools that OpenStreetMap does not have, and names on the map. Compare every
school with OpenStreetMap: a house number can match a wrong building without a warning. For a city
with other data:

1. Create `cities/<city>/` with an empty `__init__.py`. Use `_` instead of `-` in the name.
2. Write `collect.py`. It writes `housing.json` and has `SCHOOLS`, which says where to find the
   city in the files of CVTI, and `HOMES` with its codes in STATdata. Then run
   `uv run schools.py 2026 <city>` and `python homes.py <city>`.
3. Write `page.py` with `CITY`, `summary(folder)` for the overview and `pages(folder)`, which
   returns the pages by their path. The path of the main page is empty.
4. Write `site/<city>/style.css`. It can be empty.
5. When another of our sites has a page about the city, add it to `BUDGETS` or `SPENDING` in
   `build.py`. The footer never lists cities, so nothing else changes there.

## Data of Trnava kept by hand

- `places.json` has the approximate position of large new buildings and the source of each
  position. `collect.py` stops when a new large building has none.
- `permits.json` joins building permits for at least 20 flats with approvals for use, because the
  names in the export differ. `collect.py` stops when it finds a decision that is not in the file.
  Read it, then add it to a project or to `reviewed`. Without this check a finished building could
  be shown as unfinished.
- `counts` in `permits.json` has approvals without the number of flats and the permits that give it:
  now Cukrovar II, 61 flats. `collect.py` stops when the city adds the number itself.
- `rentals.json` is copied from the monthly PDF of the city. `build.py` checks that the rows add
  up to the city's totals.
- A permit of 2017 for 114 flats (Trnavské automobilové závody, Zelenečská) is older than the list
  and could not be matched with certainty.

## Data of other cities kept by hand

- `places.json` of Trenčín, Žilina, Banská Bystrica, Prešov and Nitra has positions of schools set
  by hand.
- `CITY_FLATS` in `cities/kosice/collect.py` is copied from the annual report of Bytový podnik mesta
  Košice. Update it once a year.

## Privacy

The building office export of Trnava contains names of investors. The raw files stay in
`data/raw/`, which git ignores. Only yearly totals and the names of apartment buildings, and of
the companies behind them, are published. Persons are never named. Streets with fewer than 50
residents are not listed.

## Limits of the data

- **Trnava.** The building office serves Trnava and the village of Zavar. Most family houses have
  no location in the export, so their number is for both. Flats of 2006 and 2007 are left out,
  because large buildings in Zavar were finished then.
- **Bratislava.** The city does not publish residents by street, and its 17 building offices have
  no common export of permits. Flats and residents are from the censuses, mean age and ages are
  yearly statistics of 2021.
- **New flats.** Trnava has approvals for use, the other cities the difference between two censuses.
  These seven count all flats, empty ones too, and can be compared with each other. Do not use the
  flats from Open Data Bratislava: until 2011 they are only the occupied ones, in 2021 all of them.
  Kindergartens can be compared everywhere, their source is the same.
- **Finished flats** are known only for whole districts. The districts of Bratislava and Košice make up
  the city, the others include villages around it. Trnava has its own export instead. Since the third
  quarter of 2025 the source is another register, so 2025 is left out of averages.
- **Flats without registered residents** are not empty flats. Someone registered elsewhere can live
  there. Rented flats cannot be told from the census either.
- **Rooms and floor area** are shown only for 2021. The figures of 2011 do not connect with them.
- **Košice.** Mean age is compared with 2001, because older values of the boroughs in STATdata do
  not connect with the later ones. Censuses of the boroughs start in 1991.
- **Nitra.** The city publishes no residents by street, so the page has its 13 parts from the census
  of 1 January 2021. Their borders are from the 2010 register of basic settlement units.
- **Trenčín.** The source has 2 258 kindergarten places for 2019, far more than in the years around
  it, although the number of kindergartens did not change. We show it as published.
- **Prešov.** The primary school at Solivarská 45B is not in OpenStreetMap yet, its mark stands on
  the neighbouring house.
- Residents by street are from the city registers, totals from the Statistical Office. They do not
  add up. People registered without a street are missing in the table and on the map.
- Refused kindergarten applications are not children: one child can have several.
- Residents are people with a permanent address in the city, not everyone who lives there.

## Sources and design

[Open data of Trnava](https://egov.trnava.sk/default.aspx?NavigationState=1100:0:) (CC BY),
[Open Data Bratislava](https://data.bratislava.sk/) (CC BY 4.0),
[Open Data Košice](https://opendata.kosice.sk/) (CC BY 4.0), open data of Trenčín, Žilina, Banská
Bystrica and Prešov, [STATdata of the Statistical Office](https://statdata.statistics.sk/) (CC BY 4.0),
[CVTI SR](https://skoly-obce.cvtisr.sk/) and OpenStreetMap (ODbL).

`site/samosprava.css`, `site/theme.js`, `site/report.js`, `site/logo/` and `site/fonts/` are
copies from the shared [design repository](https://github.com/samosprava-v-datach/design). Change
them there and copy them here.
