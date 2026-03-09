#!/usr/bin/env python3
"""Call teacher model to analyze traces and generate a patch for skill improvement."""

import argparse
import json
import os
import sys

# Add scripts/ to path for shared module import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from teacher_api import call_teacher


def read_skill_content(skill_path):
    """Read the full content of a skill (SKILL.md + references + scripts)."""
    content_parts = []

    # SKILL.md
    skill_md = os.path.join(skill_path, "SKILL.md")
    if os.path.exists(skill_md):
        with open(skill_md, "r") as f:
            content_parts.append(f"### SKILL.md\n```\n{f.read()}\n```")

    # References
    refs_dir = os.path.join(skill_path, "references")
    if os.path.isdir(refs_dir):
        for fname in sorted(os.listdir(refs_dir)):
            fpath = os.path.join(refs_dir, fname)
            if os.path.isfile(fpath):
                with open(fpath, "r") as f:
                    content_parts.append(f"### references/{fname}\n```\n{f.read()}\n```")

    # Scripts
    scripts_dir = os.path.join(skill_path, "scripts")
    if os.path.isdir(scripts_dir):
        for fname in sorted(os.listdir(scripts_dir)):
            fpath = os.path.join(scripts_dir, fname)
            if os.path.isfile(fpath):
                with open(fpath, "r") as f:
                    content_parts.append(f"### scripts/{fname}\n```\n{f.read()}\n```")

    return "\n\n".join(content_parts)


def load_traces(results_dir, task_id, success, max_count):
    """Load traces for a task, filtered by success/failure."""
    task_dir = os.path.join(results_dir, task_id)
    if not os.path.isdir(task_dir):
        return []

    traces = []
    for fname in sorted(os.listdir(task_dir)):
        if not fname.startswith("sample_") or not fname.endswith(".json"):
            continue
        with open(os.path.join(task_dir, fname), "r") as f:
            sample = json.load(f)

        # Determine if this sample was successful (we need the expected answer)
        # We'll filter externally based on the evaluation data
        traces.append(sample)

    return traces[:max_count]


def load_prompt_template(skadoodle_dir):
    """Load the skill evolution prompt template."""
    template_path = os.path.join(skadoodle_dir, "references", "prompt_evolve_skill.md")
    with open(template_path, "r") as f:
        content = f.read()

    sections = content.split("## ")
    system_prompt = ""
    user_template = ""
    for section in sections:
        if section.startswith("System"):
            system_prompt = section.split("\n", 1)[1].strip()
        elif section.startswith("User Message Template"):
            user_template = section.split("\n", 1)[1].strip()

    return system_prompt, user_template


def main():
    parser = argparse.ArgumentParser(description="Evolve a skill based on evaluation results")
    parser.add_argument("--skill-path", required=True, help="Path to target skill folder")
    parser.add_argument("--evaluation", required=True, help="Path to evaluation.json")
    parser.add_argument("--results-dir", required=True, help="Directory containing trace results")
    parser.add_argument("--output", required=True, help="Output path for patch.md")
    parser.add_argument("--model", default="claude-sonnet-4-20250514", help="Teacher model")
    parser.add_argument("--max-failure-traces", type=int, default=4, help="Max failure traces to include")
    parser.add_argument("--max-success-traces", type=int, default=3, help="Max success traces to include")
    args = parser.parse_args()

    skadoodle_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Read evaluation
    with open(args.evaluation, "r") as f:
        evaluation = json.load(f)

    per_task = evaluation["per_task"]
    overall_rate = evaluation["overall_success_rate"]

    # Read skill content
    skill_content = read_skill_content(args.skill_path)

    # Parse skill name from SKILL.md frontmatter
    skill_md_path = os.path.join(args.skill_path, "SKILL.md")
    skill_name = "(unnamed)"
    if os.path.exists(skill_md_path):
        with open(skill_md_path, "r") as f:
            text = f.read()
        if text.startswith("---"):
            parts = text.split("---", 2)
            if len(parts) >= 3:
                for line in parts[1].strip().split("\n"):
                    if line.startswith("name:"):
                        skill_name = line[len("name:"):].strip().strip('"').strip("'")

    # Separate tasks by performance for targeted trace collection
    threshold = evaluation.get("threshold", 0.8)
    sorted_tasks = sorted(per_task.items(), key=lambda x: x[1]["rate"])
    worst_tasks = [t for t in sorted_tasks if t[1]["rate"] < threshold]
    if not worst_tasks:
        worst_tasks = sorted_tasks[:3]
    # Best-performing tasks for strategic pattern extraction
    best_tasks = [t for t in reversed(sorted_tasks) if t[1]["rate"] > 0]
    if not best_tasks:
        best_tasks = list(reversed(sorted_tasks))[:3]

    # Build per-task results string
    per_task_lines = []
    for task_id, result in sorted_tasks:
        per_task_lines.append(
            f"- {task_id}: {result['rate']:.0%} ({result['successes']}/{result['samples']})"
            f"  Expected: {result['expected']}"
        )
    per_task_results = "\n".join(per_task_lines)

    # Phase 1: Collect SUCCESS traces from best-performing tasks
    # These are used for Strategic Pattern Extraction
    success_trace_parts = []
    success_count = 0

    for task_id, result in best_tasks:
        if success_count >= args.max_success_traces:
            break
        expected = result["expected"]
        task_dir = os.path.join(args.results_dir, task_id)
        if not os.path.isdir(task_dir):
            continue

        for fname in sorted(os.listdir(task_dir)):
            if success_count >= args.max_success_traces:
                break
            if not fname.startswith("sample_") or not fname.endswith(".json"):
                continue
            with open(os.path.join(task_dir, fname), "r") as f:
                sample = json.load(f)

            answer = sample.get("final_answer")
            is_success = answer is not None and answer.strip().lower() == expected.strip().lower()

            if is_success:
                success_trace_parts.append(
                    f"--- Task: {task_id} (Sample {sample['sample']}, SUCCEEDED) ---\n"
                    f"Instruction: {result.get('expected', '')}\n\n"
                    f"{sample.get('transcript', '(no transcript)')}\n"
                    f"--- End Trace ---"
                )
                success_count += 1

    # Phase 2: Collect FAILURE traces from worst-performing tasks
    # These are used for Concise Failure Lesson Synthesis via counterfactual analysis
    failure_trace_parts = []
    failure_count = 0

    for task_id, result in worst_tasks:
        if failure_count >= args.max_failure_traces:
            break
        expected = result["expected"]
        task_dir = os.path.join(args.results_dir, task_id)
        if not os.path.isdir(task_dir):
            continue

        for fname in sorted(os.listdir(task_dir)):
            if failure_count >= args.max_failure_traces:
                break
            if not fname.startswith("sample_") or not fname.endswith(".json"):
                continue
            with open(os.path.join(task_dir, fname), "r") as f:
                sample = json.load(f)

            answer = sample.get("final_answer")
            is_success = answer is not None and answer.strip().lower() == expected.strip().lower()

            if not is_success:
                failure_trace_parts.append(
                    f"--- Task: {task_id} (Sample {sample['sample']}, FAILED) ---\n"
                    f"Expected: {expected}\n"
                    f"Got: {answer}\n\n"
                    f"{sample.get('transcript', '(no transcript)')}\n"
                    f"--- End Trace ---"
                )
                failure_count += 1

    success_traces = "\n\n".join(success_trace_parts) if success_trace_parts else "(no success traces available)"
    failure_traces = "\n\n".join(failure_trace_parts) if failure_trace_parts else "(no failure traces available)"

    # Load prompt template
    system_prompt, user_template = load_prompt_template(skadoodle_dir)

    # Build user message from template
    user_message = user_template.replace("{skill_name}", skill_name)
    user_message = user_message.replace("{overall_rate}", f"{overall_rate * 100:.1f}")
    user_message = user_message.replace("{skill_content}", skill_content)
    user_message = user_message.replace("{per_task_results}", per_task_results)
    user_message = user_message.replace("{failure_traces}", failure_traces)
    user_message = user_message.replace("{success_traces}", success_traces)

    # Call teacher
    print(f"Calling teacher model ({args.model}) with {success_count} success traces + {failure_count} failure traces...")
    response = call_teacher(system_prompt, user_message, args.model, max_tokens=16384)

    # Write patch
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w") as f:
        f.write(response)

    print(f"Written patch: {args.output}")
    print(f"\nPatch preview (first 500 chars):\n{response[:500]}...")


if __name__ == "__main__":
    main()
