from llm.client import analyze_with_llm
from plugins.classroom.agent.state import ClassroomState
from plugins.classroom.api import get_classroom_service, get_submission_status
from security.input_guard import PromptInjectionError, sanitize_and_check_input


def triage_node(state: ClassroomState) -> ClassroomState:
    title = state.get("title", "")
    description = state.get("description", "")
    combined_text = f"{title}\n\n{description}"

    try:
        sanitize_and_check_input(combined_text)
        state["injection_detected"] = False
    except PromptInjectionError as e:
        print(f"[triage] Prompt injection detected: {e}")
        state["injection_detected"] = True
        state["status"] = "injection_detected"
        state["error"] = str(e)
        return state

    course_id = state.get("course_id")
    item_id = state.get("item_id")
    if course_id and item_id:
        try:
            service = get_classroom_service()
            sub_status = get_submission_status(service, course_id, item_id)
            if sub_status in ("TURNED_IN", "RETURNED"):
                print(f"[triage] Assignment already submitted/returned: {sub_status}")
                state["status"] = "already_submitted"
                return state
        except Exception as err:  # noqa: BLE001
            print(f"[triage] Could not verify submission status via API: {err}")

    # Extract requirements
    prompt = f"Analyze this assignment requirements:\nTitle: {title}\nDescription: {description}"
    try:
        analysis = analyze_with_llm(prompt)
        state["analysis"] = analysis.model_dump()
    except Exception as err:  # noqa: BLE001
        print(f"[triage] LLM analysis failed: {err}")
        # fallback analysis dict
        state["analysis"] = {
            "assignment_title": title,
            "requirements": [],
            "submission_type": "single_file",
        }

    state["status"] = "pending"
    return state
