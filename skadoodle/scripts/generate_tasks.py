#!/usr/bin/env python3
"""Call teacher model to generate evaluation tasks for a target skill."""

import argparse
import json
import os
import sys

# Add scripts/ to path for shared module import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from teacher_api import call_teacher


def read_skill(skill_path):
    """Read a skill's SKILL.md and list its scripts/ and references/."""
    skill_md_path = os.path.join(skill_path, "SKILL.md")
    if not os.path.exists(skill_md_path):
        print(f"ERROR: No SKILL.md found at {skill_md_path}", file=sys.stderr)
        sys.exit(1)

    with open(skill_md_path, "r") as f:
        skill_md = f.read()

    # Parse frontmatter
    name = ""
    description = ""
    body = skill_md
    if skill_md.startswith("---"):
        parts = skill_md.split("---", 2)
        if len(parts) >= 3:
            frontmatter = parts[1]
            body = parts[2].strip()
            for line in frontmatter.strip().split("\n"):
                if line.startswith("name:"):
                    name = line[len("name:") :].strip().strip('"').strip("'")
                elif line.startswith("description:"):
                    description = line[len("description:") :].strip().strip('"').strip("'")

    # List scripts and references
    scripts_dir = os.path.join(skill_path, "scripts")
    scripts = sorted(os.listdir(scripts_dir)) if os.path.isdir(scripts_dir) else []

    refs_dir = os.path.join(skill_path, "references")
    refs = sorted(os.listdir(refs_dir)) if os.path.isdir(refs_dir) else []

    return name, description, body, scripts, refs


def load_prompt_template(skadoodle_dir):
    """Load the task generation prompt template."""
    template_path = os.path.join(skadoodle_dir, "references", "prompt_generate_tasks.md")
    with open(template_path, "r") as f:
        content = f.read()

    # Extract system and user sections
    sections = content.split("## ")
    system_prompt = ""
    user_template = ""
    for section in sections:
        if section.startswith("System"):
            # Everything after the first newline
            system_prompt = section.split("\n", 1)[1].strip()
        elif section.startswith("User Message Template"):
            user_template = section.split("\n", 1)[1].strip()

    return system_prompt, user_template


def main():
    parser = argparse.ArgumentParser(description="Generate evaluation tasks for a skill")
    parser.add_argument("--skill-path", required=True, help="Path to target skill folder")
    parser.add_argument("--output-dir", required=True, help="Output directory for tasks")
    parser.add_argument("--num-tasks", type=int, default=10, help="Number of tasks to generate")
    parser.add_argument("--model", default="claude-opus-4-6", help="Teacher model")
    parser.add_argument("--custom-tasks", help="Optional path to user-provided tasks JSON")
    args = parser.parse_args()

    # Resolve skadoodle directory (parent of scripts/)
    skadoodle_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Read target skill
    name, description, body, scripts, refs = read_skill(args.skill_path)
    print(f"Target skill: {name or '(unnamed)'}")
    print(f"Scripts: {scripts or '(none)'}")
    print(f"References: {refs or '(none)'}")

    # Load prompt template
    system_prompt, user_template = load_prompt_template(skadoodle_dir)

    # Build user message
    user_message = user_template.format(
        num_tasks=args.num_tasks,
        skill_name=name or "(unnamed)",
        skill_description=description or "(no description)",
        skill_body=body,
        script_list=", ".join(scripts) if scripts else "(none)",
        reference_list=", ".join(refs) if refs else "(none)",
    )

    # Call teacher
    print(f"Calling teacher model ({args.model}) to generate {args.num_tasks} tasks...")
    response = call_teacher(system_prompt, user_message, args.model)

    # Parse tasks from response
    # Try to extract JSON array from response (handle potential markdown fences)
    text = response.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first and last fence lines
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines)

    try:
        tasks = json.loads(text)
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse teacher response as JSON: {e}", file=sys.stderr)
        print(f"Raw response:\n{response}", file=sys.stderr)
        sys.exit(1)

    if not isinstance(tasks, list):
        print("ERROR: Teacher response is not a JSON array", file=sys.stderr)
        sys.exit(1)

    # Validate tasks
    valid_tasks = []
    for i, task in enumerate(tasks):
        if not isinstance(task, dict):
            print(f"WARNING: Skipping non-dict task at index {i}")
            continue
        if not task.get("id") or not task.get("instruction") or not task.get("expected_answer"):
            print(f"WARNING: Skipping task missing required fields: {task.get('id', f'index_{i}')}")
            continue
        valid_tasks.append({
            "id": task["id"],
            "instruction": task["instruction"],
            "expected_answer": task["expected_answer"],
        })

    # Merge custom tasks if provided
    if args.custom_tasks:
        with open(args.custom_tasks, "r") as f:
            custom = json.load(f)
        if isinstance(custom, list):
            for task in custom:
                if task.get("id") and task.get("instruction") and task.get("expected_answer"):
                    valid_tasks.append(task)
            print(f"Merged {len(custom)} custom tasks")

    if len(valid_tasks) < 3:
        print(f"ERROR: Only {len(valid_tasks)} valid tasks generated (minimum 3 required)", file=sys.stderr)
        sys.exit(1)

    print(f"Generated {len(valid_tasks)} valid tasks")

    # Write output
    os.makedirs(args.output_dir, exist_ok=True)

    # Full tasks (with answers) — for evaluate.py only
    tasks_path = os.path.join(args.output_dir, "tasks.json")
    with open(tasks_path, "w") as f:
        json.dump(valid_tasks, f, indent=2)

    # Instructions only (without answers) — for agent to read
    instructions_only = [{"id": t["id"], "instruction": t["instruction"]} for t in valid_tasks]
    instructions_path = os.path.join(args.output_dir, "tasks_instructions.json")
    with open(instructions_path, "w") as f:
        json.dump(instructions_only, f, indent=2)

    print(f"Written: {tasks_path}")
    print(f"Written: {instructions_path}")


if __name__ == "__main__":
    main()
