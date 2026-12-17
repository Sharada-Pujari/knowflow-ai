"""Sales figures are calculated in Python."""

import io
from pathlib import Path

import pandas as pd

from tests.conftest import register_and_login

ROOT = Path(__file__).resolve().parents[2]
SALES = (ROOT / "sample_data" / "sales_orders.csv").read_bytes()


def test_sample_sales_numbers(client) -> None:
    headers = register_and_login(client, "ada@example.com")
    uploaded = client.post(
        "/api/analytics/upload",
        headers=headers,
        files={"file": ("sales_orders.csv", SALES, "text/csv")},
    )
    assert uploaded.status_code == 201, uploaded.text
    result = client.post("/api/analytics/analyze", headers=headers, json={})
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["revenue"] == "2150.00"
    assert body["average_order_value"] == "358.33"
    assert body["product_performance"][0]["product"] == "Gadget"
    assert body["product_performance"][0]["revenue"] == "2080.00"
    assert body["monthly_trend"][0] == {"month": "2026-01", "revenue": "30.00"}
    assert body["monthly_trend"][2] == {"month": "2026-03", "revenue": "2040.00"}
    assert any(item["quantity"] == "100" for item in body["anomalies"])
    assert body["recommendations"][0] == "Total revenue is 2150.00."
    assert "2150.00" in body["recommendations"][0]


def test_missing_columns_and_dirty_rows(client) -> None:
    headers = register_and_login(client, "ada@example.com")
    bad = client.post(
        "/api/analytics/upload",
        headers=headers,
        files={"file": ("bad.csv", b"name,notes\nA,hello\n", "text/csv")},
    )
    assert bad.status_code == 422

    dirty = (
        "order_date,product,quantity,unit_price\n"
        "2026-01-05,Widget,2,10.00\n"
        "2026-01-06,,1,10.00\n"
        "not-a-date,Gadget,1,20.00\n"
        "2026-02-01,Gadget,3,20.00\n"
        "2026-03-01,Widget,4,10.00\n"
        "2026-04-01,Widget,50,10.00\n"
    )
    uploaded = client.post(
        "/api/analytics/upload",
        headers=headers,
        files={"file": ("dirty.csv", dirty.encode(), "text/csv")},
    )
    assert uploaded.status_code == 201, uploaded.text
    body = client.post(
        "/api/analytics/analyze",
        headers=headers,
        json={"dataset_id": uploaded.json()["id"]},
    ).json()
    assert body["missing_values"]["product"] == 1
    assert body["missing_values"]["order_date"] == 1
    assert body["revenue"] == "620.00"


def test_excel_upload_and_owner_isolation(client) -> None:
    admin = register_and_login(client, "ada@example.com")
    frame = pd.read_csv(io.BytesIO(SALES))
    buffer = io.BytesIO()
    frame.to_excel(buffer, index=False)
    uploaded = client.post(
        "/api/analytics/upload",
        headers=admin,
        files={"file": ("sales_orders.xlsx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert uploaded.status_code == 201, uploaded.text
    other = client.post(
        "/api/auth/register",
        headers=admin,
        json={"email": "bea@example.com", "name": "Bea", "password": "password123", "role": "analyst"},
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    hidden = client.post(
        "/api/analytics/analyze",
        headers=other_headers,
        json={"dataset_id": uploaded.json()["id"]},
    )
    assert hidden.status_code == 404
    own = client.post("/api/analytics/analyze", headers=other_headers, json={})
    assert own.status_code == 404
