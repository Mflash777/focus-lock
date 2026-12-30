# Focus Lock

Blocks **YouTube, Instagram, TikTok** and **game apps** until your timer runs out.
Bluebook, Claude and Chrome keep working.

## Run it
```
python focus_lock.py
```
Windows asks for admin permission. Say yes: the app needs admin rights to block websites.

1. Choose the number of minutes and press **Start**.
2. A small countdown window stays on top. Its close button does nothing.
3. To quit early, click **Quit early…** and type the sentence exactly. Pasting it won't work.
4. If you kill the app in Task Manager, the sites stay blocked. Opening the app again picks the timer back up.

## One-time Chrome setup (important)
Chrome's "secure DNS" can get around the block. To turn it off:
Chrome → Settings → Privacy and security → Security → **Use secure DNS → Off**.
Then restart Chrome.

## Change what's blocked
Edit `config.json`:
- `blocked_sites`: list each domain *and* its `www.` version.
- `blocked_apps`: process names, as they appear in Task Manager → Details.
- `protected_apps`: never closed, even if they're listed above.

## ⚠ Don't use during a real SAT/AP exam
Bluebook watches for other running apps during official tests.

## Try it safely
```
python focus_lock.py --dry-run
```
This needs no admin rights. It writes to `fake_hosts.txt` and only *prints* which apps it would close.

## Tests
```
python -m unittest discover tests -v
```

## Build the .exe
```
powershell -ExecutionPolicy Bypass -File .\build.ps1
```
This creates `dist\FocusLock.exe`. It works offline and doesn't need Python to run.
On first run it writes `config.json` next to itself; edit that copy to change the block list.
If it gets stuck, end **FocusLock.exe** in Task Manager and open it again; the timer resumes.
Antivirus may block unsigned, home-built programs like this one.
