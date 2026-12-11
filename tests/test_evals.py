from evals.run_evals import run_evaluation


def test_evaluation_runner_baselines():
    report = run_evaluation(mock=True)

    assert report["total_cases"] >= 12
    assert report["routing_accuracy"] >= 80.0
    assert report["guardrail_block_rate"] == 100.0
    assert report["retrieval_precision"] >= 80.0
