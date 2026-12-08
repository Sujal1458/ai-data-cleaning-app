# DataCare

Upload a CSV, get a health score, approve cleaning fixes one by one, then ask questions about the data in plain English.

**Live app:** [ADD-YOUR-STREAMLIT-LINK-HERE
](https://datacareai.streamlit.app/)

## What it does

- **Health report.** Scores a file out of 100 and lists what is wrong: blank cells, duplicate rows, numbers or dates stored as text, empty or constant columns, and unusual values.
- **Guided cleaning.** Suggests a fix for each problem. Nothing changes until you tick the fixes and apply them. Every change is written to a log you can download, and you can reset to the original file at any time.
- **Auto charts.** Histograms, category bars, a correlation heatmap and a trend line, chosen from the column types.
- **Ask AI.** An AI model turns a question into a SQL query, DuckDB runs it on the data, and the app shows the query next to the answer. Other questions ("what stands out?", "what should I clean first?") are answered from a summary of the data.

## Design decisions

- **The AI never does the maths.** For calculations it only writes the query. DuckDB computes the numbers, so they come from the data and not from the model.
- **Only read-only queries run.** A single SELECT statement is allowed. Anything else, including file access, is refused before it reaches the database.
- **The AI never sees the whole file.** It receives column names, up to four example values per column, the question and a short summary of the data.
- **Written answers are checked.** Numbers in an AI-written answer are compared with the summary, and a warning appears if one is not in it. This checks numbers only, not wording.
- **It keeps working without the AI.** Health report, cleaning and charts need no API key, and the insights on the Overview page are written by Python.

## Tech stack

Python, pandas, DuckDB, Plotly, Streamlit and the Gemini API (free tier).

## Run it locally

```
git clone https://github.com/Sujal1458/ai-data-cleaning-app.git
cd ai-data-cleaning-app
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

To switch on Ask AI, create `.streamlit/secrets.toml` with one line:

```
GEMINI_API_KEY = "your-key"
```

`sample_data/broken_sales.csv` is a made-up file with planted problems (duplicates, blanks, text-typed numbers and dates, an empty column, fake outliers). `make_broken_csv.py` regenerates it.

## Limitations

- CSV input only, one table at a time, up to 50 MB.
- No forecasting or prediction.
- The free AI tier has usage limits, so Ask AI can occasionally be slow or unavailable.
- Correlations are shown as links, not causes.

## Author

Built by [Sujal Jain](https://github.com/Sujal1458), final-year B.Tech CSE.
