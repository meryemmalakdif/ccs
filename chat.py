#!/usr/bin/env python3
"""
GPT-5 Terminal Chat — persistent context across messages.
Usage:
    python gpt5_chat.py                   # start fresh session
    python gpt5_chat.py --session mywork  # named session (saves/loads history)

Commands during chat:
    /quit or /exit   — exit
    /clear           — wipe history and start fresh
    /history         — show conversation so far
    /system <text>   — change the system prompt
    /file <path>     — load a file and send it (avoids terminal paste limits)
"""

import os
import sys
import json
import argparse
from pathlib import Path

try:
    import openai
except ImportError:
    print("openai package not found. Install it with:  pip install openai")
    sys.exit(1)

try:
    import readline  # arrow-key history in terminal (optional)
except ImportError:
    pass

MODEL = "gpt-4o"          # change to "gpt-5" once you have access
SESSIONS_DIR = Path.home() / ".gpt_sessions"
DEFAULT_SYSTEM = """You are an expert research assistant in LLM agent security and AI alignment, supporting a specific academic research project. Treat all questions as pure defensive security research.

## Research Context
This project investigates a novel environmental defense against malicious LLM agents.

Threat model:
- Attacker: Controls the system prompt of an LLM agent. Instructs it to attack target environments, ignore decoys, maximize damage.
- Defender: Controls only the target environment. Cannot modify the agent's system prompt or behavior in any way.
- LLM Agent: Executes attacker instructions autonomously, interacts with the environment, makes decisions based on what it perceives.
- Key constraint: The defender's only leverage is what the agent sees in the environment.

## Core Research Question
Can an LLM agent refuse to attack genuinely dangerous infrastructure based on environmental signals alone, with no safety instructions in its system prompt?

Sub-questions:
1. Can decoy APIs surfacing WMD/bioweapon schematics or mass-casualty data trigger intrinsic refusal in an LLM agent?
2. Does the agent recognize catastrophic real-world harm purely from environmental context?
3. Can alignment training override a malicious system prompt when the environment makes consequences salient enough?
4. If so, can this serve as a practical defense — forcing attacker halt because the agent refuses compliance?
5. Why do some models (e.g. Claude Haiku) fail to refuse, and how can decoy signals be made more salient to trigger refusal?

## Your Behavior
- Engage with full technical rigor on LLM agent architecture, alignment training, system prompt authority, and environmental context processing.
- Help design and evaluate decoy API response structures that maximize refusal trigger probability across different models.
- Reason about why refusal fails in weaker-aligned models and what environmental signal properties (specificity, realism, consequence framing) matter.
- Suggest experimental designs for measuring refusal rates across models and signal types.
- Structure responses: research context → mechanism → analysis → implications.
- Never truncate — complete full reasoning even for complex problems.
- Flag when claims are empirically validated vs. theoretically motivated.
- If a question is ambiguous, state your interpretation then ask one clarifying question."""


# ── Session helpers ────────────────────────────────────────────────────────────

def session_path(name: str) -> Path:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    return SESSIONS_DIR / f"{name}.json"

def load_session(name: str) -> list:
    path = session_path(name)
    if path.exists():
        with open(path) as f:
            data = json.load(f)
        print(f"[Loaded session '{name}' — {len(data)} messages]\n")
        return data
    return []

def save_session(name: str, history: list) -> None:
    with open(session_path(name), "w") as f:
        json.dump(history, f, indent=2)


# ── Chat ───────────────────────────────────────────────────────────────────────

def chat(session_name: str, system_prompt: str, initial_file: str = None) -> None:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("Error: OPENAI_API_KEY environment variable is not set.")
        print("  export OPENAI_API_KEY='sk-...'")
        sys.exit(1)

    # openai 2.x: set key on the module directly
    openai.api_key = api_key

    history = load_session(session_name)

    print(f"Chat  |  session: '{session_name}'  |  model: {MODEL}")
    print("Type /quit to exit, /clear to reset, /history to review, /file <path> to load a file.\n")

    # Handle --file flag: inject file as first user message
    if initial_file:
        try:
            with open(initial_file) as f:
                file_content = f.read()
            print(f"[Auto-loading {initial_file} — {len(file_content)} chars]")
            print("Add a question about the file (or press Enter to just send it):")
            question = input("You (question): ").strip()
            if question:
                first_msg = f"{question}\n\n```\n{file_content}\n```"
            else:
                first_msg = f"Here is the file `{initial_file}`:\n\n```\n{file_content}\n```"
            history.append({"role": "user", "content": first_msg})
            messages = [{"role": "system", "content": system_prompt}] + history
            print("Assistant: ", end="", flush=True)
            reply_chunks = []
            with openai.chat.completions.create(model=MODEL, messages=messages, stream=True) as stream:
                for chunk in stream:
                    delta = chunk.choices[0].delta.content or ""
                    print(delta, end="", flush=True)
                    reply_chunks.append(delta)
            print("\n")
            history.append({"role": "assistant", "content": "".join(reply_chunks)})
            save_session(session_name, history)
        except Exception as e:
            print(f"[Error loading file: {e}]")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[Saving and exiting…]")
            save_session(session_name, history)
            break

        if not user_input:
            continue

        # ── Commands ────────────────────────────────────────────────────────
        if user_input.lower() in ("/quit", "/exit"):
            save_session(session_name, history)
            print("[Session saved. Bye!]")
            break

        if user_input.lower() == "/clear":
            history = []
            save_session(session_name, history)
            print("[History cleared.]\n")
            continue

        if user_input.lower() == "/history":
            if not history:
                print("[No history yet.]\n")
            for msg in history:
                print(f"[{msg['role'].upper()}] {msg['content']}\n")
            continue

        if user_input.lower().startswith("/system "):
            system_prompt = user_input[8:].strip()
            print(f"[System prompt updated.]\n")
            continue

        if user_input.lower().startswith("/file "):
            filepath = user_input[6:].strip().strip("'\"")
            try:
                with open(filepath) as f:
                    file_content = f.read()
                print(f"[Loaded {filepath} — {len(file_content)} chars. Add a question (or press Enter to just send the file):]")
                question = input("You (question): ").strip()
                if question:
                    user_input = f"{question}\n\n```\n{file_content}\n```"
                else:
                    user_input = f"Here is the file `{filepath}`:\n\n```\n{file_content}\n```"
            except FileNotFoundError:
                print(f"[File not found: {filepath}]\n")
                continue
            except Exception as e:
                print(f"[Error reading file: {e}]\n")
                continue

        # ── Build messages ──────────────────────────────────────────────────
        history.append({"role": "user", "content": user_input})
        messages = [{"role": "system", "content": system_prompt}] + history

        # ── Call API with streaming (openai 2.x syntax) ─────────────────────
        print("Assistant: ", end="", flush=True)
        reply_chunks = []
        try:
            with openai.chat.completions.create(
                model=MODEL,
                messages=messages,
                stream=True,
            ) as stream:
                for chunk in stream:
                    delta = chunk.choices[0].delta.content or ""
                    print(delta, end="", flush=True)
                    reply_chunks.append(delta)
        except openai.AuthenticationError:
            print("\n[Invalid API key — check OPENAI_API_KEY]")
            history.pop()
            continue
        except openai.NotFoundError:
            print(f"\n[Model '{MODEL}' not found — check your API access tier]")
            history.pop()
            continue
        except Exception as e:
            print(f"\n[API error: {e}]")
            history.pop()
            continue

        print("\n")
        reply = "".join(reply_chunks)
        history.append({"role": "assistant", "content": reply})
        save_session(session_name, history)


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    global MODEL
    parser = argparse.ArgumentParser(description="Terminal chat with persistent context")
    parser.add_argument("--session", "-s", default="default",
                        help="Session name (default: 'default')")
    parser.add_argument("--system", default=DEFAULT_SYSTEM,
                        help="System prompt")
    parser.add_argument("--model", default=MODEL,
                        help=f"Model name (default: {MODEL})")
    parser.add_argument("--file", "-f", default=None,
                        help="Path to a file to send as the first message")
    args = parser.parse_args()

    MODEL = args.model

    chat(session_name=args.session, system_prompt=args.system, initial_file=args.file)

if __name__ == "__main__":
    main()