import warnings
import pandas as pd
from health import _is_num

NUM_STRIP = r"[,\s$€£₹%]"
ORDER = ["num_text", "date_text", "drop_col", "dups", "missing", "outliers"]


def _suggestion(kind, column, title, detail, options, default=None, default_on=True):
    sid = f"{kind}::{column}" if column else kind
    return {"id": sid, "kind": kind, "column": column, "title": title, "detail": detail,
            "options": options, "default": default or options[0], "default_on": default_on}


def build_suggestions(df, r):
    """Turn the health report into a list of suggested fixes."""
    sugg = []
    num_text = {x["column"] for x in r["num_text"]}
    date_text = {x["column"] for x in r["date_text"]}
    empty, const = set(r["empty"]), set(r["constant"])

    for x in r["num_text"]:
        c = x["column"]
        sugg.append(_suggestion(
            "num_text", c, f"Convert '{c}' to numbers",
            f"{x['convertible_pct']}% of values look like numbers (example: {x['example']}).",
            ["Convert to numbers"]))

    for x in r["date_text"]:
        c = x["column"]
        sugg.append(_suggestion(
            "date_text", c, f"Convert '{c}' to dates",
            f"{x['convertible_pct']}% of values look like dates (example: {x['example']}). Day comes first.",
            ["Convert to dates"]))

    for c in r["empty"]:
        sugg.append(_suggestion("drop_col", c, f"Remove empty column '{c}'",
                                "Every value is blank, so it carries no information.",
                                ["Drop column"]))
    for c in r["constant"]:
        sugg.append(_suggestion("drop_col", c, f"Remove constant column '{c}'",
                                "Every row has the same value, so it tells you nothing.",
                                ["Drop column"]))

    d = r["duplicates"]
    if d["count"] > 0:
        sugg.append(_suggestion("dups", None, f"Remove {d['count']:,} duplicate rows",
                                "These rows repeat an earlier row exactly. The first copy is kept.",
                                ["Remove duplicate rows"]))

    for _, row in r["missing"].iterrows():
        c = row["column"]
        if row["missing"] == 0 or c in empty:
            continue
        if c in date_text or pd.api.types.is_datetime64_any_dtype(df[c]):
            opts, default = ["Drop rows with missing", "Leave as is"], "Leave as is"
        elif c in num_text or _is_num(df[c]):
            opts = ["Fill with median", "Fill with average", "Drop rows with missing", "Leave as is"]
            default = "Fill with median"
        else:
            opts = ["Fill with 'Unknown'", "Fill with most common value",
                    "Drop rows with missing", "Leave as is"]
            default = "Fill with 'Unknown'"
        if row["missing_pct"] > 60:
            opts = ["Drop column"] + opts
            default = "Drop column"
        sugg.append(_suggestion(
            "missing", c, f"Handle blanks in '{c}'",
            f"{int(row['missing']):,} blank values ({row['missing_pct']}% of rows).",
            opts, default))

    for o in r["outliers"]:
        c = o["column"]
        if c in empty:
            continue
        sugg.append(_suggestion(
            "outliers", c, f"Unusual values in '{c}'",
            f"{o['outliers']} value(s) fall outside {o['lower_limit']} to {o['upper_limit']}. "
            "They may be real, so the default is to leave them.",
            ["Leave as is", "Cap at the limits", "Remove those rows"],
            default_on=False))
    return sugg


def _fill(out, col, option, log):
    s = out[col]
    n = int(s.isna().sum())
    if option == "Fill with median" and _is_num(s):
        val = s.median(); text = f"blanks filled with the median ({round(float(val), 2)})"
    elif option == "Fill with average" and _is_num(s):
        val = s.mean(); text = f"blanks filled with the average ({round(float(val), 2)})"
    elif option == "Fill with 'Unknown'" and not _is_num(s):
        val = "Unknown"; text = "blanks filled with 'Unknown'"
    elif option == "Fill with most common value":
        m = s.mode(dropna=True)
        if m.empty:
            return out
        val = m.iloc[0]; text = f"blanks filled with the most common value ({val})"
    else:
        return out
    out[col] = s.fillna(val)
    log.append({"action": "Filled blanks", "column": col, "rows_affected": n, "detail": text})
    return out


def apply_fixes(df, chosen):
    """Apply approved fixes to a COPY of the data. Returns (new_df, log)."""
    out, log = df.copy(), []
    chosen = sorted(chosen, key=lambda c: ORDER.index(c["kind"]))

    for c in chosen:
        kind, col, opt = c["kind"], c["column"], c["option"]
        if col is not None and col not in out.columns:
            continue

        if kind == "num_text":
            s = out[col]
            cleaned = s.astype(str).str.replace(NUM_STRIP, "", regex=True).where(s.notna())
            conv = pd.to_numeric(cleaned, errors="coerce")
            failed = int(conv.isna().sum() - s.isna().sum())
            out[col] = conv
            log.append({"action": "Converted to numbers", "column": col,
                        "rows_affected": int(conv.notna().sum()),
                        "detail": f"{failed} value(s) could not be converted and became blank"})

        elif kind == "date_text":
            s = out[col]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                conv = pd.to_datetime(s, errors="coerce", dayfirst=True)
            failed = int(conv.isna().sum() - s.isna().sum())
            out[col] = conv
            log.append({"action": "Converted to dates", "column": col,
                        "rows_affected": int(conv.notna().sum()),
                        "detail": f"{failed} value(s) could not be converted and became blank"})

        elif kind == "drop_col":
            out = out.drop(columns=[col])
            log.append({"action": "Dropped column", "column": col,
                        "rows_affected": len(out), "detail": "column removed"})

        elif kind == "dups":
            before = len(out)
            out = out.drop_duplicates(keep="first").reset_index(drop=True)
            log.append({"action": "Removed duplicate rows", "column": "(all columns)",
                        "rows_affected": before - len(out),
                        "detail": f"{before:,} rows became {len(out):,}"})

        elif kind == "missing":
            if opt == "Leave as is":
                continue
            if opt == "Drop column":
                out = out.drop(columns=[col])
                log.append({"action": "Dropped column", "column": col,
                            "rows_affected": len(out), "detail": "too many blanks (over 60%)"})
            elif opt == "Drop rows with missing":
                before = len(out)
                out = out[out[col].notna()].reset_index(drop=True)
                log.append({"action": "Removed rows with blanks", "column": col,
                            "rows_affected": before - len(out),
                            "detail": f"{before:,} rows became {len(out):,}"})
            else:
                out = _fill(out, col, opt, log)

        elif kind == "outliers":
            if opt == "Leave as is" or not _is_num(out[col]):
                continue
            s = out[col]
            q1, q3 = s.quantile([0.25, 0.75])
            iqr = q3 - q1
            if iqr == 0:
                continue
            lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            mask = (s < lo) | (s > hi)
            n = int(mask.sum())
            if n == 0:
                continue
            if opt == "Cap at the limits":
                out[col] = s.clip(lo, hi)
                log.append({"action": "Capped unusual values", "column": col, "rows_affected": n,
                            "detail": f"values outside {round(float(lo), 2)} to {round(float(hi), 2)} limited to those limits"})
            elif opt == "Remove those rows":
                out = out[~mask].reset_index(drop=True)
                log.append({"action": "Removed rows with unusual values", "column": col,
                            "rows_affected": n, "detail": f"{n} rows removed"})
    return out, log