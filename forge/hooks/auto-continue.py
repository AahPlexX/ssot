"""Claude Code hooks for the SSOT book workflow. No tool permissions are changed."""

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


MAX_CONTINUATIONS = 100
ACTIVE_STAGES = {"charter", "competencies", "ledger", "graph", "plan", "draft", "audit"}
CONTINUE_REASON = (
    "This SSOT book is still in progress. Continue as if the user said Continue: "
    "reload ssot-book/state.json and the current stage instructions, do the next "
    "batch of work, and save progress. Do not start a new book. If the run reaches "
    "done, point the user to manifest.md and open_issues.md."
)


def read_json(path):
    if path.is_symlink() or not path.is_file():
        return None
    with path.open("rb") as source:
        data = source.read(1_048_577)
    if len(data) > 1_048_576:
        return None
    try:
        value = json.loads(data)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def save_marker(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            json.dump(data, output)
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def progress(state):
    if state is None or state.get("stage") not in ACTIVE_STAGES:
        return None
    if type(state.get("cursor")) is not int or state["cursor"] < 0 or not isinstance(state.get("queue"), list):
        return None
    keys = ("stage", "cursor", "queue", "audit_round", "retries")
    snapshot = json.dumps([state.get(key) for key in keys], sort_keys=True)
    return hashlib.sha256(snapshot.encode()).hexdigest()


def run(event):
    if not isinstance(event, dict) or event.get("agent_id"):
        return None
    kind, session, cwd = (event.get(k) for k in ("hook_event_name", "session_id", "cwd"))
    data_dir = os.environ.get("CLAUDE_PLUGIN_DATA")
    if kind not in {"UserPromptSubmit", "Stop"} or not session or not cwd or not data_dir:
        return None
    marker = Path(data_dir) / "auto-continue" / (hashlib.sha256(session.encode()).hexdigest() + ".json")
    if os.environ.get("SSOT_AUTO_CONTINUE") == "0":
        marker.unlink(missing_ok=True)
        return None
    project = Path(cwd).resolve()
    book = project / "ssot-book"
    state_file = book / "state.json"

    if kind == "UserPromptSubmit":
        # Any other submitted prompt, including manual Continue, disarms the loop.
        marker.unlink(missing_ok=True)
        parts = event.get("prompt", "").split(maxsplit=1)
        if len(parts) == 2 and parts[0] == "/ssot-forge:ssot" and not book.is_symlink():
            save_marker(marker, {"cwd": str(project), "count": 0, "seen": [progress(read_json(state_file))]})
        return None

    run_state = read_json(marker)
    if run_state is None:
        return None
    if run_state.get("cwd") != str(project) or book.is_symlink():
        marker.unlink(missing_ok=True)
        return None
    state = read_json(state_file)
    if state is not None and state.get("stage") == "done":
        marker.unlink(missing_ok=True)
        return None
    current = progress(state)
    if current is None or current in run_state["seen"] or run_state["count"] >= MAX_CONTINUATIONS:
        marker.unlink(missing_ok=True)
        return {"systemMessage": "SSOT auto-continue paused: no new saved progress, unreadable state, or continuation limit reached. Check ssot-book/state.json and use /ssot-forge:continue to resume manually."}
    run_state["seen"].append(current)
    run_state["count"] += 1
    save_marker(marker, run_state)
    return {"decision": "block", "reason": CONTINUE_REASON}


if __name__ == "__main__":
    try:
        result = run(json.load(sys.stdin))
        if result is not None:
            print(json.dumps(result))
    except (OSError, ValueError, TypeError, AttributeError, KeyError, RecursionError):
        # A malformed or unavailable file must never trap the user in a hook loop.
        pass
