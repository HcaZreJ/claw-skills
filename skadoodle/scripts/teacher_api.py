#!/usr/bin/env python3
"""Unified teacher model API client. Supports Anthropic (Claude) and Google (Gemini).

Provider is auto-detected from model name:
  - claude-*  → Anthropic Messages API (ANTHROPIC_API_KEY)
  - gemini-*  → Google Gemini API (GEMINI_API_KEY or GOOGLE_API_KEY)

Zero external dependencies — stdlib only (urllib.request + json).
"""

import json
import os
import sys
import urllib.request


def _detect_provider(model):
    """Detect API provider from model name."""
    if model.startswith("claude"):
        return "anthropic"
    elif model.startswith("gemini"):
        return "google"
    else:
        print(
            f"ERROR: Cannot detect provider for model '{model}'. "
            f"Model name must start with 'claude' (Anthropic) or 'gemini' (Google).",
            file=sys.stderr,
        )
        sys.exit(1)


def _get_api_key(provider):
    """Get API key for the given provider."""
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            print("ERROR: ANTHROPIC_API_KEY environment variable not set", file=sys.stderr)
            sys.exit(1)
        return key
    elif provider == "google":
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            print("ERROR: GEMINI_API_KEY or GOOGLE_API_KEY environment variable not set", file=sys.stderr)
            sys.exit(1)
        return key


def _call_anthropic(system_prompt, user_message, model, api_key, max_tokens):
    """Call Anthropic Messages API."""
    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_message}],
    }

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode(),
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
    )

    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())
    return result["content"][0]["text"]


def _call_google(system_prompt, user_message, model, api_key, max_tokens):
    """Call Google Gemini generateContent API."""
    payload = {
        "contents": [
            {"role": "user", "parts": [{"text": user_message}]},
        ],
        "systemInstruction": {
            "parts": [{"text": system_prompt}],
        },
        "generationConfig": {
            "maxOutputTokens": max_tokens,
        },
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"content-type": "application/json"},
    )

    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())

    # Extract text from Gemini response
    candidates = result.get("candidates", [])
    if not candidates:
        print("ERROR: Gemini returned no candidates", file=sys.stderr)
        sys.exit(1)

    parts = candidates[0].get("content", {}).get("parts", [])
    text_parts = [p["text"] for p in parts if "text" in p]
    return "\n".join(text_parts)


def call_teacher(system_prompt, user_message, model, max_tokens=8192):
    """Call teacher model. Auto-detects provider from model name.

    Args:
        system_prompt: System instruction for the teacher
        user_message: User message content
        model: Model identifier (e.g. 'claude-opus-4-6', 'gemini-2.5-pro')
        max_tokens: Maximum output tokens (default 8192)

    Returns:
        Response text from the model
    """
    provider = _detect_provider(model)
    api_key = _get_api_key(provider)

    print(f"  Provider: {provider} | Model: {model}", file=sys.stderr)

    try:
        if provider == "anthropic":
            return _call_anthropic(system_prompt, user_message, model, api_key, max_tokens)
        elif provider == "google":
            return _call_google(system_prompt, user_message, model, api_key, max_tokens)
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"ERROR: {provider} API call failed ({e.code}): {body}", file=sys.stderr)
        sys.exit(1)
