# Eurovision: do countries vote for the song, or for their friends?

Final project for the Data Visualisation course (LUISS, 2026): an explorable explanation
built on the votes of every Eurovision Song Contest final from 1975 to 2023.

**Group:** Giacomo Antonetti, Federico Davolos, Andrea Liviano D'Arcangelo, Jacopo Scaccianoce

## Central question

Do countries give their points to the best song, or to their neighbours and friends?
We measure favouritism with **extra points**: the points one country gives to a song minus the
average points the same song received from all the other countries that year.

## How to run it

You need Python 3.10 or newer.

```bash
cd <project folder>                 # the folder that contains app.py
pip install -r requirements.txt      # adds streamlit, plotly and scipy to the lab libraries
streamlit run app.py
```

The app opens in the browser at http://localhost:8501. All the data is in `data/`, so the app works offline, except the two maps: Plotly downloads the country shapes for the map of the blocs, and the Tableau dashboard is loaded from Tableau Public.

To rebuild the clean data from the raw files, run all cells of `01_data_cleaning.ipynb` (votes) and `02_migration_data.ipynb` (migration).

## What is in the folder

| File | Content |
|---|---|
| `app.py` | The Streamlit app: text, controls and page layout |
| `charts.py` | The charts, drawn with Plotly (hover and zoom) on a NetworkX layout |
| `eurovision_core.py` | Data cleaning and analysis: extra points, network, Louvain blocs |
| `01_data_cleaning.ipynb` | Every cleaning step, with checks, and the export for Tableau |
| `02_migration_data.ipynb` | Prepares the United Nations migration data used in section 5 |
| `data/raw/votes.csv` | Raw data as downloaded |
| `data/raw/un_migrant_stock_2024.xlsx` | Raw United Nations migration file as downloaded |
| `data/votes_clean.csv` | Clean data used by the app |
| `data/migrants_2020.csv` | For every pair of countries, people born in one who live in the other (2020) |
| `data/tableau_pairs.csv`, `data/tableau_pairs.xlsx` | Aggregated data for the Tableau view (use the .xlsx in Tableau) |
| `Tableau eurovision.twbx` | Tableau workbook with the map dashboard (opens in Tableau Desktop or Tableau Public) |

## Visualizations and interactions

1. **Network of friendships** (NetworkX + Plotly): node-link diagram, coloured by the blocs
   found with Louvain community detection.
2. **Map of the blocs** (Plotly choropleth, as in the GeoVisualisation lab): every country coloured by
   its bloc, to check by eye whether the blocs follow geography.
3. **Adjacency matrix** (Plotly heatmap): every pair of countries, ordered by bloc.
4. **Country profile** (Plotly bars): who a country over-rewards and who over-rewards it;
   jury against public for the same country.
5. **Jury against public** (Plotly scatter): every pair of countries, 2016-2023.
6. **Votes and migration** (Plotly scatter, two panels): for every pair of countries, the number of
   migrants against the extra points, for the public and for the jury.
7. **Tableau dashboard** (`Tableau eurovision.twbx`): a map of who gives extra points to a chosen
   country, with a top-10 bar chart; filters for receiving country, period and vote type.
   Published on Tableau Public and embedded in the app (section 6):
   https://public.tableau.com/app/profile/andrea.liviano.d.arcangelo/viz/Eurovisionsfriendships/Dashboard1
8. **Two stories** (Plotly dot plots, two panels): Armenia and Azerbaijan, who never vote for each
   other, and Ukraine 2022, a vote shared by everybody that extra points cannot see.

Interactions: choose the period, choose whose votes (combined, jury, public), set the arrow
threshold, set the minimum number of contests, change the resolution of the bloc detection,
select a country, compare jury and public.
In every chart you can hover over a country, cell, bar or dot to read its exact numbers, and zoom in.

## Data source

Spijkervet, J. *The Eurovision Dataset*, release 2023.
https://github.com/Spijkervet/eurovision-dataset (also on Zenodo: https://zenodo.org/records/10088892).
The data was scraped by the dataset's author from https://eurovisionworld.com.
File used: `votes.csv` (51,354 rows, contests 1957-2023).

Second dataset, for section 5: United Nations, Department of Economic and Social Affairs, Population
Division (2024). *International Migrant Stock 2024*, file "Destination and origin".
https://www.un.org/development/desa/pd/content/international-migrant-stock
From it we keep the year 2020 and the pairs of Eurovision countries (1,492 pairs with a number).

## Data transformations

1. Keep grand finals only (37,506 rows).
2. Keep 1975-2023, the years with the 1-8, 10, 12 points system (33,140 rows). 2020 was cancelled.
3. Remove self-votes, which are always zero (32,031 rows).
4. Remove the 2023 "Rest of the World" online vote (32,005 rows).
5. From 2016, halve the combined points (jury + public) to keep a 0-12 scale; keep jury and
   public points as separate vote types for 2016-2023.
6. Add country names.
7. Compute extra points = points given - average points given to the same song by the other voters.

Result: 48 finals, 52 countries, 46,331 rows (32,005 combined, 7,163 jury, 7,163 public).

## Limitations

- Extra points describe a pattern, not its cause: shared language, diasporas, similar taste and
  politics all look the same in the data.
- Pairs of countries that met in few finals have noisy averages.
- The voting rules changed several times between 1975 and 2023; jury and public can be separated
  only from 2016.
- Yugoslavia and Serbia & Montenegro are kept separate from their successor states.
- The blocs depend on the Louvain resolution and on the period chosen.
- The 2024 and 2025 contests are not in this release of the dataset.

## Contributions


| Member | Part | What it covers |
|---|---|---|
| Federico Davolos | Data and measure | Eurovision dataset, cleaning (`01_data_cleaning.ipynb`), the "extra points" measure and the checks on the clean data |
| Giacomo Antonetti | Network analysis | Friendship network, Louvain voting blocs, adjacency matrix, country profile and jury vs public charts |
| Jacopo Scaccianoce | Geography and migration | Map of the voting blocs, UN migration data (`02_migration_data.ipynb`) and section 5, the two stories of section 7 |
| Andrea Liviano D'Arcangelo | App and Tableau | Streamlit app structure and design, Tableau dashboard and its embedding, GitHub repository and online deployment |

All members chose the question together and reviewed every section together.
