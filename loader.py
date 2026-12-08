import pandas as pd

MAX_MB = 50

def load_csv(file):
    """Read an uploaded CSV. Raises ValueError with a friendly message on any problem."""
    size_mb = file.size / (1024 * 1024)
    if size_mb > MAX_MB:
        raise ValueError(f"This file is {size_mb:.0f} MB. Please upload a file under {MAX_MB} MB.")

    df = None
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            file.seek(0)
            df = pd.read_csv(file, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            raise ValueError("This file is empty.")
        except pd.errors.ParserError:
            raise ValueError("We couldn't read this file as a CSV. Please check the format.")
    if df is None:
        raise ValueError("We couldn't read this file's text encoding.")

    df.columns = [str(c).strip() for c in df.columns]
    if len(df) == 0:
        raise ValueError("This file has column names but no rows.")
    if df.shape[1] < 2:
        raise ValueError("This file has only one column. Is it a CSV with commas?")
    return df
