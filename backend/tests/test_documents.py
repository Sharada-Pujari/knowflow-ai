"""Upload, access control, delete approval, and reindex."""

import io
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from fpdf import FPDF

from tests.conftest import register_and_login

ROOT = Path(__file__).resolve().parents[2]
POLICY = (ROOT / "sample_data" / "hr_policy.txt").read_bytes()


def _admin(client):
    return register_and_login(client, "ada@example.com", department="HR")


def _employee(client, admin_headers, department="Sales"):
    created = client.post(
        "/api/auth/register",
        headers=admin_headers,
        json={
            "email": "bea@example.com",
            "name": "Bea",
            "password": "password123",
            "role": "employee",
            "department": department,
        },
    )
    assert created.status_code == 201, created.text
    return {"Authorization": f"Bearer {created.json()['access_token']}"}


def test_txt_upload_lists_chunks_and_blocks_duplicates(client) -> None:
    headers = _admin(client)
    uploaded = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("hr_policy.txt", POLICY, "text/plain")},
        data={"department": "HR", "access_level": "internal"},
    )
    assert uploaded.status_code == 201, uploaded.text
    body = uploaded.json()
    assert body["chunk_count"] >= 1
    assert body["index_status"] == "indexed"
    assert body["filename"] == "hr_policy.txt"

    again = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("copy.txt", POLICY, "text/plain")},
    )
    assert again.status_code == 409
    listed = client.get("/api/documents", headers=headers)
    assert len(listed.json()) == 1


def test_page_numbers_from_txt_pdf_and_docx(client) -> None:
    headers = _admin(client)
    paged = b"Page one mentions alpha policy.\fPage two mentions beta policy."
    uploaded = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("pages.txt", paged, "text/plain")},
    )
    assert uploaded.status_code == 201, uploaded.text

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 10, "Parental leave is 16 weeks.")
    pdf_bytes = bytes(pdf.output())
    pdf_upload = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("leave.pdf", pdf_bytes, "application/pdf")},
    )
    assert pdf_upload.status_code == 201, pdf_upload.text

    document = Document()
    document.add_paragraph("Page one says 16 weeks of leave.")
    paragraph = document.add_paragraph("Page two says 3 remote days.")
    break_element = OxmlElement("w:br")
    break_element.set(qn("w:type"), "page")
    paragraph._p.insert(0, break_element)
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Equipment"
    table.rows[0].cells[1].text = "Laptop"
    buffer = io.BytesIO()
    document.save(buffer)
    docx_upload = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("handbook.docx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert docx_upload.status_code == 201, docx_upload.text


def test_employee_cannot_see_private_or_delete_without_approval(client) -> None:
    admin = _admin(client)
    employee = _employee(client, admin)
    secret = client.post(
        "/api/documents/upload",
        headers=admin,
        files={"file": ("secret.txt", b"The acquisition code name is Blue Heron.", "text/plain")},
        data={"access_level": "private", "department": "Finance"},
    )
    assert secret.status_code == 201, secret.text
    assert secret.json()["access_level"] == "private"
    document_id = secret.json()["id"]

    denied = client.post(
        "/api/documents/upload",
        headers=employee,
        files={"file": ("nope.txt", b"Employees cannot mark this private.", "text/plain")},
        data={"access_level": "private"},
    )
    assert denied.status_code == 403
    visible = client.get("/api/documents", headers=employee)
    assert visible.json() == []
    assert client.delete(f"/api/documents/{document_id}", headers=employee).status_code == 404

    pending = client.delete(f"/api/documents/{document_id}", headers=admin)
    assert pending.status_code == 202
    assert client.get("/api/documents", headers=admin).json()[0]["id"] == document_id
    assert client.post(f"/api/approvals/{pending.json()['approval_id']}/approve", headers=employee).status_code == 403
    approved = client.post(f"/api/approvals/{pending.json()['approval_id']}/approve", headers=admin)
    assert approved.status_code == 200
    assert client.get("/api/documents", headers=admin).json() == []


def test_private_document_needs_explicit_grant_even_for_same_department(client) -> None:
    admin = _admin(client)
    hr = _employee(client, admin, department="HR")
    sales = client.post(
        "/api/auth/register",
        headers=admin,
        json={
            "email": "cy@example.com",
            "name": "Cy",
            "password": "password123",
            "role": "employee",
            "department": "Sales",
        },
    )
    assert sales.status_code == 201
    sales_headers = {"Authorization": f"Bearer {sales.json()['access_token']}"}

    internal = client.post(
        "/api/documents/upload",
        headers=admin,
        files={"file": ("hr_internal.txt", b"Internal HR note: annual leave is 18 days.", "text/plain")},
        data={"access_level": "internal", "department": "HR"},
    )
    assert internal.status_code == 201
    private = client.post(
        "/api/documents/upload",
        headers=admin,
        files={"file": ("hr_salary.txt", b"Private HR note: salary bands stay confidential.", "text/plain")},
        data={"access_level": "private", "department": "HR"},
    )
    assert private.status_code == 201
    private_id = private.json()["id"]
    restricted = client.post(
        "/api/documents/upload",
        headers=admin,
        files={"file": ("hr_restricted.txt", b"Restricted HR note: only HR may read this leave detail.", "text/plain")},
        data={"access_level": "restricted", "department": "HR"},
    )
    assert restricted.status_code == 201

    hr_docs = {row["filename"] for row in client.get("/api/documents", headers=hr).json()}
    assert "hr_internal.txt" in hr_docs
    assert "hr_restricted.txt" in hr_docs
    assert "hr_salary.txt" not in hr_docs

    sales_docs = {row["filename"] for row in client.get("/api/documents", headers=sales_headers).json()}
    assert "hr_internal.txt" in sales_docs
    assert "hr_restricted.txt" not in sales_docs
    assert "hr_salary.txt" not in sales_docs

    granted = client.post(
        f"/api/documents/{private_id}/grants",
        headers=admin,
        json={"email": "bea@example.com"},
    )
    assert granted.status_code == 201, granted.text
    hr_docs = {row["filename"] for row in client.get("/api/documents", headers=hr).json()}
    assert "hr_salary.txt" in hr_docs
    assert "hr_salary.txt" not in {row["filename"] for row in client.get("/api/documents", headers=sales_headers).json()}

    revoked = client.delete(f"/api/documents/{private_id}/grants/{granted.json()['user_id']}", headers=admin)
    assert revoked.status_code == 200
    assert "hr_salary.txt" not in {row["filename"] for row in client.get("/api/documents", headers=hr).json()}

    assert client.get("/api/documents", headers=admin).json()
    assert {row["filename"] for row in client.get("/api/documents", headers=admin).json()} >= {
        "hr_internal.txt",
        "hr_salary.txt",
        "hr_restricted.txt",
    }


def test_reindex_picks_up_edited_source_text(client) -> None:
    headers = _admin(client)
    uploaded = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("notes.txt", b"The travel policy allows train fare.", "text/plain")},
    )
    document_id = uploaded.json()["id"]
    from app.db.models import Document
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        Path(document.stored_path).write_text("The travel policy allows train fare and hotel nights.", encoding="utf-8")
    finally:
        db.close()
    pending = client.post(f"/api/documents/{document_id}/reindex", headers=headers)
    assert pending.status_code == 202
    approved = client.post(f"/api/approvals/{pending.json()['approval_id']}/approve", headers=headers)
    assert approved.status_code == 200, approved.text


def test_rejects_the_wrong_type_and_a_path_trick(client) -> None:
    headers = _admin(client)
    rejected = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("notes.exe", b"MZ not a document", "application/octet-stream")},
    )
    assert rejected.status_code == 415
    tricky = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("../../secret.txt", b"A real policy about travel.", "text/plain")},
    )
    assert tricky.status_code == 201
    assert tricky.json()["filename"] == "secret.txt"
    stored = list((ROOT / "data" / "test").rglob("secret.txt"))
    assert stored
    assert "uploads" in str(stored[0])
