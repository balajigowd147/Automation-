import os
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from config.settings import settings
from plugins.classroom.agent.nodes.generator import generator_node
from plugins.classroom.agent.nodes.notes import notes_node
from plugins.classroom.agent.nodes.retrieval import retrieval_node
from plugins.classroom.agent.nodes.submission import turn_in_node, upload_node
from plugins.classroom.agent.nodes.triage import triage_node
from plugins.classroom.agent.state import ClassroomState


def route_start(state: ClassroomState) -> str:
    if state.get("item_type") == "study_material":
        return "notes"
    return "triage"


def should_continue_after_triage(state: ClassroomState) -> str:
    if state.get("injection_detected") or state.get("status") in ("already_submitted", "injection_detected"):
        return "end"
    return "retrieval"


def should_continue_after_retrieval(state: ClassroomState) -> str:
    matched = state.get("matched_artifact_path")
    conf = state.get("confidence", 0.0)
    if matched and conf >= settings.confidence_threshold:
        return "upload"
    return "generator"


def should_continue_after_generator(state: ClassroomState) -> str:
    status = state.get("status")
    if status in ("manual_required", "error"):
        return "end"
    gen_path = state.get("generated_file_path")
    if gen_path:
        return "upload"
    return "end"


def build_graph():
    # Enable LangSmith tracing if configured
    if settings.langchain_tracing_v2 and settings.langchain_api_key:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"] = settings.langchain_api_key
        os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project

    workflow = StateGraph(ClassroomState)

    # Add nodes
    workflow.add_node("triage", triage_node)
    workflow.add_node("notes", notes_node)
    workflow.add_node("retrieval", retrieval_node)
    workflow.add_node("generator", generator_node)
    workflow.add_node("upload", upload_node)
    workflow.add_node("turn_in", turn_in_node)

    # Conditional entry point from START
    workflow.add_conditional_edges(
        START,
        route_start,
        {
            "notes": "notes",
            "triage": "triage",
        },
    )

    # Conditional edges from triage
    workflow.add_conditional_edges(
        "triage",
        should_continue_after_triage,
        {
            "notes": "notes",
            "retrieval": "retrieval",
            "end": END,
        },
    )

    workflow.add_edge("notes", END)

    # Conditional edges from retrieval
    workflow.add_conditional_edges(
        "retrieval",
        should_continue_after_retrieval,
        {
            "upload": "upload",
            "generator": "generator",
        },
    )

    # Conditional edges from generator
    workflow.add_conditional_edges(
        "generator",
        should_continue_after_generator,
        {
            "upload": "upload",
            "end": END,
        },
    )

    # From upload to turn_in
    workflow.add_edge("upload", "turn_in")
    workflow.add_edge("turn_in", END)

    # Setup SQLite checkpointer for persistence and HITL
    db_path = settings.project_root / "data" / "checkpoints.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    checkpointer = SqliteSaver(conn)

    # Compile graph with interrupt_before turn_in
    graph = workflow.compile(checkpointer=checkpointer, interrupt_before=["turn_in"])
    return graph
