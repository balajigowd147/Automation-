from artifacts.matcher import match_artifact
from artifacts.registry import ArtifactRegistry
from config.settings import settings
from plugins.classroom.agent.state import ClassroomState


def retrieval_node(state: ClassroomState) -> ClassroomState:
    analysis = state.get("analysis")
    if not analysis or not analysis.get("requirements"):
        print("[retrieval] No requirements found in analysis.")
        state["matched_artifact_path"] = None
        state["confidence"] = 0.0
        return state

    registry = ArtifactRegistry()
    # Match the first requirement or iterate requirements
    requirements = analysis.get("requirements", [])
    best_match = None
    best_confidence = 0.0

    for req in requirements:
        match_res = match_artifact(req, registry)
        if match_res:
            conf = match_res.get("confidence", 0.0)
            if conf > best_confidence:
                best_confidence = conf
                artifact = match_res.get("artifact")
                if artifact:
                    best_match = artifact.get("path")

    state["confidence"] = best_confidence
    if best_match and best_confidence >= settings.confidence_threshold:
        state["matched_artifact_path"] = best_match
        print(f"[retrieval] Matched artifact: {best_match} with confidence {best_confidence:.2f}")
    else:
        state["matched_artifact_path"] = None
        print(f"[retrieval] No artifact met confidence threshold ({settings.confidence_threshold}): best confidence {best_confidence:.2f}")

    return state
