---
name: skadoodle
description: Optimize any Anthropic-format skill through automated task generation, multi-sample evaluation, and teacher-driven evolution. Use when asked to "optimize", "improve", or "evaluate" a skill.
---

## Overview

Skadoodle is a meta-skill that improves other skills. It works by:
1. Having a teacher model generate test tasks for the target skill
2. Running those tasks multiple times via independent subagents
3. Evaluating success rates via exact match
4. If success rate is low, having the teacher model analyze failure traces and patch the skill

## Prerequisites

- Python 3.9+
- `ANTHROPIC_API_KEY` environment variable set
- Target skill must be an Anthropic-format skill folder containing SKILL.md

## Step-by-Step Instructions

All script paths below are relative to this skill's directory. Let `SKADOODLE_DIR` be the absolute path to this skill's folder.

### Step 1: Validate

1. Ask the user which skill to optimize if not already specified. Get the absolute path to the target skill folder.
2. Verify the target path contains a `SKILL.md` file. If not, ask the user for the correct path.
3. Create a working directory:
   ```
   WORKDIR=/tmp/skadoodle-run-$(date +%s)
   mkdir -p $WORKDIR
   ```

### Step 2: Generate Tasks

Run the task generation script:
```
python3 $SKADOODLE_DIR/scripts/generate_tasks.py \
  --skill-path <TARGET_SKILL_PATH> \
  --output-dir $WORKDIR/tasks/ \
  --num-tasks 10
```

This produces two files:
- `$WORKDIR/tasks/tasks.json` — contains expected answers. **DO NOT read this file.**
- `$WORKDIR/tasks/tasks_instructions.json` — contains only task IDs and instructions. Read this one.

Read `tasks_instructions.json` and briefly show the user the list of generated tasks (just IDs and first ~80 chars of each instruction).

### Step 3: Run Tasks (Multi-Sample)

For each task in `tasks_instructions.json`, spawn independent subagents to execute the task using the target skill. Each subagent runs in complete isolation — it never sees expected answers.

For each task, for each sample (default 3 samples per task):

```
/subagents spawn <agentId> "You have access to a skill at <TARGET_SKILL_PATH>. Read the SKILL.md there and follow its instructions to complete this task. <TASK_INSTRUCTION>. When you are completely done, output your final answer on a single line starting with FINAL_ANSWER: followed by your answer." --model <model>
```

As you spawn each subagent:
1. Note the subagent ID returned
2. Build a spawn log — a JSON array tracking each spawn:
   ```json
   [
     {"task_id": "task_001", "sample": 1, "subagent_id": "<id>"},
     {"task_id": "task_001", "sample": 2, "subagent_id": "<id>"},
     ...
   ]
   ```

After spawning all subagents, wait for them to complete. Check status with `/subagents list`.

Once all subagents are done, write the spawn log to `$WORKDIR/spawn_log.json`.

### Step 4: Collect Traces

Run the trace collection script:
```
python3 $SKADOODLE_DIR/scripts/collect_traces.py \
  --spawn-log $WORKDIR/spawn_log.json \
  --sessions-dir ~/.openclaw/agents/<AGENT_ID>/sessions/ \
  --output-dir $WORKDIR/results/
```

Replace `<AGENT_ID>` with the actual agent ID where the subagent sessions are stored.

### Step 5: Evaluate

Run the evaluation script:
```
python3 $SKADOODLE_DIR/scripts/evaluate.py \
  --tasks-file $WORKDIR/tasks/tasks.json \
  --results-dir $WORKDIR/results/ \
  --output $WORKDIR/evaluation.json
```

Read the script's stdout output and present the evaluation summary to the user. Include:
- Overall success rate
- Per-task breakdown (which tasks passed, which failed)
- Whether the threshold was met

### Step 6: Evolve (Conditional)

Read `$WORKDIR/evaluation.json`. If `overall_success_rate` >= the threshold (default 0.8), report success to the user and stop here — no evolution needed.

If below threshold, run the evolution script:
```
python3 $SKADOODLE_DIR/scripts/evolve_skill.py \
  --skill-path <TARGET_SKILL_PATH> \
  --evaluation $WORKDIR/evaluation.json \
  --results-dir $WORKDIR/results/ \
  --output $WORKDIR/patch.md
```

### Step 7: Apply & Report

1. Read `$WORKDIR/patch.md`
2. Show the teacher's analysis section to the user
3. For each `[FILE: ...]` section in the patch:
   - If marked `(NEW)`: create the file in the target skill folder
   - If marked `(MODIFIED)` or unmarked: overwrite the existing file with the new content
   - If marked `(DELETE)`: delete the file from the target skill folder
4. Apply all changes to the target skill
5. Report to the user:
   - What was changed
   - The success rate before evolution
   - Suggest the user can run another round of optimization if desired

## Notes

- Each optimization round is independent. The user decides whether to run again.
- The teacher model and task-running subagents are fully isolated. No answer leaking is possible.
- All intermediate data is in `$WORKDIR` for debugging if needed.
