# Skadoodle: A Meta-Skill for Optimizing Other Skills

## What This Is

Based on the SKILLRL paper's core insight: teacher model analyzes success/failure traces -> restructures skill content. **Skadoodle itself IS an Anthropic-format SKILL** that any agent (primarily OpenClaw/Claude Code) can use to optimize another skill through automated testing and teacher-driven evolution.

No RL fine-tuning. No skill bank. No embedding retrieval. Just: generate tasks -> run them -> evaluate -> evolve the skill.

## V1 Lessons (Do Not Repeat)

1. No step-level reward. Only binary outcome: success/failure.
2. Must multi-sample. Same task N times, take success rate.
3. All prompt templates in .md files, not Python strings.
4. SKILL.md frontmatter: only `name` + `description`. Anthropic standard.
5. Don't put plan in CLAUDE.md.
6. Trajectory = plain text transcript + binary outcome. No `list[Message]`.

---

## Project Structure

```
skadoodle/
├── SKILL.md                              # The meta-skill (agent reads this)
├── scripts/
│   ├── generate_tasks.py                 # Teacher generates tasks + expected answers
│   ├── collect_traces.py                 # Reads OpenClaw session JSONL -> structured results
│   ├── evaluate.py                       # Exact-match eval, computes success rates
│   └── evolve_skill.py                   # Teacher analyzes traces -> outputs patch
├── references/
│   ├── prompt_generate_tasks.md          # Prompt template for task generation
│   └── prompt_evolve_skill.md            # Prompt template for skill evolution
├── PLAN.md                               # This file
└── skillRL_text.txt                      # Original paper reference
```

No `run_task.py` — task execution uses `/subagents spawn` (OpenClaw capability, not scriptable). The agent's only non-trivial job is the spawn loop; everything else is scripts.

---

## End-to-End Flow

```
User: "use skadoodle to optimize ~/skills/my-skill/"

1. VALIDATE — confirm target has SKILL.md, create working dir
2. GENERATE TASKS — scripts/generate_tasks.py calls teacher to make tasks + answers
3. RUN TASKS — agent spawns independent subagents per task × N samples
4. COLLECT TRACES — scripts/collect_traces.py reads session JSONL files
5. EVALUATE — scripts/evaluate.py does exact-match, computes success rates
6. EVOLVE — scripts/evolve_skill.py calls teacher with traces -> outputs patch
7. APPLY & REPORT — agent applies patch, shows results to user
```

### Session Isolation

- **Teacher** (generate_tasks.py, evolve_skill.py): Python scripts via Anthropic API. Separate from agent.
- **Task-running subagents**: `/subagents spawn`, independent sessions. Never see expected answers.
- **Orchestrating agent**: reads tasks_instructions.json (no answers), manages spawn loop.
- Two task files: `tasks.json` (with answers, for evaluate.py) + `tasks_instructions.json` (without, for agent).
- `spawn_log.json` bridges the agent's spawn loop with collect_traces.py.

---

## Scripts

### generate_tasks.py
- Reads target SKILL.md + prompt template
- Calls teacher via Anthropic API (urllib.request, zero deps)
- Outputs tasks.json + tasks_instructions.json
- Validates: min 3 valid tasks required
- Supports --custom-tasks for user-provided tasks

### collect_traces.py
- Reads spawn_log.json + OpenClaw session JSONL files
- Extracts transcript (text blocks only) + FINAL_ANSWER: marker
- Outputs results/<task_id>/sample_<n>.json

### evaluate.py
- Exact match: strip + lowercase comparison
- Per-task + overall success rates
- Outputs evaluation.json

### evolve_skill.py
- Reads skill content + evaluation + failure/success traces
- Calls teacher with prompt template
- Outputs patch.md (file-by-file complete new content)

---

## Technical Decisions

1. **stdlib-only Python** — urllib.request for API, no pip install needed
2. **Single round per invocation** — user decides whether to run again
3. **Direct overwrite** — no version history for now
4. **Exact match eval** — deterministic, no LLM-as-judge
5. **Session files** at `~/.openclaw/agents/<agentId>/sessions/<SessionId>.jsonl`
