"""Pure logic for Focus Lock: hosts-file edits, process filtering, saved state.

Nothing here needs admin rights, so it can all be unit-tested safely.
"""
import json
import os
import re

START = "# FOCUS-LOCK START"
END = "# FOCUS-LOCK END"
# The block always begins with its own "\n" so removing it restores the
# original text exactly, even if the file had no trailing newline.
_BLOCK_RE = re.compile(r"\n" + re.escape(START) + r"\n.*?" + re.escape(END) + r"\n", re.DOTALL)


def remove_block(hosts_text: str) -> str:
    return _BLOCK_RE.sub("", hosts_text)


def add_block(hosts_text: str, sites: list[str]) -> str:
    base = remove_block(hosts_text)  # idempotent: never stack two blocks
    lines = []
    for site in sites:
        lines.append(f"0.0.0.0 {site}")
        lines.append(f":: {site}")  # IPv6 too, or browsers may slip through
    return base + "\n" + START + "\n" + "\n".join(lines) + "\n" + END + "\n"


def procs_to_kill(running: list[str], blocked: list[str], protected: list[str]) -> list[str]:
    """Names from `running` that are blocked and not protected (case-insensitive)."""
    blocked_l = {b.lower() for b in blocked}
    protected_l = {p.lower() for p in protected}
    found = []
    for name in running:
        low = name.lower()
        if low in blocked_l and low not in protected_l and name not in found:
            found.append(name)
    return found


def check_quit_phrase(typed: str, phrase: str) -> bool:
    """Return True if what the user typed is good enough to quit early."""
    # Strict: must match exactly, and an empty phrase never unlocks.
    return bool(phrase) and typed == phrase


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_state(path: str, end_ts: float) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"end_ts": end_ts}, f)


def load_state(path: str) -> float | None:
    try:
        with open(path, encoding="utf-8") as f:
            return float(json.load(f)["end_ts"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def clear_state(path: str) -> None:
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
