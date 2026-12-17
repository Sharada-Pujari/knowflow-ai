"""Hybrid search, fusion, and access filtering."""

from pathlib import Path

from app.db.models import User
from app.db.session import SessionLocal
from app.services.retrieval import reciprocal_rank_fusion, rerank, search
from tests.conftest import register_and_login

ROOT = Path(__file__).resolve().parents[2]
POLICY = (ROOT / "sample_data" / "hr_policy.txt").read_bytes()


def test_rrf_prefers_a_chunk_that_ranks_well_in_both_lists() -> None:
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["b", "c", "a"]], k=60)
    assert fused[0] == "b"


def test_rerank_uses_the_supplied_scores() -> None:
    class Chunk:
        def __init__(self, text: str) -> None:
            self.text = text

    chunks = [Chunk("low"), Chunk("high")]
    ordered, used = rerank("q", chunks, score_fn=lambda _query, texts: [1 if text == "high" else 0 for text in texts])
    assert used is True
    assert [chunk.text for chunk in ordered] == ["high", "low"]


def test_search_finds_the_policy_and_hides_a_confidential_file(client) -> None:
    admin = register_and_login(client, "ada@example.com", department="HR")
    employee = client.post(
        "/api/auth/register",
        headers=admin,
        json={
            "email": "bea@example.com",
            "name": "Bea",
            "password": "password123",
            "role": "employee",
            "department": "Sales",
        },
    )
    assert employee.status_code == 201
    policy = client.post(
        "/api/documents/upload",
        headers=admin,
        files={"file": ("hr_policy.txt", POLICY, "text/plain")},
        data={"access_level": "internal"},
    )
    assert policy.status_code == 201, policy.text
    secret = client.post(
        "/api/documents/upload",
        headers=admin,
        files={"file": ("secret.txt", b"The acquisition code name is Blue Heron.", "text/plain")},
        data={"access_level": "confidential"},
    )
    assert secret.status_code == 201, secret.text

    db = SessionLocal()
    try:
        reader = db.query(User).filter(User.email == "bea@example.com").one()
        found = search(db, reader, "How many weeks of parental leave are employees entitled to?")
        assert found
        assert any("16 weeks" in chunk.text for chunk in found)
        names = {chunk.document.filename for chunk in found}
        assert "secret.txt" not in names
        irrelevant = search(db, reader, "What is the weather on Mars this weekend?")
        assert irrelevant == []
    finally:
        db.close()
