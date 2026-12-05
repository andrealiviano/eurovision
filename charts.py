"""Chart functions for the Eurovision explorable explanation.

Every chart is drawn with Plotly, so the reader can hover over any country, cell, bar
or dot to read its exact numbers, and zoom in. NetworkX still computes the network
layout and pandas prepares the data. Each function returns a Plotly figure.
"""
import networkx as nx
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from eurovision_core import COUNTRY_NAMES

# --- Colours and fonts ---------------------------------------------------------
# One warm neutral ramp, shared with the page theme in .streamlit/config.toml.
INK, INK_SOFT, MUTED = "#1f1b16", "#5e554a", "#8a847a"     # primary, secondary, muted text
LINE, GRID, SURFACE = "#c9c3b8", "#e9e5dd", "#fbfaf7"      # axes, grid lines, background
# Categorical palette for the voting blocs: checked for colour-blind separation.
# These hues mean "bloc" and nothing else. Colour is never the only cue:
# every node and bar also carries a text label, and hovering shows the bloc by name.
BLOC_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
OTHER_COLOR = "#a39d92"                     # blocs beyond the 8th, and countries without a bloc
# Jury and public stay off the bloc hues: the public, the side that plays favourites, is ink.
JURY_COLOR, TELE_COLOR = "#c9c3b8", INK
# Diverging scale for "fewer / more points than expected": two hues and a neutral middle.
DIVERGING = [[0.0, "#184f95"], [0.5, "#f1eee8"], [1.0, "#c0392b"]]

SANS = "Helvetica Neue, Helvetica, Arial, sans-serif"
MONO = "SF Mono, Menlo, Consolas, monospace"            # signed figures, like a scoreboard
HOVER = dict(bgcolor="#ffffff", bordercolor=LINE, font=dict(family=SANS, size=13, color=INK))
# Plotly toolbar: keep zoom, pan, reset and "download as image"; drop the rest.
CONFIG = {"displaylogo": False,
          "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d", "toggleSpikelines"]}


def signed(value):
    """Extra points always carry their sign, with a true minus: +9.0, 0.0, −1.2."""
    return f"{value:+.1f}".replace("-", "−")


def _signed_ticks(lo, hi, step):
    """Tick positions and labels like −2, 0, +2, +4 for an axis of extra points."""
    vals = np.arange(np.floor(lo / step) * step, hi + step / 2, step)
    text = ["0" if round(v, 6) == 0 else f"{v:+g}".replace("-", "−") for v in vals]
    return dict(tickvals=list(vals), ticktext=text, tickfont=dict(family=MONO, size=11, color=INK_SOFT))


def _base_layout(fig, title, height):
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=15, color=INK)),
        height=height, margin=dict(l=10, r=10, t=60, b=10),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(family=SANS, size=12, color=INK_SOFT),
        hoverlabel=HOVER, legend=dict(font=dict(color=INK_SOFT)),
    )
    fig.update_xaxes(automargin=True); fig.update_yaxes(automargin=True)
    return fig


def _empty(message, height=300):
    fig = go.Figure()
    fig.add_annotation(text=message, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                       font=dict(size=14, color=INK_SOFT))
    fig.update_xaxes(visible=False); fig.update_yaxes(visible=False)
    return _base_layout(fig, "", height)


def bloc_index(blocs):
    """Country code -> number of its bloc (0, 1, 2 ...)."""
    return {code: i for i, bloc in enumerate(blocs) for code in bloc}


def _bloc_color(i):
    return BLOC_COLORS[i] if i is not None and i < len(BLOC_COLORS) else OTHER_COLOR


def _bloc_name(i):
    return f"Bloc {i + 1}" if i is not None else "No bloc"


def _countries(n):
    return "1 country" if n == 1 else f"{n} countries"


def _label_ink(fill):
    return INK if fill == "#eda100" else "#ffffff"


# --- View 1: the network --------------------------------------------------------

def draw_network(G, blocs, pairs, threshold):
    """Node-link diagram of the 'friendship' network, coloured by bloc."""
    if G.number_of_edges() == 0:
        return _empty("No pair of countries passes this threshold.<br>Lower the threshold to see the network.", 420)

    # Layout (NetworkX): countries linked by arrows are placed close together.
    U = G.to_undirected()
    pos = nx.kamada_kawai_layout(U) if nx.is_connected(U) else \
        nx.spring_layout(U, k=2.6 / np.sqrt(U.number_of_nodes()), seed=7, iterations=400)
    xs = np.array([p[0] for p in pos.values()]); ys = np.array([p[1] for p in pos.values()])
    span = max(xs.max() - xs.min(), ys.max() - ys.min())

    which_bloc = bloc_index(blocs)
    received = dict(G.in_degree(weight="weight"))  # total extra points received through arrows
    size = {n: min(20 + 0.45 * received.get(n, 0), 38) for n in G.nodes}   # circle diameter in px
    fig = go.Figure()

    # Arrows, in two parts so they always join the circles exactly, at any zoom:
    # 1. the line goes from the centre of one circle to the centre of the other and is drawn
    #    UNDER the circles, so it visibly starts and ends at their edges;
    # 2. the arrow-head is a Plotly annotation placed in screen pixels just outside the edge
    #    of the target circle ("standoff" = circle radius).
    # A pair that over-rewards each other gets ONE line with a head at both ends.
    done, lines, heads = set(), {}, []
    mid_x, mid_y, mid_text = [], [], []
    for u, v, w in G.edges(data="weight"):
        if (v, u) in done:
            continue
        done.add((u, v))
        mutual = G.has_edge(v, u)
        strength = max(w, G[v][u]["weight"]) if mutual else w
        width = round(1 + 0.45 * min(strength, 10))
        (x0, y0), (x1, y1) = pos[u], pos[v]
        lines.setdefault((mutual, width), []).append((x0, y0, x1, y1))
        color = INK_SOFT if mutual else LINE
        ends = [(v, u)] + ([(u, v)] if mutual else [])      # (circle the head touches, circle it comes from)
        for tip, tail in ends:
            (tx, ty), (fx, fy) = pos[tip], pos[tail]
            d = np.hypot(fx - tx, fy - ty)
            r = size[tip] / 2 + 1.5                              # circle radius in px, plus its white ring
            length = r + 9                                       # a short stub: only the head is visible
            heads.append(dict(
                x=tx, y=ty, xref="x", yref="y", text="", showarrow=True,
                ax=(fx - tx) / d * length, ay=-(fy - ty) / d * length,   # pixels; screen y points down
                axref="pixel", ayref="pixel", standoff=r,
                arrowhead=2, arrowsize=1.1, arrowwidth=1.8, arrowcolor=color,   # same small head on every arrow
            ))
        mid_x.append((x0 + x1) / 2); mid_y.append((y0 + y1) / 2)
        if mutual:
            mid_text.append(f"<b>{COUNTRY_NAMES[u]} ⇄ {COUNTRY_NAMES[v]}</b><br>"
                            f"{COUNTRY_NAMES[u]} → {COUNTRY_NAMES[v]}: {signed(w)}<br>"
                            f"{COUNTRY_NAMES[v]} → {COUNTRY_NAMES[u]}: {signed(G[v][u]['weight'])}<br>"
                            "extra points per contest")
        else:
            mid_text.append(f"<b>{COUNTRY_NAMES[u]} → {COUNTRY_NAMES[v]}</b><br>{signed(w)} extra points per contest")

    shown = set()
    for (mutual, width), segs in sorted(lines.items()):
        x, y = [], []
        for x0, y0, x1, y1 in segs:
            x += [x0, x1, None]; y += [y0, y1, None]
        name = "Mutual: both over-reward each other" if mutual else "One-way"
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", hoverinfo="skip", name=name, legendgroup=name,
                                 showlegend=name not in shown, legendrank=900 + mutual,
                                 line=dict(color=INK_SOFT if mutual else LINE, width=width)))
        shown.add(name)
    fig.update_layout(annotations=heads)

    # Invisible points in the middle of each line, so the line itself can be hovered.
    fig.add_trace(go.Scatter(x=mid_x, y=mid_y, mode="markers", showlegend=False, hoverlabel=HOVER,
                             marker=dict(size=14, color="rgba(0,0,0,0)"),
                             hovertemplate="%{text}<extra></extra>", text=mid_text))

    # Circles, one trace per bloc so each bloc gets its own legend entry.
    nodes = sorted(G.nodes, key=lambda n: (which_bloc.get(n, 99), n))
    for i in sorted({which_bloc.get(n) for n in nodes}, key=lambda i: 99 if i is None else i):
        members = [n for n in nodes if which_bloc.get(n) == i]
        fill = _bloc_color(i)
        hover = [
            f"<b>{COUNTRY_NAMES[n]}</b> · {_bloc_name(i)}<br>"
            f"Over-rewarded by {_countries(G.in_degree(n))} ({signed(received.get(n, 0))} in total)<br>"
            f"Over-rewards {_countries(G.out_degree(n))}"
            for n in members]
        fig.add_trace(go.Scatter(
            x=[pos[n][0] for n in members], y=[pos[n][1] for n in members],
            mode="markers+text", name=_bloc_name(i), legendrank=i if i is not None else 99,
            text=[n.upper() for n in members], textposition="middle center",
            textfont=dict(family=SANS, size=10, color=_label_ink(fill)),
            marker=dict(size=[size[n] for n in members], color=fill, line=dict(color=SURFACE, width=2),
                        opacity=1),
            hovertext=hover, hovertemplate="%{hovertext}<extra></extra>",
        ))

    pad = 0.08 * span
    fig.update_xaxes(visible=False, range=[xs.min() - pad, xs.max() + pad])
    fig.update_yaxes(visible=False, range=[ys.min() - pad, ys.max() + pad], scaleanchor="x", scaleratio=1)
    _base_layout(fig, f"Arrows show at least {signed(threshold)} extra points per contest", 640)
    # Clicking the legend is switched off here: hiding a bloc would hide its circles but
    # leave its arrows on screen, pointing at nothing.
    fig.update_layout(legend=dict(orientation="h", x=0, y=-0.02, yanchor="top",
                                  itemclick=False, itemdoubleclick=False),
                      margin=dict(b=70), dragmode="pan")
    return fig


# --- View 1b: the blocs on the map ----------------------------------------------
# Eurovision country codes -> three-letter ISO codes, which Plotly uses to find the shape
# of each country (GeoVisualisation lab, "Maps without GeoJSON"). Yugoslavia and
# Serbia & Montenegro no longer exist, so they have no shape; Australia is far outside
# a map of Europe. These three are left out here and listed under the map instead.
ISO3 = {
    "ad": "AND", "al": "ALB", "am": "ARM", "at": "AUT", "az": "AZE", "ba": "BIH", "be": "BEL",
    "bg": "BGR", "by": "BLR", "ch": "CHE", "cy": "CYP", "cz": "CZE", "de": "DEU", "dk": "DNK",
    "ee": "EST", "es": "ESP", "fi": "FIN", "fr": "FRA", "gb": "GBR", "ge": "GEO", "gr": "GRC",
    "hr": "HRV", "hu": "HUN", "ie": "IRL", "il": "ISR", "is": "ISL", "it": "ITA", "lt": "LTU",
    "lu": "LUX", "lv": "LVA", "ma": "MAR", "mc": "MCO", "md": "MDA", "me": "MNE", "mk": "MKD",
    "mt": "MLT", "nl": "NLD", "no": "NOR", "pl": "POL", "pt": "PRT", "ro": "ROU", "rs": "SRB",
    "ru": "RUS", "se": "SWE", "si": "SVN", "sk": "SVK", "sm": "SMR", "tr": "TUR", "ua": "UKR",
}


def off_map(blocs):
    """Names of the countries that belong to a bloc but cannot be drawn on the map."""
    return sorted(COUNTRY_NAMES[code] for bloc in blocs for code in bloc if code not in ISO3)


def draw_map(blocs):
    """Choropleth map: every country takes the colour of its voting bloc.

    Same technique as the GeoVisualisation lab: px.choropleth with Plotly's built-in
    country shapes, a categorical colour, and update_geos to frame the map.
    """
    # One row per country: its ISO code (to find the shape), its name and its bloc.
    rows = [{"iso": ISO3[code], "Country": COUNTRY_NAMES[code], "Bloc": _bloc_name(i)}
            for i, bloc in enumerate(blocs) for code in sorted(bloc) if code in ISO3]
    if not rows:
        return _empty("No bloc to show on the map for this selection.")
    df = pd.DataFrame(rows)
    names = [_bloc_name(i) for i in range(len(blocs))]

    fig = px.choropleth(
        df,
        locations="iso",                    # column with the three-letter ISO codes
        color="Bloc",                       # a category, so each bloc gets one flat colour
        hover_name="Country",               # title of the hover box
        hover_data={"iso": False},          # do not repeat the ISO code in the hover box
        category_orders={"Bloc": names},    # legend in the order Bloc 1, Bloc 2, ...
        color_discrete_map={name: _bloc_color(i) for i, name in enumerate(names)},  # same colours as the network
    )
    # scope="europe" would drop Turkey, the Caucasus, Cyprus and Israel, which Plotly files
    # under Asia. So we keep the world map and choose the frame by hand.
    # The default projection (equirectangular) stretches northern countries sideways.
    # "natural earth" keeps the shapes close to how Europe looks on an ordinary map.
    fig.update_geos(
        projection_type="natural earth", projection_rotation_lon=15,
        lonaxis_range=[-25, 52], lataxis_range=[29, 72],
        showland=True, landcolor=GRID,      # countries without a bloc stay light grey
        showcountries=True, countrycolor="#ffffff",
        showcoastlines=False, showframe=False, bgcolor=SURFACE, resolution=50,
    )
    fig.update_traces(marker_line_color="#ffffff", marker_line_width=0.8)
    # Hover box: country name in bold, then its bloc (the trace name).
    fig.for_each_trace(lambda t: t.update(hovertemplate="<b>%{hovertext}</b><br>" + t.name + "<extra></extra>"))
    _base_layout(fig, "Countries coloured by voting bloc", 560)
    fig.update_layout(legend=dict(title_text="", orientation="h", x=0, y=-0.02, yanchor="top"),
                      margin=dict(b=50))
    return fig


# --- View 2: the matrix ---------------------------------------------------------

def draw_heatmap(pairs, order, blocs):
    """Adjacency matrix of average extra points, countries ordered by bloc."""
    names = [COUNTRY_NAMES[c] for c in order]
    pivot = lambda col: pairs.pivot(index="from_id", columns="to_id", values=col).reindex(index=order, columns=order)
    extra, avg, met = pivot("extra_points"), pivot("avg_points"), pivot("meetings")
    which_bloc = bloc_index(blocs)

    hover = []
    for g in order:
        row = []
        for r in order:
            e = extra.at[g, r]
            if np.isnan(e):
                row.append(f"<b>{COUNTRY_NAMES[g]} → {COUNTRY_NAMES[r]}</b><br>Too few finals together")
            else:
                row.append(f"<b>{COUNTRY_NAMES[g]} → {COUNTRY_NAMES[r]}</b><br>"
                           f"{signed(e)} extra points per contest<br>"
                           f"{avg.at[g, r]:.1f} points on average, {int(met.at[g, r])} finals<br>"
                           f"{_bloc_name(which_bloc.get(g))} → {_bloc_name(which_bloc.get(r))}")
        hover.append(row)

    fig = go.Figure(go.Heatmap(
        z=extra.to_numpy(dtype=float), x=names, y=names, text=hover,
        hovertemplate="%{text}<extra></extra>", hoverongaps=True,
        colorscale=DIVERGING, zmid=0, zmin=-6, zmax=6, xgap=1, ygap=1,
        colorbar=dict(title=dict(text="Extra points<br>(row gives<br>to column)", side="top",
                                 font=dict(size=11, color=INK_SOFT)),
                      outlinewidth=0, thickness=12, len=0.6, **_signed_ticks(-6, 6, 2)),
    ))
    # Outline each bloc so the squares along the diagonal are easy to find.
    start = 0
    present = set(order)
    for i, bloc in enumerate(blocs):
        size = len([c for c in bloc if c in present])
        if size:
            fig.add_shape(type="rect", x0=start - 0.5, x1=start + size - 0.5, y0=start - 0.5, y1=start + size - 0.5,
                          line=dict(color=_bloc_color(i), width=2.5))
            start += size
    every = dict(tickmode="array", tickvals=names)           # one label per country, none skipped
    fig.update_xaxes(every, title=dict(text="Receiving country", standoff=8), tickangle=-90, tickfont=dict(size=9),
                     showgrid=False, side="bottom", constrain="domain")
    fig.update_yaxes(every, title=dict(text="Giving country", standoff=8), autorange="reversed", tickfont=dict(size=9),
                     showgrid=False, scaleanchor="x", scaleratio=1, constrain="domain")
    _base_layout(fig, "Each outlined square on the diagonal is one bloc", 860)
    fig.update_layout(margin=dict(l=140, b=130, t=60, r=10))
    return fig


# --- View 3: one country --------------------------------------------------------

def draw_profile(pairs, code, blocs, top=8):
    """Who one country over-rewards, and who over-rewards it."""
    which_bloc = bloc_index(blocs)
    name = COUNTRY_NAMES[code]
    if pairs[(pairs["from_id"] == code) | (pairs["to_id"] == code)].empty:
        return _empty("No data for this selection")
    gives = pairs[pairs["from_id"] == code].nlargest(top, "extra_points").iloc[::-1]
    gets = pairs[pairs["to_id"] == code].nlargest(top, "extra_points").iloc[::-1]
    fig = make_subplots(rows=1, cols=2, shared_xaxes=True, horizontal_spacing=0.2,
                        subplot_titles=(f"{name} gives extra points to", f"{name} gets extra points from"))
    hi = max([4] + list(gives["extra_points"]) + list(gets["extra_points"]))
    used = set()
    for col, (data, other, verb) in enumerate([(gives, "to_id", "gives"), (gets, "from_id", "gets")], start=1):
        if data.empty:
            continue
        codes = list(data[other])
        used |= {which_bloc.get(c) for c in codes}
        pair = [f"{name} → {COUNTRY_NAMES[c]}" if verb == "gives" else f"{COUNTRY_NAMES[c]} → {name}" for c in codes]
        hover = [f"<b>{p}</b><br>{signed(e)} extra points per contest<br>{a:.1f} points on average, {m} finals<br>"
                 f"{_bloc_name(which_bloc.get(c))}"
                 for p, e, a, m, c in zip(pair, data["extra_points"], data["avg_points"], data["meetings"], codes)]
        fig.add_trace(go.Bar(
            y=[COUNTRY_NAMES[c] for c in codes], x=data["extra_points"], orientation="h", showlegend=False,
            marker=dict(color=[_bloc_color(which_bloc.get(c)) for c in codes], line=dict(color=SURFACE, width=1.5)),
            text=[" " + signed(e) for e in data["extra_points"]], textposition="outside", cliponaxis=False,
            textfont=dict(family=MONO, size=11, color=INK),
            hovertext=hover, hovertemplate="%{hovertext}<extra></extra>",
        ), row=1, col=col)
    # Legend: one entry per bloc that appears in the bars.
    for i in sorted(used, key=lambda i: 99 if i is None else i):
        fig.add_trace(go.Bar(x=[None], y=[None], name=_bloc_name(i), marker_color=_bloc_color(i),
                             showlegend=True, hoverinfo="skip"), row=1, col=1)
    fig.update_xaxes(range=[min(0, gives["extra_points"].min() if not gives.empty else 0) - 0.3, hi * 1.18],
                     showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor=LINE,
                     title=dict(text="Average extra points per contest", font=dict(size=11)),
                     **_signed_ticks(0, hi * 1.18, 1 if hi < 7 else 2))
    fig.update_yaxes(showgrid=False, tickfont=dict(size=12, color=INK_SOFT))
    _base_layout(fig, "", 430)
    fig.update_layout(margin=dict(t=40, l=130), bargap=0.3,
                      legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.2))
    # Subplot titles aligned to the left edge of their own panel.
    for ann, axis in zip(fig.layout.annotations, [fig.layout.xaxis, fig.layout.xaxis2]):
        ann.update(x=axis.domain[0], xanchor="left", font=dict(size=14, color=INK))
    return fig


def draw_jury_vs_public_country(jury_pairs, tele_pairs, code, top=8):
    """For one country, compare the extra points given by its jury and by its public."""
    name = COUNTRY_NAMES[code]
    j = jury_pairs[jury_pairs["from_id"] == code].set_index("to_id")["extra_points"]
    t = tele_pairs[tele_pairs["from_id"] == code].set_index("to_id")["extra_points"]
    both = j.to_frame("jury").join(t.to_frame("televote"), how="inner")
    if both.empty:
        return _empty(f"{name} has no separate jury and televote results in 2016-2023.")
    both = both.loc[both.max(axis=1).nlargest(top).index].iloc[::-1]
    labels = [COUNTRY_NAMES[c] for c in both.index]
    hover = [f"<b>{name} → {COUNTRY_NAMES[c]}</b><br>Jury: {signed(r.jury)}<br>Public: {signed(r.televote)}"
             for c, r in both.iterrows()]
    fig = go.Figure()
    # Plotly stacks grouped horizontal bars bottom-up, so the public trace is added first
    # to appear below the jury bar, as in the legend order.
    fig.add_trace(go.Bar(y=labels, x=both["televote"], name="Public (televote)", orientation="h",
                         marker=dict(color=TELE_COLOR, line=dict(color=SURFACE, width=1)),
                         hovertext=hover, hovertemplate="%{hovertext}<extra></extra>", legendrank=2))
    fig.add_trace(go.Bar(y=labels, x=both["jury"], name="Jury", orientation="h",
                         marker=dict(color=JURY_COLOR, line=dict(color=SURFACE, width=1)),
                         hovertext=hover, hovertemplate="%{hovertext}<extra></extra>", legendrank=1))
    lo, hi = min(0, both.min().min()), max(4, both.max().max())
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor=LINE,
                     range=[lo - 0.5, hi + 0.5],
                     title=dict(text="Average extra points per contest, 2016-2023", font=dict(size=11), standoff=12),
                     **_signed_ticks(lo, hi, 2))
    fig.update_yaxes(tickfont=dict(size=12, color=INK_SOFT))
    _base_layout(fig, f"{name}: does the jury or the public play favourites?", 460)
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.05, margin=dict(l=130, b=60),
                      legend=dict(orientation="h", x=1, xanchor="right", y=1.08, traceorder="normal"))
    return fig


# --- View 4: jury against public, every pair --------------------------------------

def draw_jury_vs_public_scatter(jury_pairs, tele_pairs, highlight=None, n_labels=6):
    """Every pair of countries: extra points from the jury (x) against the public (y)."""
    m = jury_pairs.merge(tele_pairs, on=["from_id", "to_id"], suffixes=("_jury", "_tele"))
    hover = lambda d: [f"<b>{COUNTRY_NAMES[a]} → {COUNTRY_NAMES[b]}</b><br>Jury: {signed(x)}<br>Public: {signed(y)}"
                       for a, b, x, y in zip(d["from_id"], d["to_id"], d["extra_points_jury"], d["extra_points_tele"])]
    lim = (-5, 13)
    fig = go.Figure()
    fig.add_shape(type="line", x0=lim[0], y0=lim[0], x1=lim[1], y1=lim[1], line=dict(color=LINE, width=1.5), layer="below")
    rest = m if highlight is None else m[m["from_id"] != highlight]
    fig.add_trace(go.Scatter(x=rest["extra_points_jury"], y=rest["extra_points_tele"], mode="markers",
                             name="One pair of countries (giver → receiver)",
                             marker=dict(size=7, color=MUTED, opacity=0.35, line=dict(width=0)),
                             hovertext=hover(rest), hovertemplate="%{hovertext}<extra></extra>"))
    if highlight is not None:
        sel = m[m["from_id"] == highlight]
        fig.add_trace(go.Scatter(x=sel["extra_points_jury"], y=sel["extra_points_tele"], mode="markers",
                                 name=f"Votes given by {COUNTRY_NAMES[highlight]}",
                                 marker=dict(size=11, color=INK, line=dict(color=SURFACE, width=1.5)),
                                 hovertext=hover(sel), hovertemplate="%{hovertext}<extra></extra>"))
        to_label = sel.nlargest(4, "extra_points_tele")
    else:
        to_label = m.nlargest(n_labels, "extra_points_tele").iloc[::2]
    for row in to_label.itertuples():
        left = row.extra_points_jury > 5          # near the right edge: put the label on the left
        fig.add_annotation(x=row.extra_points_jury, y=row.extra_points_tele, showarrow=False,
                           text=f"{COUNTRY_NAMES[row.from_id]} → {COUNTRY_NAMES[row.to_id]}",
                           xanchor="right" if left else "left", xshift=-8 if left else 8, yshift=6,
                           font=dict(size=11, color=INK))
    fig.add_annotation(x=-4.6, y=12.6, xanchor="left", yanchor="top", showarrow=False, align="left",
                       text="Above the line:<br>the public favours this<br>country more than the jury",
                       font=dict(size=11, color=INK_SOFT))
    fig.add_annotation(x=12.6, y=-4.6, xanchor="right", yanchor="bottom", showarrow=False, align="right",
                       text="Below the line:<br>the jury favours it more", font=dict(size=11, color=INK_SOFT))
    axis = dict(range=list(lim), showgrid=False, zeroline=True, zerolinecolor=GRID, showline=True,
                linecolor=LINE, **_signed_ticks(-4, 12, 2))
    fig.update_xaxes(title="Extra points from the jury", **axis)
    fig.update_yaxes(title="Extra points from the public (televote)", scaleanchor="x", scaleratio=1, **axis)
    _base_layout(fig, "Every pair of countries that met in 3+ finals, 2016-2023", 680)
    fig.update_layout(legend=dict(orientation="h", x=0, y=-0.14))
    return fig


# --- View 5: do the votes follow migration? ---------------------------------------
def draw_migration_scatter(tele_mig, jury_mig, code=None):
    """Every pair of countries: migrants from the receiver living in the giver (x, log scale)
    against the extra points (y). Left panel: the public. Right panel: the jury.

    The votes given by the country chosen in the app (`code`) are drawn in black, the rest in
    grey (grey for context, ink for the story). The same pairs appear in both panels, so the eye
    can follow them from the public to the jury.
    """
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.04,
                        subplot_titles=("<b>The public</b>: more migrants, more points",
                                        "<b>The jury</b>: almost no relation"))
    for col, d in enumerate([tele_mig, jury_mig], start=1):
        hover = [f"<b>{COUNTRY_NAMES[a]} → {COUNTRY_NAMES[b]}</b><br>"
                 f"{m:,} people born in {COUNTRY_NAMES[b]} live in {COUNTRY_NAMES[a]}<br>Extra points: {signed(e)}"
                 for a, b, m, e in zip(d["from_id"], d["to_id"], d["migrants"], d["extra_points"])]
        fig.add_trace(go.Scatter(x=d["migrants"], y=d["extra_points"], mode="markers", showlegend=False,
                                 marker=dict(size=6, color=MUTED, opacity=0.35, line=dict(width=0)),
                                 hovertext=hover, hovertemplate="%{hovertext}<extra></extra>"), row=1, col=col)
        # Trend: a straight line fitted on the logarithm of the number of migrants.
        slope, intercept = np.polyfit(np.log10(d["migrants"]), d["extra_points"], 1)
        xs = np.array([d["migrants"].min(), d["migrants"].max()])
        fig.add_trace(go.Scatter(x=xs, y=slope * np.log10(xs) + intercept, mode="lines", showlegend=False,
                                 line=dict(color=INK_SOFT, width=2, dash="dash"), hoverinfo="skip"), row=1, col=col)
        if code is not None:
            mask = d["from_id"] == code
            fig.add_trace(go.Scatter(x=d.loc[mask, "migrants"], y=d.loc[mask, "extra_points"], mode="markers",
                                     name=f"Votes given by {COUNTRY_NAMES[code]}", showlegend=(col == 1),
                                     marker=dict(size=10, color=INK, line=dict(color=SURFACE, width=1.5)),
                                     hovertext=[h for h, m in zip(hover, mask) if m],
                                     hovertemplate="%{hovertext}<extra></extra>"), row=1, col=col)
        fig.update_xaxes(type="log", range=[0, 6.7], tickvals=[1, 10, 100, 1000, 10_000, 100_000, 1_000_000],
                         ticktext=["1", "10", "100", "1k", "10k", "100k", "1M"],
                         tickfont=dict(family=MONO, size=11, color=INK_SOFT),
                         showgrid=False, showline=True, linecolor=LINE, row=1, col=col,
                         title="People born in the receiving country<br>who live in the giving country (2020)")
    fig.update_yaxes(range=[-5, 13], showgrid=False, zeroline=True, zerolinecolor=GRID, showline=True,
                     linecolor=LINE, **_signed_ticks(-4, 12, 2))
    fig.update_yaxes(title="Extra points given", row=1, col=1)
    fig.update_annotations(selector=dict(yref="paper"), font=dict(size=13, color=INK), x=0, xanchor="left")
    fig.layout.annotations[1].update(x=0.52)
    _base_layout(fig, "Every pair of countries that met in 3+ finals, 2016-2023", 560)
    fig.update_layout(height=600, margin=dict(t=90, b=90),
                      legend=dict(orientation="h", x=0, y=-0.27, yanchor="top", itemclick=False, itemdoubleclick=False))
    return fig


# --- View 7: two stories the blocs do not tell -------------------------------------
ENEMY_COLOR = "#c0392b"          # the red end of the diverging scale: fewer points than expected


def draw_stories(clean, enemies=("am", "az"), receiver="ua", year=2022):
    """Two dot plots side by side, one row per vote, a line joining the two dots of each row.

    Left: every final where the two `enemies` could vote for each other. Red dot: the points
    one gave the other. Grey dot: the average points the same song got from the other countries.
    Right: the points every country gave to `receiver` in `year`. Black: the public. Grey: the jury.
    """
    a, b = enemies
    d = clean[(clean["vote_type"] == "combined")
              & (((clean["from_id"] == a) & (clean["to_id"] == b)) | ((clean["from_id"] == b) & (clean["to_id"] == a)))]
    d = d.sort_values(["year", "from_id"], ascending=False)           # Plotly draws the first row at the bottom
    rows = [f"{COUNTRY_NAMES[f]} {y}" for f, y in zip(d["from_id"], d["year"])]

    u = clean[(clean["to_id"] == receiver) & (clean["year"] == year)]
    u = u.pivot(index="from_id", columns="vote_type", values="points").sort_values(["televote", "jury"])
    names = [COUNTRY_NAMES[code] for code in u.index]

    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.24, subplot_titles=(
        f"<b>The enemies</b>: {COUNTRY_NAMES[a]} and {COUNTRY_NAMES[b]}",
        f"<b>{COUNTRY_NAMES[receiver]} {year}</b>: public and jury"))
    # The grey lines that join the two dots of every row.
    for col, labels, left, right in [(1, rows, d["points"], d["expected_points"]), (2, names, u["jury"], u["televote"])]:
        for label, x0, x1 in zip(labels, left, right):
            fig.add_trace(go.Scatter(x=[x0, x1], y=[label, label], mode="lines", showlegend=False, hoverinfo="skip",
                                     line=dict(color=GRID, width=2)), row=1, col=col)
    dot = lambda x, y, name, color, size, hover, col: fig.add_trace(
        go.Scatter(x=x, y=y, mode="markers", name=name, marker=dict(size=size, color=color),
                   hovertext=hover, hovertemplate="%{hovertext}<extra></extra>"), row=1, col=col)
    who = [f"<b>{COUNTRY_NAMES[f]} → {COUNTRY_NAMES[t]}, {y}</b>" for f, t, y in zip(d["from_id"], d["to_id"], d["year"])]
    dot(d["expected_points"], rows, "Average points from the other countries", MUTED, 8,
        [f"{w}<br>The other countries gave this song {e:.1f} points on average" for w, e in zip(who, d["expected_points"])], 1)
    dot(d["points"], rows, "Points given to the enemy", ENEMY_COLOR, 10,
        [f"{w}<br>Points given: {p:g}" for w, p in zip(who, d["points"])], 1)
    dot(u["jury"], names, "Jury", JURY_COLOR, 8,
        [f"<b>{n}</b><br>Jury: {j:g} points<br>Public: {t:g} points" for n, j, t in zip(names, u["jury"], u["televote"])], 2)
    dot(u["televote"], names, "Public", TELE_COLOR, 9,
        [f"<b>{n}</b><br>Public: {t:g} points<br>Jury: {j:g} points" for n, j, t in zip(names, u["jury"], u["televote"])], 2)

    points_axis = dict(showgrid=True, gridcolor=GRID, zeroline=False, showline=True, linecolor=LINE,
                       tickfont=dict(family=MONO, size=11, color=INK_SOFT))
    fig.update_xaxes(title="Points (0-12)", range=[-0.5, 7.5], dtick=1, row=1, col=1, **points_axis)
    fig.update_xaxes(title=f"Points given to {COUNTRY_NAMES[receiver]} (0-12)", range=[-0.7, 12.7], dtick=2,
                     row=1, col=2, **points_axis)
    fig.update_yaxes(showgrid=False, tickfont=dict(size=10, color=INK_SOFT), ticks="")
    fig.update_yaxes(range=[-0.8, len(rows) - 0.2], row=1, col=1)
    fig.update_yaxes(range=[-0.8, len(names) - 0.2], row=1, col=2)
    fig.update_annotations(font=dict(size=13, color=INK), xanchor="left")
    fig.layout.annotations[0].update(x=0)
    fig.layout.annotations[1].update(x=0.62)
    _base_layout(fig, "One row per vote: the line joins the two dots", 820)
    fig.update_layout(margin=dict(t=90, b=90),
                      legend=dict(orientation="h", x=0, y=-0.1, yanchor="top", itemclick=False, itemdoubleclick=False))
    return fig
