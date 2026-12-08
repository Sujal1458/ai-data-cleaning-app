import warnings
import pandas as pd

def _is_num(s):
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)

def _text_cols(df):
    return [c for c in df.columns
            if not _is_num(df[c])
            and not pd.api.types.is_datetime64_any_dtype(df[c])
            and not pd.api.types.is_bool_dtype(df[c])]

def _num_cols(df):
    return [c for c in df.columns if _is_num(df[c])]

def overview(df):
    return {"rows": len(df), "cols": df.shape[1],
            "memory_mb": round(df.memory_usage(deep=True).sum() / 1024**2, 2),
            "numeric": len(_num_cols(df)), "text": len(_text_cols(df)),
            "missing_pct": round(df.isna().sum().sum() / max(df.size, 1) * 100, 1)}

def missing_table(df):
    m = df.isna().sum()
    t = pd.DataFrame({"column": m.index, "missing": m.values,
                      "missing_pct": (m.values / len(df) * 100).round(1)})
    t["severity"] = pd.cut(t.missing_pct, [-0.1, 0, 10, 40, 100.1],
                           labels=["None", "Low", "Medium", "High"]).astype(str)
    return t.sort_values("missing_pct", ascending=False).reset_index(drop=True)

def duplicate_info(df):
    mask = df.duplicated(keep="first")
    return {"count": int(mask.sum()), "pct": round(mask.mean() * 100, 1),
            "examples": df[mask].head(5)}

def numbers_as_text(df):
    """Text columns where >=90% of values become numbers after removing $ , % spaces."""
    out = []
    for c in _text_cols(df):
        s = df[c].dropna().astype(str)
        if s.empty:
            continue
        cleaned = s.str.replace(r"[,\s$€£₹%]", "", regex=True)
        share = pd.to_numeric(cleaned, errors="coerce").notna().mean()
        if share >= 0.9:
            out.append({"column": c, "issue": "Numbers stored as text",
                        "convertible_pct": round(share * 100, 1), "example": s.iloc[0]})
    return out

def dates_as_text(df, exclude=()):
    """Text columns where >=90% of values parse as dates (day first)."""
    out = []
    for c in _text_cols(df):
        if c in exclude:
            continue
        s = df[c].dropna().astype(str)
        if len(s) < 5:
            continue
        s = s.sample(min(len(s), 500), random_state=0)
        if s.str.contains(r"\d").mean() < 0.9:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed = pd.to_datetime(s, errors="coerce", dayfirst=True)
        share = parsed.notna().mean()
        if share >= 0.9:
            out.append({"column": c, "issue": "Dates stored as text",
                        "convertible_pct": round(share * 100, 1), "example": s.iloc[0]})
    return out

def empty_constant(df):
    empty = [c for c in df.columns if df[c].isna().all()]
    const = [c for c in df.columns if c not in empty and df[c].nunique(dropna=True) == 1]
    return empty, const

def outliers(df):
    """IQR rule: a value is an outlier if it lies 1.5 x IQR beyond the quartiles."""
    out = []
    for c in _num_cols(df):
        s = df[c].dropna()
        if len(s) < 10:
            continue
        if s.nunique() <= 5:
            continue
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr == 0:
            continue
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        n = int(((s < lo) | (s > hi)).sum())
        if n:
            out.append({"column": c, "outliers": n, "pct": round(n / len(s) * 100, 1),
                        "lower_limit": round(lo, 2), "upper_limit": round(hi, 2)})
    return out

def health_score(df, dup, num_text, date_text, empty, const, outl):
    """100 minus capped penalties. Every point lost is explained in the app."""
    miss_pct = df.isna().sum().sum() / max(df.size, 1) * 100
    parts = {
        "Missing values": min(30, miss_pct * 1.5),
        "Duplicate rows": min(20, dup["pct"] * 2),
        "Wrong data types": min(20, 5 * (len(num_text) + len(date_text))),
        "Empty or constant columns": min(15, 5 * (len(empty) + len(const))),
        "Outliers": min(15, 3 * sum(1 for o in outl if o["pct"] >= 1)),
    }
    score = round(max(0, 100 - sum(parts.values())))
    return score, {k: round(v, 1) for k, v in parts.items()}

def health_report(df):
    ov = overview(df)
    miss = missing_table(df)
    dup = duplicate_info(df)
    nt = numbers_as_text(df)
    dt = dates_as_text(df, exclude={x["column"] for x in nt})
    empty, const = empty_constant(df)
    outl = outliers(df)
    score, parts = health_score(df, dup, nt, dt, empty, const, outl)
    return {"overview": ov, "missing": miss, "duplicates": dup, "num_text": nt,
            "date_text": dt, "empty": empty, "constant": const, "outliers": outl,
            "score": score, "score_parts": parts}
    