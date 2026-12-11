
import pytest

from artifacts.matcher import shortlist_candidates
from artifacts.registry import ArtifactRegistry


@pytest.fixture
def temp_registry(tmp_path):
    db_path = tmp_path / "test_artifacts.db"
    registry = ArtifactRegistry(db_path=db_path)
    yield registry
    registry.close()


def test_artifact_registry_basic(temp_registry, tmp_path):
    doc = tmp_path / "report.pdf"
    doc.write_text("This is an AI research report.")

    art_id = temp_registry.register(
        doc,
        artifact_type="report",
        source="discovered",
    )
    assert art_id is not None

    retrieved = temp_registry.get(art_id)
    assert retrieved is not None
    assert retrieved["name"] == "report.pdf"
    assert retrieved["artifact_type"] == "report"


def test_shortlist_candidates(temp_registry, tmp_path):
    doc1 = tmp_path / "report1.pdf"
    doc1.write_text("Machine learning report.")
    temp_registry.register(doc1, artifact_type="report")

    requirement = {
        "name": "Machine Learning Report",
        "evidence": "Submit your report on ML.",
        "artifact_type": "report",
    }

    candidates = shortlist_candidates(
        requirement,
        temp_registry,
        top_k=5,
    )
    assert len(candidates) >= 1
    assert candidates[0]["name"] == "report1.pdf"
