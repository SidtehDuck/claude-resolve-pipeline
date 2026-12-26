# Resolve Free on Linux (KDE Plasma Wayland, NVIDIA + Intel laptop)

## Launch
Use a small wrapper script that unloads the KDE Global Menu, kills `gmenudbusmenuproxy`, runs `/opt/resolve/bin/resolve` (with `prime-run` on a laptop with two GPUs), and restores both on exit. The commands are below.

## Keyboard dead in Resolve (KDE bug 500692)
Symptoms: no keys reach Resolve (Space, search fields, Ctrl+F), **and KWin's Alt+Tab dies while Resolve is focused**. Alt+Tab *into* Resolve still works. It survives reboots and affects every keyboard.
Proof: from another X client, `XGrabKeyboard` on the root window returns AlreadyGrabbed while Resolve runs, and FREE once it quits. Resolve holds an X keyboard grab.
```python
# DISPLAY=:1 python (python-xlib)
from Xlib import display, X
d=display.Display(); r=d.screen().root
s=r.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime); d.ungrab_keyboard(X.CurrentTime); d.sync()
print('AlreadyGrabbed' if s==1 else 'FREE')
```
Fix: **before** launching Resolve, run `qdbus6 org.kde.kded6 /kded org.kde.kded6.unloadModule appmenu` and `pkill -x gmenudbusmenupr`. Doing it while Resolve runs does nothing; save via File > Save Project, quit and relaunch. Ruled out: focus, monitor, env, stuck modifiers, kaccess, xembedsniproxy, xsettingsd. If keys die again, Resolve was launched some other way (session restore, the system menu entry).

## Resolve won't open / hangs at boot
KDE session restore auto-starts a copy that hangs without a window and blocks manual launches. `pgrep -a resolve`, kill **by PID** (`pkill -f resolve` can match your own shell), relaunch. Better: exclude Resolve from session restore in System Settings.

## Other platform facts
- Dual Screen: greyed out in Free on this build. Cinema Viewer (Workspace > Viewer Mode, Ctrl+F) gives full-screen playback.
- Moving Resolve between monitors: a KWin script, or the Meta+Shift+Left/Right window shortcut.
- Codecs: no AAC decode in Free on Linux, and VP9 is unreliable. Transcode everything to DNxHR + PCM.
- LUTs: only `/opt/resolve/LUT` (root). One-time: `sudo mkdir -p /opt/resolve/LUT/<Film> && sudo chown -R $USER /opt/resolve/LUT/<Film>`, then copy the cubes yourself.
- Render target: Media Storage paths only (delivery.md).
- Logs: `~/.local/share/DaVinciResolve/logs/` (ResolveDebug). Look there when a render "completes" with no file.
- System python has no PIL. Use numpy + ffmpeg rawvideo pipes (looks.py `frame()` / `save_png()`), or the tool venvs.

