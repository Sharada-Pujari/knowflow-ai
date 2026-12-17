"""Sales metrics. Money is summed in integer cents. The language model never does the arithmetic."""

import io
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ("order_date", "product", "quantity", "unit_price")
MAX_ROWS = 100_000


class AnalysisError(Exception):
    def __init__(self, detail: str, status_code: int = 422) -> None:
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def money(cents: int) -> str:
    value = (Decimal(cents) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{value:.2f}"


def _parse_cents(raw: str) -> int | None:
    text = (raw or "").strip().replace(",", "")
    if not text:
        return None
    try:
        amount = Decimal(text)
    except Exception:
        return None
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def load_table(filename: str, data: bytes) -> pd.DataFrame:
    suffix = filename.lower().rsplit(".", 1)[-1]
    try:
        if suffix == "csv":
            frame = pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False)
        elif suffix == "xlsx":
            frame = pd.read_excel(io.BytesIO(data), dtype=str)
            frame = frame.fillna("")
            frame = frame.astype(str)
        else:
            raise AnalysisError("Upload a CSV or Excel file", 415)
    except AnalysisError:
        raise
    except Exception as exc:
        raise AnalysisError("Could not read this spreadsheet") from exc
    frame.columns = [str(column).strip() for column in frame.columns]
    if len(frame) > MAX_ROWS:
        raise AnalysisError("Spreadsheet is too large", 413)
    if len(frame) == 0:
        raise AnalysisError("The spreadsheet has no rows")
    return frame


def analyze_frame(frame: pd.DataFrame) -> dict:
    missing_cols = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing_cols:
        raise AnalysisError("Missing columns: " + ", ".join(missing_cols))

    parsed_dates = pd.to_datetime(frame["order_date"], errors="coerce")
    missing = {
        "order_date": int(parsed_dates.isna().sum()),
        "product": int(frame["product"].str.strip().eq("").sum()),
        "quantity": int(frame["quantity"].map(lambda value: _parse_cents(value) is None).sum()),
        "unit_price": int(frame["unit_price"].map(lambda value: _parse_cents(value) is None).sum()),
    }

    rows: list[dict] = []
    for index, record in frame.iterrows():
        product = str(record["product"]).strip()
        quantity_cents = _parse_cents(str(record["quantity"]))
        price_cents = _parse_cents(str(record["unit_price"]))
        date = parsed_dates.loc[index]
        if not product or quantity_cents is None or price_cents is None or pd.isna(date):
            continue
        quantity = Decimal(quantity_cents) / Decimal(100)
        price = Decimal(price_cents) / Decimal(100)
        revenue_cents = int((quantity * price * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        rows.append(
            {
                "order_date": date.strftime("%Y-%m-%d"),
                "month": date.strftime("%Y-%m"),
                "product": product,
                "quantity_cents": quantity_cents,
                "revenue_cents": revenue_cents,
            }
        )
    if not rows:
        raise AnalysisError("No usable orders were found")

    table = pd.DataFrame(rows)
    total_cents = int(table["revenue_cents"].sum())
    order_count = int(len(table))
    by_product = (
        table.groupby("product", as_index=False)[["revenue_cents", "quantity_cents"]]
        .sum()
        .sort_values(["revenue_cents", "product"], ascending=[False, True])
    )
    by_month = table.groupby("month", as_index=False)["revenue_cents"].sum().sort_values("month")

    revenues = table["revenue_cents"].to_numpy(dtype=float) / 100.0
    mean = float(np.mean(revenues))
    std = float(np.std(revenues, ddof=1)) if len(revenues) > 1 else 0.0
    anomalies = _anomalies(table, revenues)

    top = by_product.iloc[0]
    recommendations = [
        f"Total revenue is {money(total_cents)}.",
        f"Average order value is {money(int(round(total_cents / order_count)))}.",
        f"{top['product']} has the highest revenue at {money(int(top['revenue_cents']))}.",
    ]
    if anomalies:
        recommendations.append(f"{len(anomalies)} orders look unusual compared with the rest.")
    missing_total = sum(missing.values())
    if missing_total:
        recommendations.append(f"{missing_total} values are missing or unusable.")

    return {
        "row_count": int(len(frame)),
        "valid_orders": order_count,
        "missing_values": missing,
        "revenue": money(total_cents),
        "average_order_value": money(int(round(total_cents / order_count))),
        "product_performance": [
            {
                "product": str(item["product"]),
                "revenue": money(int(item["revenue_cents"])),
                "quantity": _quantity(int(item["quantity_cents"])),
            }
            for item in by_product.to_dict("records")
        ],
        "monthly_trend": [
            {"month": str(item["month"]), "revenue": money(int(item["revenue_cents"]))}
            for item in by_month.to_dict("records")
        ],
        "anomalies": anomalies,
        "statistics": {
            "mean_line_revenue": f"{mean:.2f}",
            "sample_std_line_revenue": f"{std:.2f}",
        },
        "recommendations": recommendations,
    }


def _quantity(cents: int) -> str:
    value = Decimal(cents) / Decimal(100)
    if value == value.to_integral():
        return str(int(value))
    return f"{value.quantize(Decimal('0.01'))}"


def _anomalies(table: pd.DataFrame, revenues: np.ndarray) -> list[dict]:
    """Modified z-score from the median absolute deviation. Flags robust outliers."""
    if len(revenues) < 4:
        return []
    median = float(np.median(revenues))
    mad = float(np.median(np.abs(revenues - median)))
    if mad == 0:
        return []
    modified_z = 0.6745 * (revenues - median) / mad
    found = []
    for position, score in enumerate(modified_z):
        if abs(float(score)) < 3.5:
            continue
        row = table.iloc[position]
        found.append(
            {
                "order_date": str(row["order_date"]),
                "product": str(row["product"]),
                "quantity": _quantity(int(row["quantity_cents"])),
                "revenue": money(int(row["revenue_cents"])),
                "modified_z": round(float(score), 2),
            }
        )
    return found


def summarize(result: dict) -> str:
    return " ".join(result["recommendations"])
