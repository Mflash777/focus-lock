# Focus Lock — Design

## Why
While working in Bluebook, Claude Code and Chrome, I drift to games and to YouTube,
Instagram and TikTok. I want a timer that makes those unavailable and is hard to quit early.

## Goals
- Pick a duration, press Start, and the lock runs until the timer ends.
- Websites blocked in every browser: YouTube, Instagram, TikTok.
- Game apps are closed as soon as they open (Steam, Roblox, Epic Games, etc.).
- Bluebook, Claude Code and Chrome keep working normally.
- Hard to quit: no close button; quitting early means typing a long sentence.
- Everything goes back to normal when the timer ends.

## Non-goals / anti-goals
- Not a full-screen takeover: it must never cover or block the work apps.
- Not cheat-proof against someone with admin skills. It only has to beat impulse.
- Must never leave sites blocked for good after a crash.
- Not for use during a real SAT or AP exam in Bluebook.

## Approaches considered
- **A. Python desktop app (chosen):** blocks sites through the hosts file and closes game processes. Covers both games and sites.
- B. Chrome extension: blocks sites only and is easy to turn off.
- C. Full-screen lockdown browser: would hide Bluebook and Claude Code.

## How (builder's calls)
- One script, `focus_lock.py`, using only Python's standard library (tkinter). Nothing to install.
- Restarts itself as admin (needed to edit `C:\Windows\System32\drivers\etc\hosts`).
- Hosts entries go between `# FOCUS-LOCK START/END` marker lines, followed by `ipconfig /flushdns`.
- Every 2 seconds, `taskkill` closes any process on the block list.
- The block lists (sites and apps) live in `config.json` so they can be edited without touching code.
- `state.json` stores the end time. If the app is killed in Task Manager and reopened, the lock picks up where it left off. If the time has already passed, it cleans up.
- The countdown window stays on top, is small, and ignores the close button.
- Known gap: Chrome's "secure DNS" setting can bypass the hosts file. The README says to turn it off.
