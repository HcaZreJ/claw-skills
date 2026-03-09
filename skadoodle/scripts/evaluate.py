#!/usr/bin/env python3
"""Evaluate agent results against expected answers using exact match."""

import argparse
import json
import os
import sys


def main():
    parser = argparse.ArgumentParser(description="Evaluate task results")
    parser.add_argument("--tasks-file", required=True, help="Path to tasks.json (with expected answers)")
    parser.add_argument("--results-dir", required=True, help="Directory containing results/<task_id>/sample_*.json")
    parser.add_argument("--output", required=True, help="Output path for evaluation.json")
    parser.add_argument("--threshold", type=float, default=0.8, help="Success rate threshold")
    args = parser.parse_args()

    with open(args.tasks_file, "r") as f:
        tasks = json.load(f)

    tasks_by_id = {t["id"]: t for t in tasks}
    per_task = {}

    for task in tasks:
        task_id = task["id"]
        expected = task["expected_answer"]
        task_dir = os.path.join(args.results_dir, task_id)

        if not os.path.isdir(task_dir):
            print(f"WARNING: No results directory for task {task_id}")
            per_task[task_id] = {
                "rate": 0.0,
                "successes": 0,
                "samples": 0,
                "expected": expected,
                "answers": [],
            }
            continue

        # Read all sample results
        samples = []
        for fname in sorted(os.listdir(task_dir)):
            if fname.startswith("sample_") and fname.endswith(".json"):
                with open(os.path.join(task_dir, fname), "r") as f:
                    samples.append(json.load(f))

        if not samples:
            print(f"WARNING: No sample results for task {task_id}")
            per_task[task_id] = {
                "rate": 0.0,
                "successes": 0,
                "samples": 0,
                "expected": expected,
                "answers": [],
            }
            continue

        # Exact match evaluation
        successes = 0
        answers = []
        for sample in samples:
            answer = sample.get("final_answer")
            answers.append(answer)
            if answer is not None and answer.strip().lower() == expected.strip().lower():
                successes += 1

        rate = successes / len(samples)
        per_task[task_id] = {
            "rate": rate,
            "successes": successes,
            "samples": len(samples),
            "expected": expected,
            "answers": answers,
        }

    # Compute overall rate (mean of per-task rates)
    if per_task:
        rates = [v["rate"] for v in per_task.values()]
        overall_rate = sum(rates) / len(rates)
    else:
        overall_rate = 0.0

    total_samples = sum(v["samples"] for v in per_task.values())
    total_successes = sum(v["successes"] for v in per_task.values())

    evaluation = {
        "overall_success_rate": round(overall_rate, 4),
        "per_task": per_task,
        "total_tasks": len(per_task),
        "total_samples": total_samples,
        "total_successes": total_successes,
        "threshold": args.threshold,
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(evaluation, f, indent=2)

    # Print summary
    print(f"\n=== Evaluation Summary ===")
    print(f"Overall success rate: {overall_rate:.1%}")
    print(f"Threshold: {args.threshold:.1%}")
    print(f"Total: {total_successes}/{total_samples} samples across {len(per_task)} tasks")
    print()

    for task_id, result in sorted(per_task.items(), key=lambda x: x[1]["rate"]):
        status = "PASS" if result["rate"] >= args.threshold else "FAIL"
        print(f"  [{status}] {task_id}: {result['rate']:.0%} ({result['successes']}/{result['samples']})")

    print()
    if overall_rate >= args.threshold:
        print(f"SUCCESS: Overall rate {overall_rate:.1%} >= threshold {args.threshold:.1%}")
    else:
        print(f"BELOW THRESHOLD: Overall rate {overall_rate:.1%} < threshold {args.threshold:.1%} — evolution recommended")

    print(f"\nWritten: {args.output}")


if __name__ == "__main__":
    main()
