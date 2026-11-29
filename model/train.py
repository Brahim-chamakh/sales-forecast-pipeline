"""Reproducible training script (mirrors train.ipynb). Run inside the same
Linux/Python environment that will serve the model, to avoid cross-platform
numpy pickle incompatibilities between training and inference."""

from importlib.metadata import version
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

HERE = Path(__file__).parent
DATASET = HERE.parent / "dataset" / "Online Retail.xlsx"

transactions = pd.read_excel(
    DATASET,
    usecols=["InvoiceNo", "StockCode", "Quantity", "InvoiceDate"],
    dtype={"InvoiceNo": "string", "StockCode": "string"},
)
print(f"Rows loaded: {len(transactions):,}")

clean = transactions.dropna()
sales = clean.loc[~clean["InvoiceNo"].str.upper().str.startswith("C") & clean["Quantity"].gt(0)].copy()
sales["week_start"] = sales["InvoiceDate"].dt.to_period("W-SUN").dt.start_time

weekly_sales = (
    sales.groupby(["StockCode", "week_start"], as_index=False)["Quantity"]
    .sum()
    .rename(columns={"StockCode": "product_id", "Quantity": "units_sold"})
)
print(f"Product-week rows: {len(weekly_sales):,}")

weeks = pd.DataFrame({"week_start": pd.date_range("2010-12-06", "2011-11-28", freq="W-MON")})
complete_sales = weekly_sales.loc[weekly_sales["week_start"].isin(weeks["week_start"])].copy()

first_sales = (
    complete_sales.groupby("product_id", as_index=False)["week_start"]
    .min()
    .rename(columns={"week_start": "first_week"})
)
calendar = first_sales.merge(weeks, how="cross")
calendar = calendar.loc[calendar["week_start"].ge(calendar["first_week"])]

weekly_panel = (
    calendar[["product_id", "week_start"]]
    .merge(complete_sales, on=["product_id", "week_start"], how="left")
    .sort_values(["product_id", "week_start"])
    .reset_index(drop=True)
)
weekly_panel["units_sold"] = weekly_panel["units_sold"].fillna(0).astype(int)
print(f"Complete weeks: {len(weeks)}")

forecast_data = weekly_panel.rename(
    columns={"week_start": "forecast_week_start", "units_sold": "target_units"}
).copy()
product_sales = forecast_data.groupby("product_id")["target_units"]
feature_columns = []
for lag in range(1, 5):
    column = f"units_{lag}w_ago"
    forecast_data[column] = product_sales.shift(lag)
    feature_columns.append(column)

forecast_data = forecast_data.dropna(subset=feature_columns).copy()
forecast_data[feature_columns] = forecast_data[feature_columns].astype(int)
forecast_data = forecast_data.loc[forecast_data[feature_columns].sum(axis=1).gt(0)].copy()

test_start = weeks["week_start"].iloc[-8]
train = forecast_data.loc[forecast_data["forecast_week_start"].lt(test_start)].copy()
test = forecast_data.loc[forecast_data["forecast_week_start"].ge(test_start)].copy()
print(f"Test starts: {test_start.date()}")
print(f"Training rows: {len(train):,}")
print(f"Test rows: {len(test):,}")

X_train, y_train = train[feature_columns], train["target_units"]
X_test, y_test = test[feature_columns], test["target_units"]

model = HistGradientBoostingRegressor(
    loss="poisson", max_iter=100, max_leaf_nodes=15, early_stopping=False, random_state=42
)
model.fit(X_train, y_train)

baseline_pred = X_test["units_1w_ago"]
model_pred = model.predict(X_test)
print("Baseline  MAE/RMSE:", round(mean_absolute_error(y_test, baseline_pred), 2), round(mean_squared_error(y_test, baseline_pred) ** 0.5, 2))
print("Model     MAE/RMSE:", round(mean_absolute_error(y_test, model_pred), 2), round(mean_squared_error(y_test, model_pred) ** 0.5, 2))

model_path = HERE / "model-1.0.0.joblib"
joblib.dump({"model": model, "model_version": "1.0.0", "feature_columns": feature_columns}, model_path)

packages = ["pandas", "openpyxl", "scikit-learn", "joblib", "numpy", "scipy"]
(HERE / "requirements.txt").write_text(
    "\n".join(f"{name}=={version(name)}" for name in packages) + "\n", encoding="utf-8"
)
print(f"Saved {model_path} — {model_path.stat().st_size / 1_000_000:.3f} MB")
