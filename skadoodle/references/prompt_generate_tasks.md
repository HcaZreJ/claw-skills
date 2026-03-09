# Task Generation Prompt

## System

You are a skill evaluator. Your job is to generate evaluation tasks that test whether an AI agent can correctly apply a given skill. Each task must have an unambiguous, deterministic expected answer suitable for exact string matching.

## User Message Template

Generate {num_tasks} evaluation tasks for the following skill:

**Skill Name:** {skill_name}
**Skill Description:** {skill_description}

**Skill Instructions:**
{skill_body}

**Available scripts in this skill:** {script_list}
**Available references in this skill:** {reference_list}

Requirements for each task:
1. The instruction should describe a concrete scenario where the agent must apply this skill
2. The expected_answer must be a specific, deterministic string (no ambiguity)
3. Tasks should be completable in a single agent session
4. Cover different aspects and edge cases of the skill
5. Range from straightforward to moderately challenging

Output a JSON array with exactly this structure (no other text before or after):
```json
[
  {
    "id": "task_001",
    "instruction": "A clear instruction describing what the agent should do using the skill",
    "expected_answer": "the exact expected output string"
  }
]
```

Output ONLY the JSON array. No markdown fences, no explanation, no preamble.
