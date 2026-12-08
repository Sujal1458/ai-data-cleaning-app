import json
import re

import duckdb
import pandas as pd

from charts import _is_id_like
from health import _is_num

# Lightest (fastest) free model first, then a stronger backup.
MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
TABLE = "data"


def _n(x):
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def _up(s):
    return s[:1].upper() + s[1:]


# ====================================================================== auto insights (no AI, instant)
def auto_insights(df, r):
    """Plain-English findings written by Python from the health report and simple statistics."""
    out = []

    def add(icon, title, text, tone="info"):
        out.append({"icon": icon, "title": title, "text": text, "tone": tone})

    ov, dup = r["overview"], r["duplicates"]

    problems = []
    if ov["missing_pct"] > 0:
        problems.append(f"{ov['missing_pct']}% of cells are blank")
    if dup["count"] > 0:
        problems.append(f"{dup['count']:,} rows are duplicates")
    if problems:
        add("🩺", "Data quality", _up(" and ".join(problems)) + ". The Clean tab can fix these.", "warn")
    else:
        add("🩺", "Data quality", "No blank cells and no duplicate rows. The data is tidy.", "good")

    miss = r["missing"]
    miss = miss[miss.missing_pct >= 5]
    if not miss.empty:
        w = miss.iloc[0]
        add("🕳️", "Biggest gap",
            f"'{w['column']}' is blank in {w['missing_pct']}% of rows ({int(w['missing']):,} rows).", "warn")

    bad_types = r["num_text"] + r["date_text"]
    if bad_types:
        names = ", ".join(f"'{x['column']}'" for x in bad_types[:3])
        add("🔤", "Wrong data types",
            f"{names} {'look' if len(bad_types) > 1 else 'looks'} like numbers or dates stored as text, "
            "so they can't be added up or charted yet.", "warn")

    num_cols = [c for c in df.columns
                if _is_num(df[c]) and df[c].nunique(dropna=True) > 5 and not _is_id_like(df[c], c)]
    for c in num_cols[:2]:
        s = df[c].dropna()
        mean, med = s.mean(), s.median()
        text = (f"'{c}' averages {_n(mean)}; the middle value is {_n(med)}. "
                f"It ranges from {_n(s.min())} to {_n(s.max())}.")
        if med != 0 and abs(mean - med) / abs(med) > 0.25:
            text += (" The average is well " + ("above" if mean > med else "below")
                     + " the middle value, so a few extreme values are pulling it.")
        add("🔢", f"{c}", text)

    cat_cols = [c for c in df.columns
                if not pd.api.types.is_datetime64_any_dtype(df[c])
                and 2 <= df[c].nunique(dropna=True) <= 30
                and not _is_id_like(df[c], c)
                and (not _is_num(df[c]) or df[c].nunique() <= 5)]
    for c in cat_cols[:2]:
        vc = df[c].value_counts(normalize=True)
        add("🏷️", f"{c}", f"'{vc.index[0]}' is the most common value ({vc.iloc[0] * 100:.1f}% of rows). "
                          f"There are {len(vc)} different values in total.")

    if len(num_cols) >= 2:
        corr = df[num_cols[:10]].corr()
        pairs = []
        for i, a in enumerate(corr.columns):
            for b in corr.columns[i + 1:]:
                v = corr.loc[a, b]
                if pd.notna(v) and 0.3 <= abs(v) < 0.98:
                    pairs.append((abs(v), a, b, v))
        for _, a, b, v in sorted(pairs, reverse=True)[:2]:
            way = "tend to rise together" if v > 0 else "move in opposite directions"
            add("🔗", "A link worth checking",
                f"'{a}' and '{b}' {way} (correlation {v:.2f}). A link is not proof of a cause.")

    for o in r["outliers"][:2]:
        add("⚠️", "Unusual values",
            f"'{o['column']}' has {o['outliers']} value(s) outside {o['lower_limit']} to {o['upper_limit']}. "
            "They may be real, so check before removing.", "warn")

    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]) and df[c].notna().any():
            add("📅", "Time span", f"'{c}' runs from {df[c].min():%d %b %Y} to {df[c].max():%d %b %Y}.")
            break
    return out[:8]


# ====================================================================== AI call
def ask_gemini(prompt, api_key, json_mode=True):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=20_000))
    kwargs = {}
    if json_mode:
        kwargs["config"] = types.GenerateContentConfig(response_mime_type="application/json")
    last_error = None
    for model in MODELS:
        try:
            resp = client.models.generate_content(model=model, contents=prompt, **kwargs)
            text = (resp.text or "").strip()
            if text:
                return text
            last_error = ValueError(f"{model}: empty answer")
        except Exception as e:
            last_error = e
    raise last_error


# ====================================================================== ask AI: question -> SQL -> DuckDB runs it
def schema_text(df):
    lines = []
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_datetime64_any_dtype(s):
            kind = "date"
        elif _is_num(s):
            kind = "number"
        else:
            kind = "text"
        extra = f", {s.nunique(dropna=True)} distinct values" if (kind == "text" or s.nunique() <= 8) else ""
        examples = ", ".join(str(v) for v in s.dropna().astype(str).unique()[:4])
        lines.append(f'- "{c}" ({kind}{extra}); examples: {examples}')
    return "\n".join(lines)


def sql_prompt(question, df, facts=None):
    known = "\n".join(f"- {t}" for t in (facts or [])) or "- (none)"
    return f"""You help a person understand ONE table called {TABLE} ({len(df):,} rows).
Reply with JSON only: {{"mode": "sql" or "answer" or "cannot", "sql": "", "title": "", "answer": "", "reason": ""}}

CHOOSE THE MODE
- "sql": the question needs a calculation on the rows (totals, averages, counts, top-N lists, groups, filters, trends over time). Write the query and a short "title" for it.
- "answer": the question is about meaning, data quality, cleaning, what to analyse next, or how to read the facts. Write the answer yourself in 2 to 6 short sentences, using ONLY the KNOWN FACTS and COLUMNS below. Never invent a number. Never claim a cause. Talk about the data directly and name specific columns and findings; never say "the overview" or "the facts". If asked what was missed, point out the less obvious details: blanks, duplicates, unusual values, columns that need cleaning, and links between columns..
- "cannot": it needs a prediction, outside information, or data that is not in the table. Put a short reason in "reason".

SQL RULES
- ONE read-only SELECT statement (WITH ... SELECT is fine). Nothing else.
- Use only the table {TABLE} and the columns below, with exact names in double quotes.
- Add LIMIT 50 or less, unless the result is a single row.
- Wrap decimal results in ROUND(x, 2).
- Date columns are real dates (use date_trunc or strftime for months and years). Text columns may contain NULL.

COLUMNS
{schema_text(df)}

KNOWN FACTS
{known}

QUESTION: {question}"""


def repair_prompt(question, df, bad_sql, error):
    return f"""This DuckDB query failed. Fix it. Same JSON reply format and rules as before:
{{"sql": "...", "title": "...", "cannot": false, "reason": ""}}
Table: {TABLE}. Columns:
{schema_text(df)}

QUESTION: {question}
FAILED SQL: {bad_sql}
ERROR: {error}"""


def _nums(text):
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def unsupported_numbers(answer, sources):
    """Numbers in a written answer that appear nowhere in the facts. Numbers up to 10 are allowed
    (counting words); small rounding is allowed."""
    allowed = _nums(" ".join(sources))
    bad = []
    for v in _nums(answer):
        if v <= 10:
            continue
        if any(abs(a - v) <= 0.01 * abs(a) + 0.051 for a in allowed):
            continue
        bad.append(v)
    return sorted(set(bad))


def parse_spec(text):
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    spec = json.loads(t)
    if isinstance(spec, list) and spec:
        spec = spec[0]
    if not isinstance(spec, dict):
        raise ValueError("The AI reply was not a query.")
    return spec


FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|pragma|install|load|export|import|"
    r"call|set|checkpoint|vacuum|truncate|read_csv|read_csv_auto|read_parquet|read_json|read_text|glob)\b",
    re.I)
_QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'")


def check_sql(sql):
    """Allow a single read-only SELECT. Anything else is refused before it reaches the database."""
    s = str(sql or "").strip().rstrip(";").strip()
    bare = _QUOTED.sub("", s)
    if not s:
        raise ValueError("The AI didn't write a query.")
    if ";" in bare:
        raise ValueError("Only one query at a time is allowed.")
    if not re.match(r"^\s*(select|with)\b", bare, re.I):
        raise ValueError("Only read-only SELECT queries are allowed.")
    if FORBIDDEN.search(bare):
        raise ValueError("That query uses something that isn't allowed.")
    return s


def _prepare(df):
    d = df.copy()
    for c in d.columns:
        s = d[c]
        if pd.api.types.is_datetime64_any_dtype(s) or _is_num(s) or pd.api.types.is_bool_dtype(s):
            continue
        d[c] = s.map(lambda v: None if pd.isna(v) else str(v))
    return d


def run_sql(df, sql):
    """DuckDB runs the query on a private in-memory copy of the data. Returns a DataFrame."""
    sql = check_sql(sql)
    con = duckdb.connect(":memory:")
    try:
        con.register(TABLE, _prepare(df))
        try:
            con.execute("SET enable_external_access=false")
        except Exception:
            pass
        res = con.execute(sql).fetchdf()
    except duckdb.Error as e:
        raise ValueError("The query didn't run: " + str(e).splitlines()[0][:200])
    finally:
        con.close()
    if res.empty:
        raise ValueError("The query ran but returned no rows.")
    res = res.head(200)
    for c in res.columns:
        if pd.api.types.is_float_dtype(res[c]):
            res[c] = res[c].round(2)
    return res


def _fmt(v):
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return f"{v:,}" if isinstance(v, (int, float)) else str(v)


def describe(title, t):
    """The answer sentence is written by Python, so there is no second AI call and no waiting."""
    title = (str(title or "Result").strip().rstrip(".")) or "Result"
    if t.shape == (1, 1):
        return f"**{title}:** {_fmt(t.iloc[0, 0].item() if hasattr(t.iloc[0, 0], 'item') else t.iloc[0, 0])}"
    n = len(t)
    return f"**{title}** — {n} row{'s' if n != 1 else ''} below."


def answer_question(df, question, api_key, facts=None):
    out = {"text": "", "table": None, "sql": None, "err": None, "mode": None, "bad": []}
    try:
        spec = parse_spec(ask_gemini(sql_prompt(question, df, facts), api_key))
    except Exception as e:
        out["text"] = "I couldn't reach the AI just now. Please try again in a moment."
        out["err"] = f"{type(e).__name__}: {str(e)[:300]}"
        return out

    mode = spec.get("mode") or ("cannot" if spec.get("cannot") else "sql")
    out["mode"] = mode

    if mode == "cannot":
        reason = str(spec.get("reason") or "").strip()
        out["text"] = ("I can't answer that from this table. " + reason).strip()
        return out

    if mode == "answer":
        text = str(spec.get("answer") or "").strip()
        if not text:
            out["text"] = "I couldn't write an answer to that. Try rephrasing it."
            return out
        out["text"] = text
        out["bad"] = unsupported_numbers(text, (facts or []) + [schema_text(df), question, f"{len(df):,}"])
        return out

    sql, title = spec.get("sql"), spec.get("title")
    for attempt in range(2):                      # one automatic repair if the query fails
        out["sql"] = sql
        try:
            out["table"] = run_sql(df, sql)
            out["text"] = describe(title, out["table"])
            return out
        except ValueError as e:
            out["err"] = str(e)
            if attempt == 1 or str(e).startswith(("Only", "That query")):
                break
            try:
                fixed = parse_spec(ask_gemini(repair_prompt(question, df, sql, str(e)), api_key))
                if fixed.get("cannot") or fixed.get("mode") == "cannot":
                    break
                sql, title = fixed.get("sql"), fixed.get("title") or title
            except Exception:
                break
    out["text"] = "I couldn't turn that into a working query. Try rephrasing it, or ask something simpler."
    return out


def suggested_questions(df):
    nums = [c for c in df.columns if _is_num(df[c]) and df[c].nunique(dropna=True) > 5
            and not _is_id_like(df[c], c)]
    cats = [c for c in df.columns if not pd.api.types.is_datetime64_any_dtype(df[c])
            and 2 <= df[c].nunique(dropna=True) <= 15 and not _is_id_like(df[c], c)]
    qs = ["What stands out in my data?", "What should I clean first?", "How many rows are there?"]
    if nums and cats:
        qs.append(f"What is the average {nums[0]} by {cats[0]}?")
        qs.append(f"Show the top 5 {cats[0]} by total {nums[0]}")
    if cats:
        qs.append(f"How many rows are there for each {cats[0]}?")
    if nums:
        qs.append(f"What is the highest {nums[0]}?")
    return qs[:6]