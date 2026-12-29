# byvanie

Pages about flats, residents, kindergartens and schools of Slovak cities, one for every city, and
an overview. All of them from open data. So far Trnava and Bratislava, which also has a page for
each of its 17 boroughs. Published at <https://samosprava-v-datach.github.io/byvanie/>.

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
uv run schools.py 2026             # December: new files of the state education centre (CVTI), all cities
uv run cities/trnava/map.py        # new streets or schools
uv run cities/bratislava/map.py    # new borders of boroughs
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
| `common/` | charts, tables, checks and shared texts |
| `site/map.js`, `site/table.js` | controls of the map and search in the table, for every city |
| `build.py` | the frame of the pages, the links between them and the overview |

Cities publish different data, so every city writes its own sections. Only the parts that are
the same are shared.

## Add a city

1. Create `cities/<city>/` with an empty `__init__.py`. Use `_` instead of `-` in the name.
2. Write `collect.py`. It writes `housing.json` and has `SCHOOLS`, which says where to find the
   city in the files of CVTI. Then run `uv run schools.py 2026 <city>`.
3. Write `page.py` with `CITY`, `summary(folder)` for the overview and `pages(folder)`, which
   returns the pages by their path. The path of the main page is empty.
4. Write `site/<city>/style.css`. It can be empty.

## Data of Trnava kept by hand

- `places.json` has the approximate position of large new buildings and the source of each
  position. `collect.py` stops when a new large building has none.
- `permits.json` joins building permits for at least 20 flats with approvals for use, because the
  names in the export differ. `collect.py` stops when it finds a decision that is not in the file.
  Read it, then add it to a project or to `reviewed`. Without this check a finished building could
  be shown as unfinished.
- `rentals.json` is copied from the monthly PDF of the city. `build.py` checks that the rows add
  up to the city's totals.
- A permit of 2017 for 114 flats (Trnavské automobilové závody, Zelenečská) is older than the list
  and could not be matched with certainty.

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
  no common export of permits. Flats, residents and mean age are from the censuses.
- New flats of the two cities cannot be compared: Trnava has approvals for use, Bratislava the
  difference between two censuses. Kindergartens can, their source is the same.
- Refused kindergarten applications are not children: one child can have several.
- Residents are people with a permanent address in the city, not everyone who lives there.

## Sources and design

[Open data of Trnava](https://egov.trnava.sk/default.aspx?NavigationState=1100:0:) (CC BY),
[Open Data Bratislava](https://data.bratislava.sk/) (CC BY 4.0),
[CVTI SR](https://skoly-obce.cvtisr.sk/) and OpenStreetMap (ODbL).

`site/samosprava.css`, `site/theme.js`, `site/report.js`, `site/logo/` and `site/fonts/` are
copies from the shared [design repository](https://github.com/samosprava-v-datach/design). Change
them there and copy them here.
