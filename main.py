import time
from typing import Any

from agent.graph import build_graph
from artifacts.discovery import initial_scan, start_watcher
from artifacts.registry import ArtifactRegistry
from classroom.poller import ClassroomPoller
from config.settings import settings
from notifications.telegram import TelegramApprovalChannel
from observability.health import run_preflight_checks


def _run_poll_cycle(
    poller: ClassroomPoller,
    graph: Any,
    approval_channel: TelegramApprovalChannel,
) -> None:
    # Fetch study materials
    try:
        materials = poller.fetch_study_materials()
        print(f"[main] Found {len(materials)} study materials.")
        for mat in materials:
            thread_id = f"mat_{mat.get('file_id', 'unknown')}"
            config = {"configurable": {"thread_id": thread_id}}
            initial_state = {
                "item_type": "study_material",
                "course_id": mat.get("_course_id", ""),
                "course_name": mat.get("_course_name", ""),
                "item_id": mat.get("file_id", ""),
                "title": mat.get("title", "Study Material"),
                "description": mat.get("file_name", ""),
                "alternate_link": "",
            }
            print(f"[main] Running graph for study material: {mat.get('title')}")
            graph.invoke(initial_state, config=config)
    except Exception as e:  # noqa: BLE001
        print(f"[main] Polling study materials failed (skipping in live/mock mode): {e}")

    # Fetch assignments
    try:
        assignments = poller.fetch_assignments()
        print(f"[main] Found {len(assignments)} assignments.")
        for assignment in assignments:
            course_id = assignment.get("_course_id", "")
            course_name = assignment.get("_course_name", "")
            assignment_id = assignment.get("id", "")
            title = assignment.get("title", "Untitled Assignment")
            description = assignment.get("description", "")
            alternate_link = assignment.get("alternateLink", "")

            thread_id = f"asn_{assignment_id}"
            config = {"configurable": {"thread_id": thread_id}}
            initial_state = {
                "item_type": "assignment",
                "course_id": course_id,
                "course_name": course_name,
                "item_id": assignment_id,
                "title": title,
                "description": description,
                "alternate_link": alternate_link,
            }

            print(f"[main] Running graph for assignment: {title}")
            graph.invoke(initial_state, config=config)

            # Check if graph paused before turn_in (interrupt_before=["turn_in"])
            snapshot = graph.get_state(config)
            if snapshot.next and "turn_in" in snapshot.next:
                print(f"[main] Graph paused before turn_in for assignment: {title}")
                # Request approval
                approved = approval_channel.request_approval(snapshot.values)
                if approved:
                    print(f"[main] Approval granted. Resuming turn_in for: {title}")
                    graph.invoke(None, config=config)
                else:
                    print(f"[main] Approval rejected. Skipping turn_in for: {title}")
    except Exception as e:  # noqa: BLE001
        print(f"[main] Polling assignments failed (skipping in live/mock mode): {e}")


def main():
    print("\n[main] Running preflight health checks...")
    if not run_preflight_checks():
        print("[main] Preflight health checks warning or failure. Proceeding with caution...")

    print("\n[main] Initializing Artifact Registry and Watchdog...")
    registry = ArtifactRegistry()
    initial_scan(registry, settings.artifact_roots)
    observer = start_watcher(registry, settings.artifact_roots)

    try:
        print("\n[main] Connecting to ClassroomPoller...")
        poller = ClassroomPoller()
        graph = build_graph()
        approval_channel = TelegramApprovalChannel()

        if settings.run_once:
            _run_poll_cycle(poller, graph, approval_channel)
        else:
            print(
                f"[main] Daemon mode enabled. Polling every {settings.poll_interval_seconds} seconds."
            )
            while True:
                try:
                    _run_poll_cycle(poller, graph, approval_channel)
                except Exception as e:  # noqa: BLE001
                    print(f"[main] Poll cycle failed: {e}")
                time.sleep(settings.poll_interval_seconds)

    except KeyboardInterrupt:
        print("\n[main] Interrupted by user. Shutting down...")
    finally:
        print("[main] Stopping file system observer...")
        if observer and observer.is_alive():
            observer.stop()
            observer.join()
        print("[main] Automation shutdown complete.")


if __name__ == "__main__":
    main()
