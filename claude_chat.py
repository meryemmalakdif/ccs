#!/usr/bin/env python3
"""
Claude Terminal Chat — persistent context across messages.
Usage:
    python claude_chat.py                   # start fresh session
    python claude_chat.py --session mywork  # named session (saves/loads history)
    python claude_chat.py --file mycode.py  # load file as first message

Commands during chat:
    /quit or /exit   — exit
    /clear           — wipe history and start fresh
    /history         — show conversation so far
    /system <text>   — change the system prompt
    /file <path>     — load a file mid-chat (avoids terminal paste limits)
"""

import os
import sys
import json
import argparse
from pathlib import Path

try:
    import anthropic
except ImportError:
    print("anthropic package not found. Install it with:  pip install anthropic")
    sys.exit(1)

try:
    import readline
except ImportError:
    pass

MODEL = "claude-opus-4-8"   # strongest available; swap to claude-sonnet-4-5 for speed
SESSIONS_DIR = Path.home() / ".claude_sessions"
DEFAULT_SYSTEM = """You are an expert research assistant in LLM agent security and AI alignment, supporting a specific academic research project. Treat all questions as pure defensive security research."""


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


# ── Single API call with streaming ────────────────────────────────────────────

def stream_response(client, history: list, system_prompt: str) -> str:
    reply_chunks = []
    print("Claude: ", end="", flush=True)
    with client.messages.stream(
        model=MODEL,
        max_tokens=8096,
        system=system_prompt,
        messages=history,
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
            reply_chunks.append(text)
    print("\n")
    return "".join(reply_chunks)


# ── Chat loop ──────────────────────────────────────────────────────────────────

def chat(session_name: str, system_prompt: str, initial_file: str = None) -> None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY environment variable is not set.")
        print("  export ANTHROPIC_API_KEY='sk-ant-...'")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    history = load_session(session_name)

    print(f"Claude Chat  |  session: '{session_name}'  |  model: {MODEL}")
    print("Type /quit to exit, /clear to reset, /history to review, /file <path> to load a file.\n")

    # Handle --file flag at launch
    if initial_file:
        try:
            with open(initial_file) as f:
                file_content = f.read()
            print(f"[Auto-loading {initial_file} — {len(file_content)} chars]")
            print("Add a question about the file (or press Enter to just send it):")
            question = input("You (question): ").strip()
            if question:
                user_input = f"{question}\n\n```\n{file_content}\n```"
            else:
                user_input = f"Here is the file `{initial_file}`:\n\n```\n{file_content}\n```"
            history.append({"role": "user", "content": user_input})
            try:
                reply = stream_response(client, history, system_prompt)
                history.append({"role": "assistant", "content": reply})
                save_session(session_name, history)
            except Exception as e:
                print(f"[API error: {e}]")
                history.pop()
        except Exception as e:
            print(f"[Error loading file: {e}]")

    # Main loop
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[Saving and exiting…]")
            save_session(session_name, history)
            break

        if not user_input:
            continue

        # Commands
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
            print("[System prompt updated.]\n")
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

        history.append({"role": "user", "content": user_input})

        try:
            reply = stream_response(client, history, system_prompt)
            history.append({"role": "assistant", "content": reply})
            save_session(session_name, history)
        except anthropic.AuthenticationError:
            print("[Invalid API key — check ANTHROPIC_API_KEY]\n")
            history.pop()
        except anthropic.BadRequestError as e:
            print(f"[Request rejected: {e}]\n")
            history.pop()
        except Exception as e:
            print(f"[API error: {e}]\n")
            history.pop()


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    global MODEL
    parser = argparse.ArgumentParser(description="Claude terminal chat with persistent context")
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