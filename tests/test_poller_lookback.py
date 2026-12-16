from datetime import UTC, datetime, timedelta

import plugins.classroom.poller as poller_module
from plugins.classroom.poller import ClassroomPoller


def _iso_days_ago(days: int) -> str:
    dt = datetime.now(UTC) - timedelta(days=days)
    return dt.isoformat().replace("+00:00", "Z")


def test_poller_skips_items_older_than_lookback_and_keeps_recent(monkeypatch) -> None:
    monkeypatch.setattr(poller_module.settings, "lookback_days", 7)
    monkeypatch.setattr(poller_module, "get_classroom_service", lambda: object())
    monkeypatch.setattr(
        poller_module,
        "get_courses",
        lambda _service: [{"id": "course-1", "name": "Test Course"}],
    )

    monkeypatch.setattr(
        poller_module,
        "get_assignments",
        lambda _service, _cid: [
            {"id": "recent-asn", "title": "Recent", "updateTime": _iso_days_ago(2)},
            {"id": "old-asn", "title": "Old", "updateTime": _iso_days_ago(10)},
            {"id": "old-created-asn", "title": "Old Created", "creationTime": _iso_days_ago(14)},
            {"id": "no-ts-asn", "title": "No Timestamp"},
        ],
    )

    monkeypatch.setattr(
        poller_module,
        "get_course_materials",
        lambda _service, _cid: [
            {
                "title": "Recent Notes",
                "updateTime": _iso_days_ago(1),
                "materials": [{"driveFile": {"driveFile": {"id": "f-recent", "title": "Unit 1 Notes.pdf"}}}],
            },
            {
                "title": "Old Notes",
                "creationTime": _iso_days_ago(15),
                "materials": [{"driveFile": {"driveFile": {"id": "f-old", "title": "Unit 0 Notes.pdf"}}}],
            },
            {
                "title": "No TS Notes",
                "materials": [{"driveFile": {"driveFile": {"id": "f-nots", "title": "Lecture Slides.pdf"}}}],
            },
        ],
    )

    monkeypatch.setattr(
        poller_module,
        "get_announcement_materials",
        lambda _service, _cid: [
            {
                "title": "Recent Announcement",
                "file_id": "ann-recent",
                "file_name": "Chapter 2 Notes.pdf",
                "updateTime": _iso_days_ago(3),
            },
            {
                "title": "Old Announcement",
                "file_id": "ann-old",
                "file_name": "Chapter 1 Notes.pdf",
                "updateTime": _iso_days_ago(12),
            },
        ],
    )

    poller = ClassroomPoller()

    assignments = poller.fetch_assignments()
    assert [item["id"] for item in assignments] == ["recent-asn", "no-ts-asn"]

    materials = poller.fetch_study_materials()
    assert [item["file_id"] for item in materials] == ["f-recent", "f-nots", "ann-recent"]
