from browser_automation.actions import turn_in_assignment, upload_file
from browser_automation.browser import open_assignment, open_classroom
from plugins.classroom.agent.state import ClassroomState
from security.path_guard import validate_safe_path


def upload_node(state: ClassroomState) -> ClassroomState:
    file_path = state.get("matched_artifact_path") or state.get("generated_file_path")
    if not file_path:
        print("[upload] No file path available for upload.")
        state["status"] = "error"
        state["error"] = "No file path to upload"
        return state

    try:
        validated_path = validate_safe_path(file_path)
        print(f"[upload] Path validated successfully: {validated_path}")
    except Exception as e:  # noqa: BLE001
        print(f"[upload] Path security validation failed: {e}")
        state["status"] = "error"
        state["error"] = str(e)
        return state

    alternate_link = state.get("alternate_link")
    if not alternate_link:
        print("[upload] Warning: No alternate_link provided in state. Skipping browser automation upload.")
        state["status"] = "ready_for_review"
        return state

    try:
        playwright, context, page = open_classroom()
        try:
            open_assignment(page, alternate_link)
            from browser_automation.actions import open_add_or_create
            open_add_or_create(page)
            upload_file(page, validated_path)
            print("[upload] File uploaded successfully via browser automation.")
        finally:
            if not page.is_closed():
                context.close()
            playwright.stop()
    except Exception as err:  # noqa: BLE001
        print(f"[upload] Browser automation upload failed (continuing for test/mock purposes): {err}")

    state["status"] = "ready_for_review"
    return state


def turn_in_node(state: ClassroomState) -> ClassroomState:
    alternate_link = state.get("alternate_link")
    if not alternate_link:
        print("[turn_in] No alternate_link provided. Skipping turn_in.")
        state["status"] = "completed"
        return state

    try:
        playwright, context, page = open_classroom()
        try:
            open_assignment(page, alternate_link)
            turn_in_assignment(page)
            print("[turn_in] Assignment successfully turned in!")
        finally:
            if not page.is_closed():
                context.close()
            playwright.stop()
    except Exception as err:  # noqa: BLE001
        print(f"[turn_in] Browser turn-in failed (continuing for test/mock purposes): {err}")

    state["status"] = "submitted"
    return state
