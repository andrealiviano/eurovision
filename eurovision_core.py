"""Shared data and analysis functions for the Eurovision explorable explanation.

Used by both the cleaning notebook (01_data_cleaning.ipynb) and the Streamlit app (app.py).
Only libraries from the course labs are used here: pandas, numpy, networkx.
"""
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
RAW_FILE = DATA_DIR / "raw" / "votes.csv"
CLEAN_FILE = DATA_DIR / "votes_clean.csv"
TABLEAU_FILE = DATA_DIR / "tableau_pairs.csv"

FIRST_YEAR = 1975          # first contest with the "1-8, 10, 12 points" system
SPLIT_YEAR = 2016          # first contest where jury and televote points are published separately

# Country codes used in the raw file -> readable names.
COUNTRY_NAMES = {
    "ad": "Andorra", "al": "Albania", "am": "Armenia", "at": "Austria", "au": "Australia",
    "az": "Azerbaijan", "ba": "Bosnia & Herzegovina", "be": "Belgium", "bg": "Bulgaria",
    "by": "Belarus", "ch": "Switzerland", "cs": "Serbia & Montenegro", "cy": "Cyprus",
    "cz": "Czechia", "de": "Germany", "dk": "Denmark", "ee": "Estonia", "es": "Spain",
    "fi": "Finland", "fr": "France", "gb": "United Kingdom", "ge": "Georgia", "gr": "Greece",
    "hr": "Croatia", "hu": "Hungary", "ie": "Ireland", "il": "Israel", "is": "Iceland",
    "it": "Italy", "lt": "Lithuania", "lu": "Luxembourg", "lv": "Latvia", "ma": "Morocco",
    "mc": "Monaco", "md": "Moldova", "me": "Montenegro", "mk": "North Macedonia", "mt": "Malta",
    "nl": "Netherlands", "no": "Norway", "pl": "Poland", "pt": "Portugal", "ro": "Romania",
    "rs": "Serbia", "ru": "Russia", "se": "Sweden", "si": "Slovenia", "sk": "Slovakia",
    "sm": "San Marino", "tr": "Turkey", "ua": "Ukraine", "yu": "Yugoslavia",
}


def clean_votes(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn the raw vote file into one tidy table on a common 0-12 point scale.

    Output: one row per (year, vote_type, giving country, receiving country).
    """
    df = raw[raw["round"] == "final"].copy()                       # 1. grand finals only
    df = df[df["year"] >= FIRST_YEAR]                              # 2. one scoring system only
    df = df[df["from_country_id"] != df["to_country_id"]]          # 3. a country cannot vote for itself
    df = df[df["from_country_id"] != "wld"]                        # 4. drop the 2023 "Rest of the World" vote
    df = df.rename(columns={"from_country_id": "from_id", "to_country_id": "to_id"})

    # 5. Put every year on the same 0-12 scale. From 2016 each country gives two sets of
    #    points (jury + televote), so the combined total is halved to stay comparable.
    combined = df["total_points"].where(df["year"] < SPLIT_YEAR, df["total_points"] / 2)
    parts = [df[["year", "from_id", "to_id"]].assign(vote_type="combined", points=combined)]
    split = df[df["year"] >= SPLIT_YEAR]
    parts.append(split[["year", "from_id", "to_id"]].assign(vote_type="jury", points=split["jury_points"]))
    parts.append(split[["year", "from_id", "to_id"]].assign(vote_type="televote", points=split["tele_points"]))
    tidy = pd.concat(parts, ignore_index=True).dropna(subset=["points"])

    # 6. Readable names.
    tidy["from_country"] = tidy["from_id"].map(COUNTRY_NAMES)
    tidy["to_country"] = tidy["to_id"].map(COUNTRY_NAMES)

    # 7. "Extra points": points given minus the average points the same song received
    #    from all the OTHER voting countries that year. A good song gets many points from
    #    everybody, so this removes song quality and leaves the voter's own preference.
    grp = tidy.groupby(["year", "vote_type", "to_id"])["points"]
    total, n = grp.transform("sum"), grp.transform("count")
    tidy["expected_points"] = (total - tidy["points"]) / (n - 1)
    tidy["extra_points"] = tidy["points"] - tidy["expected_points"]

    cols = ["year", "vote_type", "from_id", "from_country", "to_id", "to_country",
            "points", "expected_points", "extra_points"]
    return tidy[cols].sort_values(["year", "vote_type", "from_id", "to_id"]).reset_index(drop=True)


def pair_table(clean: pd.DataFrame, vote_type: str, year_from: int, year_to: int,
               min_meetings: int) -> pd.DataFrame:
    """Average extra points for every (giver, receiver) pair in the chosen period."""
    d = clean[(clean["vote_type"] == vote_type) & clean["year"].between(year_from, year_to)]
    pairs = (d.groupby(["from_id", "to_id"])
               .agg(extra_points=("extra_points", "mean"), avg_points=("points", "mean"),
                    meetings=("year", "nunique"))
               .reset_index())
    return pairs[pairs["meetings"] >= min_meetings].reset_index(drop=True)


def friendship_graph(pairs: pd.DataFrame, threshold: float) -> nx.DiGraph:
    """Directed network: an arrow A -> B means A gives B at least `threshold` extra points on average."""
    G = nx.DiGraph()
    for row in pairs[pairs["extra_points"] >= threshold].itertuples():
        G.add_edge(row.from_id, row.to_id, weight=row.extra_points)
    return G


def detect_blocs(pairs: pd.DataFrame, resolution: float = 1.0, seed: int = 42) -> list:
    """Louvain community detection (Lecture 7) on the undirected 'mutual preference' network.

    The weight between A and B is the sum of the positive extra points in both directions.
    Returns a list of sets of country codes, largest bloc first.
    """
    U = nx.Graph()
    for row in pairs[pairs["extra_points"] > 0].itertuples():
        a, b = row.from_id, row.to_id
        w = U[a][b]["weight"] + row.extra_points if U.has_edge(a, b) else row.extra_points
        U.add_edge(a, b, weight=w)
    if U.number_of_nodes() == 0:
        return []
    blocs = nx.community.louvain_communities(U, weight="weight", resolution=resolution, seed=seed)
    return sorted(blocs, key=lambda c: (-len(c), sorted(c)[0]))


def bias_matrix(pairs: pd.DataFrame, order: list) -> pd.DataFrame:
    """Giver x receiver matrix of average extra points, rows/columns in the given order."""
    m = pairs.pivot(index="from_id", columns="to_id", values="extra_points")
    return m.reindex(index=order, columns=order)
