#!/usr/bin/env python3
"""Read OpenClaw session JSONL files and extract transcripts + final answers."""

import argparse
import json
import os
import sys


def parse_session_jsonl(filepath):
    """Parse an OpenClaw session JSONL file into a transcript and final answer."""
    messages = []

    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            if entry.get("type") != "message":
                continue

            msg = entry.get("message", {})
            role = msg.get("role", "unknown")
            content_blocks = msg.get("content", [])

            # Extract only text blocks (skip thinking, signatures, tool_use, etc.)
            text_parts = []
            for block in content_blocks:
                if isinstance(block, str):
                    text_parts.append(block)
                elif isinstance(block, dict) and block.get("type") == "text":
                    text_parts.append(block.get("text", ""))

            if text_parts:
                messages.append({"role": role, "text": "\n".join(text_parts)})

    # Build transcript
    transcript_lines = []
    for msg in messages:
        tag = msg["role"].upper()
        transcript_lines.append(f"[{tag}] {msg['text']}")
    transcript = "\n\n".join(transcript_lines)

    # Extract final answer from last assistant message
    final_answer = None
    for msg in reversed(messages):
        if msg["role"] == "assistant":
            text = msg["text"]
            marker = "FINAL_ANSWER:"
            idx = text.rfind(marker)
            if idx != -1:
                final_answer = text[idx + len(marker) :].strip()
            break

    return transcript, final_answer


def find_session_file(sessions_dir, subagent_id):
    """Find the session JSONL file for a given subagent.

    Strategy:
    1. Try reading sessions.json index to find sessions for the subagent
    2. Fall back to looking for files matching the subagent_id
    3. Fall back to most recent .jsonl file
    """
    # Strategy 1: sessions.json index
    index_path = os.path.join(sessions_dir, "sessions.json")
    if os.path.exists(index_path):
        try:
            with open(index_path, "r") as f:
                sessions_index = json.load(f)
            # Look through sessions for matching agent/subagent
            if isinstance(sessions_index, list):
                for session in sessions_index:
                    sid = session.get("id", "")
                    jsonl_path = os.path.join(sessions_dir, f"{sid}.jsonl")
                    if os.path.exists(jsonl_path):
                        # Check if this session belongs to our subagent
                        with open(jsonl_path, "r") as jf:
                            first_line = jf.readline().strip()
                            if first_line:
                                entry = json.loads(first_line)
                                # Match by agent ID or session metadata
                                if subagent_id in json.dumps(entry):
                                    return jsonl_path
        except (json.JSONDecodeError, OSError):
            pass

    # Strategy 2: look for files containing the subagent_id in name
    if os.path.isdir(sessions_dir):
        for fname in os.listdir(sessions_dir):
            if fname.endswith(".jsonl") and subagent_id in fname:
                return os.path.join(sessions_dir, fname)

    # Strategy 3: most recent .jsonl file
    if os.path.isdir(sessions_dir):
        jsonl_files = [
            os.path.join(sessions_dir, f)
            for f in os.listdir(sessions_dir)
            if f.endswith(".jsonl")
        ]
        if jsonl_files:
            return max(jsonl_files, key=os.path.getmtime)

    return None


def main():
    parser = argparse.ArgumentParser(description="Collect traces from OpenClaw sessions")
    parser.add_argument("--spawn-log", required=True, help="Path to spawn_log.json")
    parser.add_argument("--sessions-dir", required=True, help="Path to OpenClaw sessions directory")
    parser.add_argument("--output-dir", required=True, help="Output directory for results")
    args = parser.parse_args()

    with open(args.spawn_log, "r") as f:
        spawn_log = json.load(f)

    collected = 0
    with_answer = 0

    for entry in spawn_log:
        task_id = entry["task_id"]
        sample = entry["sample"]
        subagent_id = entry["subagent_id"]

        # Find session file
        session_file = find_session_file(args.sessions_dir, subagent_id)
        if not session_file:
            print(f"WARNING: No session file found for subagent {subagent_id} (task {task_id}, sample {sample})")
            continue

        # Parse session
        transcript, final_answer = parse_session_jsonl(session_file)

        # Write result
        task_dir = os.path.join(args.output_dir, task_id)
        os.makedirs(task_dir, exist_ok=True)

        result = {
            "task_id": task_id,
            "sample": sample,
            "transcript": transcript,
            "final_answer": final_answer,
            "session_file": session_file,
        }

        output_path = os.path.join(task_dir, f"sample_{sample}.json")
        with open(output_path, "w") as f:
            json.dump(result, f, indent=2)

        collected += 1
        if final_answer is not None:
            with_answer += 1

    print(f"Collected {collected}/{len(spawn_log)} traces, {with_answer} with FINAL_ANSWER")


if __name__ == "__main__":
    main()
