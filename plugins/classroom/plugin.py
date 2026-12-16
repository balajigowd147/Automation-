from typing import Any

from artifacts.discovery import initial_scan, start_watcher
from artifacts.registry import ArtifactRegistry
from config.settings import settings
from core.plugin import AutomationPlugin
from notifications.base import ApprovalChannel
from plugins.classroom.agent.graph import build_graph
from plugins.classroom.poller import ClassroomPoller


class ClassroomPlugin(AutomationPlugin):
    """Google Classroom polling, artifact matching, and submission workflow plugin."""

    name = "classroom"

    def __init__(self) -> None:
        self.registry: ArtifactRegistry | None = None
        self.observer: Any = None
        self.poller: ClassroomPoller | None = None
        self.graph: Any = None

    def startup(self) -> None:
        print("\n[classroom] Initializing Artifact Registry and Watchdog...")
        self.registry = ArtifactRegistry()
        initial_scan(self.registry, settings.artifact_roots)
        self.observer = start_watcher(self.registry, settings.artifact_roots)

        print("\n[classroom] Connecting to ClassroomPoller...")
        self.poller = ClassroomPoller()
        self.graph = build_graph()

    def poll(self) -> list[dict[str, Any]]:
        if self.poller is None:
            raise RuntimeError("ClassroomPlugin.startup() must be called before poll().")

        items: list[dict[str, Any]] = []

        try:
            materials = self.poller.fetch_study_materials()
            print(f"[classroom] Found {len(materials)} study materials.")
            for mat in materials:
                items.append({
                    "item_type": "study_material",
                    "thread_id": f"mat_{mat.get('file_id', 'unknown')}",
                    "title": mat.get("title", "Study Material"),
                    "initial_state": {
                        "item_type": "study_material",
                        "course_id": mat.get("_course_id", ""),
                        "course_name": mat.get("_course_name", ""),
                        "item_id": mat.get("file_id", ""),
                        "title": mat.get("title", "Study Material"),
                        "description": mat.get("file_name", ""),
                        "alternate_link": "",
                    },
                })
        except Exception as e:  # noqa: BLE001
            print(f"[classroom] Polling study materials failed (skipping in live/mock mode): {e}")

        try:
            assignments = self.poller.fetch_assignments()
            print(f"[classroom] Found {len(assignments)} assignments.")
            for assignment in assignments:
                assignment_id = assignment.get("id", "")
                title = assignment.get("title", "Untitled Assignment")
                items.append({
                    "item_type": "assignment",
                    "thread_id": f"asn_{assignment_id}",
                    "title": title,
                    "initial_state": {
                        "item_type": "assignment",
                        "course_id": assignment.get("_course_id", ""),
                        "course_name": assignment.get("_course_name", ""),
                        "item_id": assignment_id,
                        "title": title,
                        "description": assignment.get("description", ""),
                        "alternate_link": assignment.get("alternateLink", ""),
                    },
                })
        except Exception as e:  # noqa: BLE001
            print(f"[classroom] Polling assignments failed (skipping in live/mock mode): {e}")

        return items

    def run_item(self, item: dict[str, Any], approval_channel: ApprovalChannel) -> None:
        if self.graph is None:
            raise RuntimeError("ClassroomPlugin.startup() must be called before run_item().")

        item_type = item.get("item_type", "assignment")
        thread_id = item["thread_id"]
        title = item.get("title", "Untitled")
        initial_state = item["initial_state"]
        config = {"configurable": {"thread_id": thread_id}}

        print(f"[classroom] Running graph for {item_type}: {title}")
        self.graph.invoke(initial_state, config=config)

        if item_type == "assignment":
            snapshot = self.graph.get_state(config)
            if snapshot.next and "turn_in" in snapshot.next:
                print(f"[classroom] Graph paused before turn_in for assignment: {title}")
                approved = approval_channel.request_approval(snapshot.values)
                if approved:
                    print(f"[classroom] Approval granted. Resuming turn_in for: {title}")
                    self.graph.invoke(None, config=config)
                else:
                    print(f"[classroom] Approval rejected. Skipping turn_in for: {title}")

    def shutdown(self) -> None:
        print("[classroom] Stopping file system observer...")
        if self.observer and self.observer.is_alive():
            self.observer.stop()
            self.observer.join()
        print("[classroom] Shutdown complete.")


PLUGIN_CLASS = ClassroomPlugin
