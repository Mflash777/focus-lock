"""Focus Lock: block games and distracting sites until a timer runs out.

Run:  python focus_lock.py            (asks for admin, edits the real hosts file)
Test: python focus_lock.py --dry-run  (no admin, fake hosts file, kills nothing)
"""
import csv
import ctypes
import io
import json
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
import winreg
from tkinter import messagebox

import blocker

FROZEN = getattr(sys, "frozen", False)  # True when running as the built .exe
# Settings and saved state live next to the .exe (or script), so they persist.
HERE = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
CONFIG_PATH = os.path.join(HERE, "config.json")
STATE_PATH = os.path.join(HERE, "state.json")
DRY_RUN = "--dry-run" in sys.argv
HOSTS_PATH = (os.path.join(HERE, "fake_hosts.txt") if DRY_RUN
              else os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), r"System32\drivers\etc\hosts"))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TICK_MS = 2000

# Browser policies: block sites inside Chrome/Edge even if they bypass the hosts file.
POLICY_ROOT = winreg.HKEY_CURRENT_USER if DRY_RUN else winreg.HKEY_LOCAL_MACHINE
POLICY_KEYS = ([r"Software\FocusLockTest\Chrome", r"Software\FocusLockTest\Edge"] if DRY_RUN
               else [r"SOFTWARE\Policies\Google\Chrome", r"SOFTWARE\Policies\Microsoft\Edge"])
OWNED_PATH = os.path.join(HERE, "policy_owned.json")  # what WE created, so we only undo that


# ---------- system helpers ----------
def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> None:
    script = [] if FROZEN else [os.path.abspath(__file__)]
    args = " ".join(f'"{a}"' for a in script + sys.argv[1:])
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # the new copy unpacks itself fresh
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, args, HERE, 1)


def read_hosts() -> str:
    if not os.path.exists(HOSTS_PATH):
        return ""
    with open(HOSTS_PATH, encoding="latin-1", newline="") as f:
        return f.read()


def write_hosts(text: str) -> None:
    with open(HOSTS_PATH, "w", encoding="latin-1", newline="") as f:
        f.write(text)
    if not DRY_RUN:
        subprocess.run(["ipconfig", "/flushdns"], capture_output=True, creationflags=NO_WINDOW)


def running_processes() -> list[str]:
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True,
                         text=True, creationflags=NO_WINDOW).stdout
    return [row[0] for row in csv.reader(io.StringIO(out)) if row]


def _load_owned() -> list:
    try:
        with open(OWNED_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save_owned(owned: list) -> None:
    with open(OWNED_PATH, "w", encoding="utf-8") as f:
        json.dump(owned, f)


def _key_exists(path: str) -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(POLICY_ROOT, path))
        return True
    except FileNotFoundError:
        return False


def _value_exists(path: str, name: str) -> bool:
    try:
        with winreg.OpenKey(POLICY_ROOT, path) as k:
            winreg.QueryValueEx(k, name)
        return True
    except FileNotFoundError:
        return False


def apply_browser_policy(domains: list[str]) -> None:
    """Add URLBlocklist + secure-DNS-off, but never touch settings we didn't create."""
    owned = _load_owned()
    for base in POLICY_KEYS:
        lst = base + r"\URLBlocklist"
        if ["list", lst] in owned or not _key_exists(lst):
            with winreg.CreateKeyEx(POLICY_ROOT, lst, 0, winreg.KEY_SET_VALUE) as k:
                for i, d in enumerate(domains, start=1):
                    winreg.SetValueEx(k, str(i), 0, winreg.REG_SZ, d)
            if ["list", lst] not in owned:
                owned.append(["list", lst])
        if ["doh", base] in owned or not _value_exists(base, "DnsOverHttpsMode"):
            with winreg.CreateKeyEx(POLICY_ROOT, base, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "DnsOverHttpsMode", 0, winreg.REG_SZ, "off")
            if ["doh", base] not in owned:
                owned.append(["doh", base])
    _save_owned(owned)


def remove_browser_policy() -> None:
    for kind, path in _load_owned():
        try:
            if kind == "list":
                winreg.DeleteKey(POLICY_ROOT, path)
            else:
                with winreg.OpenKey(POLICY_ROOT, path, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, "DnsOverHttpsMode")
        except FileNotFoundError:
            pass
    try:
        os.remove(OWNED_PATH)
    except FileNotFoundError:
        pass


def kill(name: str) -> None:
    if DRY_RUN:
        print(f"[dry-run] would kill {name}")
        return
    subprocess.run(["taskkill", "/F", "/IM", name], capture_output=True, creationflags=NO_WINDOW)


# ---------- app ----------
class FocusLock:
    def __init__(self, root: tk.Tk, cfg: dict):
        self.root, self.cfg = root, cfg
        self.end_ts = None
        root.title("Focus Lock" + (" (dry run)" if DRY_RUN else ""))
        root.resizable(False, False)
        self.frame = None

        saved = blocker.load_state(STATE_PATH)
        if saved and saved > time.time():
            self.start_lock(saved)          # resume after a crash / Task Manager kill
        else:
            self.unblock()                  # clean up anything left behind
            self.show_setup()

    def _new_frame(self) -> tk.Frame:
        if self.frame:
            self.frame.destroy()
        self.frame = tk.Frame(self.root, padx=20, pady=16)
        self.frame.pack()
        return self.frame

    # --- setup screen ---
    def show_setup(self) -> None:
        f = self._new_frame()
        self.root.attributes("-topmost", False)
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)
        tk.Label(f, text="Focus Lock", font=("Segoe UI", 18, "bold")).pack()
        tk.Label(f, text="Blocks YouTube, Instagram, TikTok and games.").pack(pady=(2, 10))
        row = tk.Frame(f)
        row.pack()
        tk.Label(row, text="Minutes:").pack(side="left")
        self.minutes = tk.Spinbox(row, from_=1, to=600, width=5)
        self.minutes.delete(0, "end")
        self.minutes.insert(0, str(self.cfg.get("default_minutes", 50)))
        self.minutes.pack(side="left", padx=6)
        tk.Button(f, text="Start", width=14, command=self.on_start).pack(pady=12)

    def on_start(self) -> None:
        try:
            mins = int(self.minutes.get())
        except ValueError:
            return
        if not 1 <= mins <= 600:
            return
        if not messagebox.askyesno("Start lock?", f"Lock for {mins} minutes?\nYou can't easily stop it."):
            return
        self.start_lock(time.time() + mins * 60)

    # --- lock screen ---
    def start_lock(self, end_ts: float) -> None:
        self.end_ts = end_ts
        blocker.save_state(STATE_PATH, end_ts)
        self.block()
        f = self._new_frame()
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", lambda: None)  # close button does nothing
        tk.Label(f, text="Focus time", font=("Segoe UI", 12)).pack()
        self.clock = tk.Label(f, text="", font=("Consolas", 32, "bold"))
        self.clock.pack()
        tk.Label(f, text="Sites and games are blocked.", fg="gray").pack()
        self.quit_area = tk.Frame(f)
        self.quit_area.pack(pady=(10, 0))
        tk.Button(self.quit_area, text="Quit early…", command=self.show_quit_box).pack()
        self.tick()

    def show_quit_box(self) -> None:
        for w in self.quit_area.winfo_children():
            w.destroy()
        phrase = self.cfg["quit_phrase"]
        tk.Label(self.quit_area, text="Type this exactly to quit:", fg="gray").pack()
        tk.Label(self.quit_area, text=phrase, wraplength=300, font=("Segoe UI", 9, "italic")).pack()
        entry = tk.Entry(self.quit_area, width=45)
        entry.pack(pady=4)
        for seq in ("<<Paste>>", "<Control-v>", "<Shift-Insert>", "<Button-2>", "<Button-3>"):
            entry.bind(seq, lambda e: "break")  # no pasting the phrase
        entry.focus_set()

        def submit(_=None):
            if blocker.check_quit_phrase(entry.get(), phrase):
                self.finish(early=True)
            else:
                entry.delete(0, "end")
        entry.bind("<Return>", submit)
        tk.Button(self.quit_area, text="Quit", command=submit).pack()

    def tick(self) -> None:
        if self.end_ts is None:
            return
        left = self.end_ts - time.time()
        if left <= 0:
            self.finish(early=False)
            return
        m, s = divmod(int(left), 60)
        h, m = divmod(m, 60)
        self.clock.config(text=f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}")
        self.block()  # re-apply in case someone edited the hosts file
        for name in blocker.procs_to_kill(running_processes(), self.cfg["blocked_apps"],
                                          self.cfg["protected_apps"]):
            kill(name)
        self.root.after(TICK_MS, self.tick)

    def finish(self, early: bool) -> None:
        self.end_ts = None
        self.unblock()
        blocker.clear_state(STATE_PATH)
        self.show_setup()
        messagebox.showinfo("Focus Lock", "Stopped early." if early else "Time's up — nice work! Everything is unblocked.")

    # --- blocking ---
    def block(self) -> None:
        current = read_hosts()
        wanted = blocker.add_block(current, self.cfg["blocked_sites"])
        if wanted != current:
            write_hosts(wanted)
        apply_browser_policy(self.cfg["browser_blocked"])

    def unblock(self) -> None:
        remove_browser_policy()
        current = read_hosts()
        cleaned = blocker.remove_block(current)
        if cleaned != current:
            write_hosts(cleaned)


def main() -> None:
    if not DRY_RUN and not is_admin():
        relaunch_as_admin()
        return
    if FROZEN and not os.path.exists(CONFIG_PATH):
        shutil.copy(os.path.join(sys._MEIPASS, "config.json"), CONFIG_PATH)  # first run: write defaults
    root = tk.Tk()
    FocusLock(root, blocker.load_config(CONFIG_PATH))
    root.mainloop()


if __name__ == "__main__":
    main()
