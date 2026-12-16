from typing import Any, TypedDict


class ClassroomState(TypedDict, total=False):
    item_type: str  # "assignment" or "study_material"
    course_id: str
    course_name: str
    item_id: str
    title: str
    description: str
    file_name: str
    alternate_link: str
    injection_detected: bool
    analysis: dict[str, Any] | None
    matched_artifact_path: str | None
    confidence: float
    generated_file_path: str | None
    summary_path: str | None
    drive_file_id: str | None
    approval_status: str | None  # "pending", "approved", "rejected"
    status: str  # "pending", "manual_required", "submitted", "completed", "skipped", "injection_detected", "already_submitted"
    error: str | None
