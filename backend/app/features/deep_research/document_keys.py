"""Document registry constants shared by worker and report persist."""

DOCUMENT_KIND_FINAL = "final_report"
DOCUMENT_KIND_INTERMEDIATE = "intermediate_report"
HTML_CONTENT_TYPE = "text/html; charset=utf-8"


def run_object_key(user_id, project_id, run_id, filename: str) -> str:
    return f"users/{user_id}/projects/{project_id}/runs/{run_id}/{filename}"
