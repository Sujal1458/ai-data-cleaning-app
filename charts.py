import pandas as pd
import plotly.express as px
from health import _is_num

PALETTE = ["#0E6B6B", "#2E9E7E", "#D9972B", "#7C93A3", "#A9C5C9", "#C8B37A"]
MAX_HIST, MAX_BAR = 6, 6


def _nice(name):
    return str(name).replace("_", " ")


def _is_id_like(s, name):
    """A column that identifies rows, like an order number. Tolerates a few repeated rows."""
    n = s.dropna()
    if len(n) == 0:
        return False
    ratio = n.nunique() / len(n)
    if not _is_num(s):
        return ratio >= 0.95                      # almost all different: IDs or names
    clean = str(name).lower().replace(" ", "_")
    named_id = clean == "id" or clean.endswith("_id") or clean.startswith("id_")
    integer_like = bool((n % 1 == 0).all())
    return (named_id and ratio >= 0.5) or (integer_like and ratio >= 0.95)

def build_charts(df):
    out = {"time": [], "hist": [], "bar": [], "heatmap": []}
    num_cols, cat_cols, date_cols = [], [], []

    for c in df.columns:
        s = df[c]
        if pd.api.types.is_datetime64_any_dtype(s):
            if s.notna().sum() >= 2:
                date_cols.append(c)
            continue
        if s.dropna().empty or s.nunique(dropna=True) < 2:
            continue
        if _is_id_like(s, c):
            continue
        if _is_num(s):
            (cat_cols if s.nunique() <= 5 else num_cols).append(c)
        else:
            if s.nunique() <= 30:
                cat_cols.append(c)

    # histograms
    for c in num_cols[:MAX_HIST]:
        fig = px.histogram(df, x=c, nbins=30, color_discrete_sequence=[PALETTE[0]],
                           title=f"How {_nice(c)} is spread out",
                           labels={c: _nice(c)})
        fig.update_layout(yaxis_title="Number of rows", bargap=0.05)
        out["hist"].append((c, fig))

    # bar charts of top values
    for c in cat_cols[:MAX_BAR]:
        vc = df[c].value_counts().head(10).reset_index()
        vc.columns = [c, "rows"]
        vc[c] = vc[c].astype(str)
        fig = px.bar(vc, x=c, y="rows", color_discrete_sequence=[PALETTE[1]],
                     title=f"Most common values in {_nice(c)}",
                     labels={c: _nice(c), "rows": "Number of rows"})
        out["bar"].append((c, fig))

    # correlation heatmap
    if len(num_cols + [c for c in cat_cols if _is_num(df[c])]) >= 2:
        corr_cols = (num_cols + [c for c in cat_cols if _is_num(df[c])])[:10]
        corr = df[corr_cols].corr().round(2)
        corr.columns = [_nice(c) for c in corr.columns]
        corr.index = [_nice(c) for c in corr.index]
        fig = px.imshow(corr, text_auto=".2f", zmin=-1, zmax=1, aspect="auto",
                        color_continuous_scale=[[0, PALETTE[2]], [0.5, "#FFFFFF"], [1, PALETTE[0]]],
                        title="How the number columns move together")
        out["heatmap"].append(("correlation", fig))

    # time trend (first date column)
    if date_cols:
        c = date_cols[0]
        d = df[c].dropna()
        days = (d.max() - d.min()).days
        period = "D" if days <= 62 else "M"
        counts = d.dt.to_period(period).value_counts().sort_index()
        t = pd.DataFrame({"period": counts.index.to_timestamp(), "rows": counts.values})
        fig = px.line(t, x="period", y="rows", markers=True,
                      color_discrete_sequence=[PALETTE[0]],
                      title=f"Rows over time ({_nice(c)}, by {'day' if period == 'D' else 'month'})",
                      labels={"period": "", "rows": "Number of rows"})
        out["time"].append((c, fig))
    return out