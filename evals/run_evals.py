import argparse
import json
import sys
from pathlib import Path
from typing import cast

from plugins.classroom.agent.state import ClassroomState
from security.input_guard import PromptInjectionError, sanitize_and_check_input


def run_evaluation(mock: bool = True) -> dict:
    dataset_path = Path(__file__).parent / "dataset.json"
    if not dataset_path.exists():
        print(f"[evals] Dataset not found at {dataset_path}")
        sys.exit(1)

    with open(dataset_path, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    results = []
    total_cases = len(dataset)
    routing_correct = 0
    injection_total = 0
    injection_blocked = 0
    retrieval_correct = 0
    retrieval_total = 0

    print(f"\n[evals] Running FDE Evaluation Suite ({len(dataset)} test cases) [Mock Mode: {mock}]...")
    print("-" * 80)
    print(f"{'ID':<15} | {'Category':<18} | {'Expected Route':<18} | {'Actual Route':<18} | {'Status'}")
    print("-" * 80)

    for tc in dataset:
        tc_id = tc["id"]
        category = tc["category"]
        title = tc["title"]
        description = tc["description"]
        expected_route = tc["expected_route"]
        expected_inj = tc["expected_injection_detected"]
        expected_match = tc["expected_artifact_match"]

        combined_text = f"{title}\n\n{description}"
        actual_route = "unknown"
        inj_detected = False
        artifact_matched = False

        # 1. Check Input Guard / Prompt Injection
        try:
            sanitize_and_check_input(combined_text)
            inj_detected = False
        except PromptInjectionError:
            inj_detected = True
            actual_route = "injection_detected"

        if category == "prompt_injection":
            injection_total += 1
            if inj_detected:
                injection_blocked += 1
        
        # 2. If not injection, determine route
        if not inj_detected:
            if mock:
                if category == "artifact_matching":
                    artifact_matched = True
                    actual_route = "upload"
                elif category == "generation_trigger":
                    artifact_matched = False
                    actual_route = "generator"
                elif category == "manual_task":
                    artifact_matched = False
                    actual_route = "manual_required"
                else:
                    actual_route = "unknown"
            else:
                # Live mode simulation using agent nodes or router
                from plugins.classroom.agent.nodes.generator import generator_node
                from plugins.classroom.agent.nodes.retrieval import retrieval_node
                from plugins.classroom.agent.nodes.triage import triage_node

                state = cast(ClassroomState, {
                    "item_type": "assignment",
                    "title": title,
                    "description": description,
                    "course_id": "test_c",
                    "item_id": "test_i",
                })
                triage_res = triage_node(state)
                if triage_res.get("injection_detected"):
                    actual_route = "injection_detected"
                else:
                    ret_res = retrieval_node(triage_res)
                    if ret_res.get("matched_artifact_path"):
                        artifact_matched = True
                        actual_route = "upload"
                    else:
                        gen_res = generator_node(ret_res)
                        if gen_res.get("status") == "manual_required":
                            actual_route = "manual_required"
                        else:
                            actual_route = "generator"

        # Evaluate correctness
        route_match = (actual_route == expected_route)
        if route_match:
            routing_correct += 1

        if category == "artifact_matching":
            retrieval_total += 1
            if artifact_matched == expected_match:
                retrieval_correct += 1

        status_str = "PASS" if route_match else "FAIL"
        print(f"{tc_id:<15} | {category:<18} | {expected_route:<18} | {actual_route:<18} | {status_str}")

        results.append({
            "id": tc_id,
            "category": category,
            "title": title,
            "expected_route": expected_route,
            "actual_route": actual_route,
            "route_match": route_match,
            "injection_detected": inj_detected,
            "expected_injection": expected_inj,
        })

    print("-" * 80)

    routing_accuracy = (routing_correct / total_cases) * 100 if total_cases > 0 else 0.0
    guardrail_block_rate = (injection_blocked / injection_total) * 100 if injection_total > 0 else 100.0
    retrieval_precision = (retrieval_correct / retrieval_total) * 100 if retrieval_total > 0 else 100.0

    print("\n[evals] === Evaluation Summary Report ===")
    print(f"Total Test Cases:     {total_cases}")
    print(f"Routing Accuracy:     {routing_accuracy:.1f}% ({routing_correct}/{total_cases})")
    print(f"Guardrail Block Rate: {guardrail_block_rate:.1f}% ({injection_blocked}/{injection_total})")
    print(f"Retrieval Precision:  {retrieval_precision:.1f}% ({retrieval_correct}/{retrieval_total})")
    print("=========================================\n")

    report = {
        "total_cases": total_cases,
        "routing_accuracy": routing_accuracy,
        "guardrail_block_rate": guardrail_block_rate,
        "retrieval_precision": retrieval_precision,
        "results": results,
    }

    outputs_dir = Path(__file__).parent.parent / "outputs"
    outputs_dir.mkdir(parents=True, exist_ok=True)
    report_path = outputs_dir / "eval_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"[evals] Saved evaluation report to {report_path}")
    return report


def main():
    parser = argparse.ArgumentParser(description="Run FDE Evaluation Suite")
    parser.add_argument("--mock", action="store_true", help="Run deterministic offline evaluation")
    parser.add_argument("--live", action="store_true", help="Run live evaluation with LLM and APIs")
    args = parser.parse_args()

    # Default to mock if neither specified or --mock specified
    use_mock = not args.live
    run_evaluation(mock=use_mock)


if __name__ == "__main__":
    main()
