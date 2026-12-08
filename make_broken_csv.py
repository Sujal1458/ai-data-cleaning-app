import numpy as np, pandas as pd

rng = np.random.default_rng(42)
n = 300
df = pd.DataFrame({
    "order_id": range(1, n + 1),
    "customer": [f"Customer {i % 90}" for i in range(n)],
    "region": rng.choice(["North", "South", "East", "West", None], n,
                         p=[.25, .25, .2, .15, .15]),
    "price": [f"${int(rng.integers(5, 500)):,}" for _ in range(n)],
    "quantity": rng.integers(1, 10, n).astype(float),
    "order_date": pd.date_range("2025-01-01", periods=n, freq="D").strftime("%d-%m-%Y"),
    "notes": [None] * n,
    "currency": ["INR"] * n,
})
df.loc[rng.choice(n, 25, replace=False), "quantity"] = np.nan
df.loc[[5, 50, 120], "quantity"] = 900
df = pd.concat([df, df.sample(20, random_state=1)], ignore_index=True)
df.to_csv("sample_data/broken_sales.csv", index=False)
print("Saved", df.shape)
