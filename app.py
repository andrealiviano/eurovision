"""Eurovision: do countries vote for the song, or for their friends?

Run with:  streamlit run app.py
"""
from pathlib import Path
from urllib.parse import quote, urlencode

import pandas as pd
import streamlit as st

import charts
import eurovision_core as ec
from eurovision_core import COUNTRY_NAMES, FIRST_YEAR, SPLIT_YEAR

# Tableau dashboard (section 6), published on Tableau Public.
TABLEAU_PAGE = ("https://public.tableau.com/app/profile/andrea.liviano.d.arcangelo/"
                "viz/Eurovisionsfriendships/Dashboard1")
TABLEAU_EMBED = ("https://public.tableau.com/views/Eurovisionsfriendships/Dashboard1"
                 "?:showVizHome=no&:embed=true&:tabs=no")
TABLEAU_IMAGE = Path(__file__).parent / "images" / "tableau_dashboard.png"   # offline backup

st.set_page_config(page_title="Eurovision: song or friends?", page_icon=":material/how_to_vote:", layout="centered")
# Figures in metrics read like a scoreboard: monospaced, same width for every digit.
st.markdown(
    "<style>[data-testid='stMetricValue']{font-family:'SF Mono',Menlo,Consolas,monospace;"
    "font-variant-numeric:tabular-nums}"
    "[data-testid='stMarkdownContainer'] p code, [data-testid='stMarkdownContainer'] li code"
    "{font-size:0.875em;padding:0.1em 0.35em}</style>",
    unsafe_allow_html=True,
)


def signed(value):
    """Extra points as a signed figure with a true minus, like +9.0 or −1.2."""
    return f"{value:+.1f}".replace("-", "−")


@st.cache_data
def load_clean():
    return pd.read_csv(ec.CLEAN_FILE)


def show(fig):
    # theme=None keeps the colours set in charts.py instead of Streamlit's default chart theme.
    st.plotly_chart(fig, width="stretch", theme=None, config=charts.CONFIG)


def bloc_names(blocs, code_filter=None):
    rows = []
    for i, bloc in enumerate(blocs):
        members = sorted(COUNTRY_NAMES[c] for c in bloc if code_filter is None or c in code_filter)
        if members:
            rows.append({"Bloc": f"Bloc {i + 1}", "Countries": ", ".join(members)})
    return pd.DataFrame(rows)


clean = load_clean()
LAST_YEAR = int(clean["year"].max())

@st.cache_data
def load_migrants():
    return pd.read_csv(ec.MIGRANTS_FILE)


@st.cache_data
def load_tableau_pairs():
    return pd.read_csv(ec.TABLEAU_FILE)


# Names the Tableau file uses where they differ from COUNTRY_NAMES (Tableau's map names).
TABLEAU_NAMES = {"ba": "Bosnia and Herzegovina", "cz": "Czech Republic"}


def tableau_view(code, vote_type, year_from, year_to):
    """Dashboard filters closest to the app's current selection: (receiver, vote type, period).

    The dashboard only has a few fixed periods, so the closest one is used. If the country
    has no data there, fall back to the whole period; returns None if it has none at all.
    """
    if vote_type == "combined":
        if year_to <= 2003:
            period = f"{FIRST_YEAR}-2003"
        elif year_from >= 2004:
            period = f"2004-{LAST_YEAR}"
        else:
            period = f"{FIRST_YEAR}-{LAST_YEAR}"
    else:
        period = f"{SPLIT_YEAR}-{LAST_YEAR}"
    name = TABLEAU_NAMES.get(code, COUNTRY_NAMES[code])
    tab = load_tableau_pairs()
    available = set(zip(tab["vote_type"], tab["period"], tab["receiver"]))
    if (vote_type, period, name) not in available:
        vote_type, period = "combined", f"{FIRST_YEAR}-{LAST_YEAR}"
    if (vote_type, period, name) not in available:
        return None
    return name, vote_type, period


# ----------------------------------------------------------------------------
# Introduction
# ----------------------------------------------------------------------------
st.title("Eurovision: do countries vote for the song, or for their friends?")
st.markdown(
    "Every May, each country in the Eurovision Song Contest gives **12 points** to its favourite song, "
    "10 to the second, then 8, 7, 6, 5, 4, 3, 2 and 1. Every year someone complains that the points "
    "follow the map and not the music: Greece and Cyprus exchange 12 points, the Nordic countries vote "
    "for each other, and so on.\n\n"
    "This page lets you check that claim with the votes of every final "
    f"from {FIRST_YEAR} to {LAST_YEAR}. It has four steps: how to measure favouritism, the network of "
    "friendships, the same network as a matrix, and one country at a time.\n\n"
    "In every chart you can **hover** over a country, a cell, a bar or a dot to read its exact numbers, "
    "and drag or scroll to zoom."
)

# A concrete example taken from the data, to explain the measure.
ex = clean[(clean["vote_type"] == "combined") & (clean["from_id"] == "cy") & (clean["to_id"] == "gr")]
st.header("1. How do we measure favouritism?")
st.markdown(
    "A country can give many points to another one simply because the song was good. To separate "
    "friendship from quality, we compare what one country gave with what **everybody else** gave to the "
    "same song in the same year:\n\n"
    "> **extra points** = points given by this country − average points given by all the other countries\n\n"
    f"Example: in the {ex['year'].nunique()} finals where Cyprus could vote for Greece, Cyprus gave Greece "
    f"**{ex['points'].mean():.1f} points** on average, while the other countries gave the same Greek songs "
    f"**{ex['expected_points'].mean():.1f}**. So Cyprus gives Greece about "
    f"`{signed(ex['extra_points'].mean())}` **extra points** per contest. A value near zero means "
    "\"voted like everyone else\"."
)

# ----------------------------------------------------------------------------
# Global controls (apply to every chart below)
# ----------------------------------------------------------------------------
st.header("2. The network of friendships")
st.markdown(
    "Each circle is a country. An arrow from A to B means that A gives B many extra points, contest "
    "after contest. The colours are **voting blocs** found by the Louvain community-detection "
    "algorithm: it only sees the votes, and knows nothing about geography, language or history."
)

c1, c2 = st.columns([1, 1.4])
with c1:
    vote_label = st.radio(
        "Whose votes?", ["Combined result", "Jury only", "Public only (televote)"],
        help=f"Separate jury and public points are published only from {SPLIT_YEAR}.")
vote_type = {"Combined result": "combined", "Jury only": "jury", "Public only (televote)": "televote"}[vote_label]
first = FIRST_YEAR if vote_type == "combined" else SPLIT_YEAR
with c2:
    year_from, year_to = st.slider("Period", first, LAST_YEAR, (first, LAST_YEAR))
n_years = clean[(clean["vote_type"] == vote_type) & clean["year"].between(year_from, year_to)]["year"].nunique()

c3, c4, c5 = st.columns(3)
with c3:
    threshold = st.slider("Arrow threshold (extra points)", 1.0, 8.0, 3.0, 0.5,
                          help="Only pairs with at least this many extra points per contest get an arrow.")
with c4:
    max_meet = max(1, min(10, n_years))
    min_meetings = st.slider("Minimum contests together", 1, max_meet, min(5 if n_years >= 10 else 3, max_meet),
                             help="Ignore pairs that met in fewer finals than this: with few contests, "
                                  "one lucky year looks like friendship.")
with c5:
    resolution = st.slider("Bloc detail", 0.5, 2.0, 1.0, 0.1,
                           help="Resolution of the Louvain algorithm. Low = a few large blocs, high = many small ones.")

pairs = ec.pair_table(clean, vote_type, year_from, year_to, min_meetings)
if pairs.empty:
    st.warning("No pair of countries met often enough in this period. Widen the period or lower the minimum.")
    st.stop()
blocs = ec.detect_blocs(pairs, resolution)
G = ec.friendship_graph(pairs, threshold)

show(charts.draw_network(G, blocs, pairs, threshold))
mutual = sum(1 for u, v in G.edges if G.has_edge(v, u)) // 2
st.caption(
    f"{n_years} finals, {G.number_of_nodes()} countries, {G.number_of_edges()} arrows, "
    f"{mutual} mutual pairs. Bigger circles receive more extra points. Labels are country codes "
    "(IT = Italy, GB = United Kingdom, AU = Australia, AT = Austria).")
st.subheader("The same blocs on the map")
st.markdown(
    "The network shows who favours whom, but its circles are placed by the layout, not by geography. "
    "Here every country is painted with the colour of its bloc. If friendship follows the map, each "
    "colour should form one compact patch. Most do. The exceptions are the interesting part: look "
    "for a country whose colour does not match its neighbours."
)
show(charts.draw_map(blocs))
missing = charts.off_map(blocs)
st.caption(
    "The map follows the period, vote type and bloc detail chosen above. "
    + (f"Not drawn: {', '.join(missing)} (no longer exist, or outside this frame). " if missing else "")
    + "Very small countries such as Malta, San Marino, Monaco and Andorra are hard to see: "
    "the full list is below. The country shapes are downloaded by Plotly, so the map needs an internet connection.")
with st.expander("Full list of countries in each bloc"):
    st.table(bloc_names(blocs).set_index("Bloc"))
st.markdown(
    "**Try it:** move the period to the years before 2004, when the semi-finals were introduced and many "
    "Eastern European countries joined, and compare with the years after. Then raise the arrow "
    "threshold: the pairs that survive are the strongest friendships in the contest."
)

# ----------------------------------------------------------------------------
# View 2 - matrix
# ----------------------------------------------------------------------------
st.header("3. The same network as a matrix")
st.markdown(
    "A node-link diagram is easy to read but hides the pairs without an arrow. An adjacency matrix shows "
    "**every** pair: each row is a giving country, each column a receiving one. Red means more points "
    "than everybody else gave, blue means fewer. Countries are ordered by bloc, so each bloc appears as a "
    "square on the diagonal."
)
order = [c for bloc in blocs for c in sorted(bloc, key=COUNTRY_NAMES.get)]
show(charts.draw_heatmap(pairs, order, blocs))
st.caption("Empty cells: the pair met too few times in the chosen period, or the column country never "
           "reached a final. The matrix follows the period, vote type and bloc detail chosen above.")

# ----------------------------------------------------------------------------
# View 3 - one country
# ----------------------------------------------------------------------------
st.header("4. One country at a time")
countries = sorted(set(pairs["from_id"]) | set(pairs["to_id"]), key=COUNTRY_NAMES.get)
code = st.selectbox("Choose a country", countries, index=countries.index("it") if "it" in countries else 0,
                    format_func=COUNTRY_NAMES.get)
show(charts.draw_profile(pairs, code, blocs))
st.caption("Bar colours are the blocs from the network above.")

st.subheader("Jury against public")
st.markdown(
    f"Since {SPLIT_YEAR} every country gives two separate sets of points: one from a jury of five music "
    "professionals and one from the public vote. If friendship is about neighbours, diasporas and shared "
    "languages, the public should show it more than the experts."
)
jury = ec.pair_table(clean, "jury", SPLIT_YEAR, LAST_YEAR, 3)
tele = ec.pair_table(clean, "televote", SPLIT_YEAR, LAST_YEAR, 3)
compare = st.radio("Compare", [f"{COUNTRY_NAMES[code]}'s favourites", "All pairs of countries"], horizontal=True)
if compare.endswith("favourites"):
    show(charts.draw_jury_vs_public_country(jury, tele, code))
else:
    show(charts.draw_jury_vs_public_scatter(jury, tele, highlight=code))

both = jury.merge(tele, on=["from_id", "to_id"], suffixes=("_jury", "_tele"))
strong_j = int((both["extra_points_jury"] >= 4).sum())
strong_t = int((both["extra_points_tele"] >= 4).sum())
top3 = lambda d: d.sort_values("extra_points", ascending=False).groupby("from_id").head(3)["extra_points"].mean()
m1, m2, m3, m4 = st.columns(4)
m1.metric("Strong pairs, jury", strong_j, help="Pairs of countries with 4 or more extra points from the jury")
m2.metric("Strong pairs, public", strong_t, help="Pairs of countries with 4 or more extra points from the public")
m3.metric("Favourites, jury", signed(top3(jury)),
          help="Average extra points a country's jury gives its three favourite partners")
m4.metric("Favourites, public", signed(top3(tele)),
          help="Average extra points a country's public gives its three favourite partners")
st.caption(f"Based on {len(both):,} pairs of countries that met in at least 3 finals between {SPLIT_YEAR} and "
           f"{LAST_YEAR}. This comparison always uses {SPLIT_YEAR}-{LAST_YEAR}, whatever period is selected above.")

all_pairs = ec.pair_table(clean, "combined", FIRST_YEAR, LAST_YEAR, 5)
close_share = (all_pairs["extra_points"].abs() < 2).mean()

# ----------------------------------------------------------------------------
# View 5 - Migration
# ----------------------------------------------------------------------------
st.header("5. Do the public's votes follow migration?")
st.markdown(
    "The public plays favourites more than the juries. One possible reason: anyone with a phone can vote, "
    "including people who moved from another country and vote for the place they come from. To check it we "
    "add a second dataset, the United Nations *International Migrant Stock*: for every pair of countries, "
    "how many people born in one live in the other. Every dot is a pair of countries. The further right, the "
    "larger the community from the receiving country that lives in the giving country. The votes given by "
    "the country chosen in section 4 are highlighted in black."
)
migrants = load_migrants()
tele_mig = tele.merge(migrants, on=["from_id", "to_id"])
jury_mig = jury.merge(migrants, on=["from_id", "to_id"])
show(charts.draw_migration_scatter(tele_mig, jury_mig, code))

# Group the pairs by the size of the migrant community (pd.cut makes the four groups).
sizes = ["Under 1,000", "1,000 to 10,000", "10,000 to 100,000", "Over 100,000"]
group = lambda d: pd.cut(d["migrants"], [0, 999, 9_999, 99_999, 10**9], labels=sizes)
tele_size = tele_mig.groupby(group(tele_mig), observed=False)["extra_points"].mean()
jury_size = jury_mig.groupby(group(jury_mig), observed=False)["extra_points"].mean()
n_pairs = group(tele_mig).value_counts()
st.markdown("**Average extra points from the public, by number of migrants** (in small: the jury)")
for column, size in zip(st.columns(4), sizes):
    column.metric(size, signed(tele_size[size]), f"jury {signed(jury_size[size])}", delta_color="off",
                  delta_arrow="off", help=f"{n_pairs[size]} pairs of countries")
corr_t = tele_mig["migrants"].corr(tele_mig["extra_points"], method="spearman")
corr_j = jury_mig["migrants"].corr(jury_mig["extra_points"], method="spearman")
ex = tele_mig.set_index(["from_id", "to_id"])
ex_j = jury_mig.set_index(["from_id", "to_id"])
st.markdown(
    f"The public's extra points grow with every step, the jury's stay close to zero. The clearest case is "
    f"**Italy and Albania**: {ex.loc[('it', 'al'), 'migrants']:,} people born in Albania live in Italy, and the "
    f"Italian public gives Albania `{signed(ex.loc[('it', 'al'), 'extra_points'])}` extra points, while the "
    f"Italian jury gives `{signed(ex_j.loc[('it', 'al'), 'extra_points'])}`. Same songs, same "
    "years: only the voters change."
)
st.caption(
    f"Based on {len(tele_mig):,} pairs of countries that met in at least 3 finals between {SPLIT_YEAR} and "
    f"{LAST_YEAR} and have a number in the UN file. Rank correlation (Spearman) between migrants and extra points: "
    f"{corr_t:.2f} for the public, {corr_j:.2f} for the jury (0 = no relation, 1 = perfect). "
    "The horizontal axis is logarithmic: every step is ten times the one before. "
    f"Black dots: the votes given by {COUNTRY_NAMES[code]}, the country chosen in section 4; hover any dot "
    "to see its pair. "
    "**Limits.** This is a tendency, not a rule: migration explains part of the public's favouritism, not all "
    "of it. The televote is anonymous, so we cannot see who votes: the data is consistent with migrants voting "
    "for their country of birth, it does not prove it. The UN counts people by country of birth, so children of "
    "migrants born abroad are not counted. Pairs with no number in the UN file are left out as unknown, not "
    "zero: for example Albania-born people in Switzerland, where the public gives Albania "
    "one of the largest bonuses in the data. The numbers are for 2020; using 2015 or 2024 gives the same result. "
    "Source: United Nations, *International Migrant Stock 2024*; prepared in `02_migration_data.ipynb`."
)

# ----------------------------------------------------------------------------
# View 6 - Tableau map
# ----------------------------------------------------------------------------
st.header("6. On the map")
st.markdown(
    "The network and the matrix show *who* is connected, but not *where*. This Tableau dashboard puts the "
    "same extra points on a map of Europe: every country is coloured by the extra points it gives to the "
    "**receiving country**, red for more than everybody else and blue for fewer. The map follows the country "
    "chosen in section 4 and the votes and period chosen in section 2; you can also change it with the "
    "dashboard's own filters."
)
view = tableau_view(code, vote_type, year_from, year_to)
if view is None:
    st.info(f"{COUNTRY_NAMES[code]} is not in the map's data (it never received votes in a final in these "
            "periods), so the map shows its own default selection.")
    st.iframe(TABLEAU_EMBED, height=850)
else:
    receiver, map_vote, map_period = view
    params = urlencode({"Receiver": receiver, "Period": map_period, "Vote Type": map_vote}, quote_via=quote)
    st.iframe(f"{TABLEAU_EMBED}&{params}", height=850)
    vote_names = {"combined": "combined result", "jury": "jury votes", "televote": "public votes"}
    shown = f"Showing **{receiver}**, {vote_names[map_vote]}, {map_period}."
    if (map_vote, map_period) != (vote_type, f"{year_from}-{year_to}"):
        shown += (" The dashboard only has the periods 1975-2003, 2004-2023 and 1975-2023 (plus 2016-2023 for "
                  "jury and public), so the closest one to your selection is used.")
    st.caption(shown)
st.caption(
    "A map gives large countries more visual weight than small ones: Russia covers far more of the screen "
    "than Cyprus even when it gives fewer extra points. For exact values, hover over a country, or use the "
    "bars in section 4. "
    f"Built in Tableau Public from `data/tableau_pairs.xlsx`. [Open it in Tableau Public]({TABLEAU_PAGE})."
)
if TABLEAU_IMAGE.exists():
    with st.expander("Dashboard not loading? Static image"):
        st.image(str(TABLEAU_IMAGE))

# ----------------------------------------------------------------------------
# View 7 - Two stories
# ----------------------------------------------------------------------------
st.header("7. Two stories the blocs do not tell")
st.markdown(
    "The page so far is about friends. Two cases do not fit: a pair of countries that never vote for each "
    "other, and a year when everybody voted for the same country."
)
show(charts.draw_stories(clean))

# The numbers quoted in the two comments are computed here from the clean data.
enemy = clean[(clean["vote_type"] == "combined") & (((clean["from_id"] == "am") & (clean["to_id"] == "az"))
                                                    | ((clean["from_id"] == "az") & (clean["to_id"] == "am")))]
am_az = enemy[enemy["from_id"] == "am"]["extra_points"].mean()
az_am = enemy[enemy["from_id"] == "az"]["extra_points"].mean()
ua_tele = clean[(clean["to_id"] == "ua") & (clean["year"] == 2022) & (clean["vote_type"] == "televote")]
ua_jury = clean[(clean["to_id"] == "ua") & (clean["year"] == 2022) & (clean["vote_type"] == "jury")]

left, right = st.columns(2, gap="large")
left.markdown(
    f"**The enemies.** Armenia and Azerbaijan have been in conflict over Nagorno-Karabakh for decades. Between "
    f"{enemy['year'].min()} and {enemy['year'].max()} they could vote for each other {len(enemy)} times in a final: "
    f"{int((enemy['points'] == 0).sum())} times they gave zero points, once a single point (Armenia, 2009). "
    f"The other countries gave the same songs {enemy['expected_points'].mean():.1f} points on average. So the "
    f"extra points are negative: `{signed(am_az)}` from Armenia, `{signed(az_am)}` from Azerbaijan. It is "
    "friendship in reverse: the rest of this page shows who votes for whom, this shows who never does."
)
right.markdown(
    f"**What our measure cannot see.** In 2022, three months after the Russian invasion, the public of "
    f"{len(ua_tele)} countries gave Ukraine {ua_tele['points'].mean():.1f} points out of 12 on average: "
    f"{int((ua_tele['points'] == 12).sum())} gave the maximum and none fewer than {ua_tele['points'].min():g}. "
    f"The juries gave {ua_jury['points'].mean():.1f}. But extra points are *what you give minus what the "
    "others give*. When everybody gives 12, nobody gives more than the others: even a country that gave "
    f"12 shows only `{signed(ua_tele['extra_points'].max())}` extra points. The largest sympathy vote in our data is "
    "invisible to our method. It sees the favouritism of one country, not of all countries together."
)
st.caption(
    "Left: combined points (from 2016, jury and public averaged). Right: jury and public points, published "
    "separately since 2016; this is the highest average public score of the period."
)

# ----------------------------------------------------------------------------
# Conclusion
# ----------------------------------------------------------------------------
st.header("What we learned")
st.markdown(
    f"""
1. **Voting blocs are real, and they follow the map.** An algorithm that only sees the points finds groups
   that match geography and history: the Nordic and Western countries, the Balkans, the former Soviet
   republics, Greece with Cyprus. Some pairs exchange 8 or 9 extra points out of 12, year after year.
2. **The public plays favourites more than the juries.** Since {SPLIT_YEAR}, {strong_t} pairs get 4 or more
   extra points from the public against {strong_j} from the juries, and a country's public gives its three
   favourite partners `{signed(top3(tele))}` extra points on average, against `{signed(top3(jury))}` from its jury.
3. **The public's favouritism follows migration.** Where more than 100,000 people born in a country live
   in another, the public of the second gives the first `{signed(tele_size["Over 100,000"])}` extra points on
   average, against `{signed(jury_size["Over 100,000"])}` from its jury. Under 1,000 people, the bonus disappears.
4. **Most votes are still about the song.** Most cells of the matrix are pale: over the whole period,
   {close_share:.0%} of the pairs are within 2 points of what everybody else gave. Friendship adds points
   on top of quality; it does not replace it.
"""
)

with st.expander("Data, method and limitations"):
    st.markdown(
        f"""
**Source.** Spijkervet, *The Eurovision Dataset* (release 2023), github.com/Spijkervet/eurovision-dataset,
scraped from eurovisionworld.com. It covers the contests from 1956 to 2023.

**Cleaning** (full code in `01_data_cleaning.ipynb`):
- only grand finals are kept (semi-finals have different voters and rules);
- only {FIRST_YEAR}-{LAST_YEAR}, the years with the 1-8, 10, 12 points system; 2020 was cancelled;
- self-votes (always zero) and the 2023 "Rest of the World" online vote are removed;
- from {SPLIT_YEAR} each country gives jury and public points separately, so the combined total is halved
  to stay on the same 0-12 scale as earlier years;
- extra points = points given minus the average given to the same song by all other countries that year.

**Migration data** (full code in `02_migration_data.ipynb`): United Nations, *International Migrant Stock 2024*,
table by destination and origin, year 2020. A migrant is a person who lives in a country other than the one
where they were born. Pairs with no number in the UN file are left out.

**Limitations.**
- Extra points show a pattern, not its cause: shared language, diaspora communities, similar musical taste
  and politics would all look the same in this data.
- Extra points compare one country with the others, so a vote shared by everybody leaves no trace:
  see Ukraine 2022 in section 7.
- Countries that met only a few times have noisy averages; the "minimum contests together" slider controls this.
- The voting rules changed several times (juries only, televote only, 50/50), so long periods mix
  different systems. Jury and public can be separated only from {SPLIT_YEAR}.
- Countries are counted as they competed: Yugoslavia and Serbia & Montenegro are separate from their successors.
- The blocs depend on the algorithm's resolution and on the period; they are a description, not fixed facts.
- The 2024 and 2025 contests are not in this release of the dataset.
"""
    )
    st.markdown("**Table view of the current selection** (sortable):")
    table = pairs.assign(Giver=pairs["from_id"].map(COUNTRY_NAMES), Receiver=pairs["to_id"].map(COUNTRY_NAMES))
    st.dataframe(
        table[["Giver", "Receiver", "extra_points", "avg_points", "meetings"]]
        .rename(columns={"extra_points": "Extra points", "avg_points": "Average points", "meetings": "Contests"})
        .sort_values("Extra points", ascending=False).round(2),
        hide_index=True, width="stretch")
