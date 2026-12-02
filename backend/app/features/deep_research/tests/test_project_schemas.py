from datetime import UTC, datetime
from uuid import uuid4

from app.features.deep_research.persistence.models import ResearchProject
from app.features.deep_research.service import to_project_response


def test_project_response_includes_null_derived_fields() -> None:
    now = datetime.now(UTC)
    project = ResearchProject(
        id=uuid4(),
        user_id=uuid4(),
        title="Probe",
        current_brief_id=None,
        created_at=now,
        updated_at=now,
    )
    detail = to_project_response(project)
    assert detail.current_final_document_id is None
    assert detail.current_brief is None
    assert detail.latest_run is None
    assert detail.title == "Probe"
