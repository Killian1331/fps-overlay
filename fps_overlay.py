"""FPS-Overlay: Einstellungs-App + Overlay, das nur in Spielen erscheint. Kein Hook, geht auch mit Anti-Cheat.
Braucht PresentMon.exe (liegt in der .exe oder neben dem Skript). Einstellungen: %APPDATA%\\FPS-Overlay\\settings.json"""
import collections, ctypes, json, os, subprocess, sys, threading, time
import psutil

NOWIN = 0x08000000  # kein Konsolenfenster fuer Unterprozesse
CORNERS = ["Oben links", "Oben rechts", "Unten links", "Unten rechts"]
# Programme, die Bilder zeigen, aber keine Spiele sind (Overlay bleibt dort aus)
IGNORE = {"explorer.exe", "dwm.exe", "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe",
          "discord.exe", "spotify.exe", "steam.exe", "steamwebhelper.exe", "epicgameslauncher.exe", "claude.exe",
          "code.exe", "taskmgr.exe", "vlc.exe", "python.exe", "pythonw.exe", "fps-overlay.exe",
          "applicationframehost.exe", "searchhost.exe", "shellexperiencehost.exe"}
DEFAULTS = dict(fps=True, gpu_use=True, gpu_temp=True, cpu_use=True, cpu_temp=False, ram=True,
                only_games=True, preview=False, corner="Oben links", x=16, y=16, scale=100, alpha=82)
SETTINGS = os.path.join(os.environ.get("APPDATA", "."), "FPS-Overlay", "settings.json")

frames = collections.deque()  # (Zeit, Prozessname) pro Frame der letzten Sekunde
pm = None
cfg = dict(DEFAULTS)  # aktuelle Einstellungen, auch fuer die Hintergrund-Threads
cpu_temp = "--"  # Windows gibt die CPU-Temperatur nur ueber LibreHardwareMonitor/HWiNFO her


def app_of(line):
    """Prozessname aus einer PresentMon-CSV-Zeile; None bei Kopf- und Leerzeilen."""
    name = line.split(",", 1)[0].strip()
    return None if not name or name == "Application" else name


def fps_reader():
    global pm
    exe = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "PresentMon.exe")
    pm = subprocess.Popen([exe, "--output_stdout", "--stop_existing_session", "--no_console_stats"],
                          stdout=subprocess.PIPE, text=True, creationflags=NOWIN)
    for line in pm.stdout:
        name = app_of(line)
        if name:
            frames.append((time.time(), name.lower()))


def foreground_app():
    u = ctypes.windll.user32
    pid = ctypes.c_ulong()
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    try:
        return psutil.Process(pid.value).name().lower()
    except Exception:
        return ""


def gpu():
    """(Auslastung, Temperatur) als Text; '?' wenn keine NVIDIA-Karte."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
            text=True, creationflags=NOWIN)
        use, temp = out.splitlines()[0].split(",")
        return f"{float(use):.0f}%", f"{float(temp):.0f}°C"
    except Exception:  # shortcut: nur NVIDIA, AMD/Intel zeigen "?"
        return "?", "?"


def temp_reader():
    """Liest die CPU-Temperatur aus LibreHardwareMonitor (muss laufen), sonst bleibt '--'."""
    global cpu_temp
    cmd = ("Get-CimInstance -Namespace root/LibreHardwareMonitor -ClassName Sensor -ErrorAction Stop | "
           "Where-Object {$_.SensorType -eq 'Temperature' -and $_.Name -match 'CPU Package|Core \\(Tctl|Core Average|CPU Total'} | "
           "Select-Object -First 1 -ExpandProperty Value")
    while True:
        if cfg["cpu_temp"]:
            try:
                v = subprocess.check_output(["powershell", "-NoProfile", "-Command", cmd], text=True,
                                            stderr=subprocess.DEVNULL, creationflags=NOWIN, timeout=10).strip()
                cpu_temp = f"{float(v):.0f}°C"
            except Exception:
                cpu_temp = "--"
        time.sleep(3)


def main():
    import tkinter as tk
    from tkinter import ttk
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # scharfe Schrift, richtige Bildschirmgroesse
    except Exception:
        pass
    threading.Thread(target=fps_reader, daemon=True).start()
    threading.Thread(target=temp_reader, daemon=True).start()

    root = tk.Tk()
    root.title("FPS-Overlay")
    root.resizable(False, False)

    saved = {}
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            saved = json.load(f)
    except Exception:
        pass
    v = {}
    for k, d in DEFAULTS.items():
        val = saved.get(k, d)
        v[k] = (tk.BooleanVar if isinstance(d, bool) else tk.IntVar if isinstance(d, int) else tk.StringVar)(value=val)
        cfg[k] = val

    def save(*_):
        for k in DEFAULTS:
            try:
                cfg[k] = v[k].get()
            except tk.TclError:  # halb getipptes Zahlenfeld
                pass
        try:
            os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
            with open(SETTINGS, "w", encoding="utf-8") as f:
                json.dump(cfg, f)
        except OSError:
            pass

    for var in v.values():
        var.trace_add("write", save)

    # --- Einstellungsfenster ---
    pad = dict(padx=12, pady=3)
    ttk.Label(root, text="Was soll angezeigt werden?", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(12, 3))
    for i, (key, text) in enumerate([("fps", "FPS"), ("gpu_use", "GPU-Auslastung"), ("gpu_temp", "GPU-Temperatur"),
                                     ("cpu_use", "CPU-Auslastung"), ("cpu_temp", "CPU-Temperatur (braucht LibreHardwareMonitor)"),
                                     ("ram", "RAM")]):
        ttk.Checkbutton(root, text=text, variable=v[key]).grid(row=1 + i, column=0, columnspan=2, sticky="w", **pad)

    ttk.Label(root, text="Position und Größe", font=("Segoe UI", 10, "bold")).grid(row=7, column=0, columnspan=2, sticky="w", padx=12, pady=(12, 3))
    ttk.Label(root, text="Ecke").grid(row=8, column=0, sticky="w", **pad)
    ttk.Combobox(root, textvariable=v["corner"], values=CORNERS, state="readonly", width=14).grid(row=8, column=1, sticky="w", **pad)
    ttk.Label(root, text="Abstand links/rechts (px)").grid(row=9, column=0, sticky="w", **pad)
    ttk.Spinbox(root, from_=0, to=3000, textvariable=v["x"], width=8).grid(row=9, column=1, sticky="w", **pad)
    ttk.Label(root, text="Abstand oben/unten (px)").grid(row=10, column=0, sticky="w", **pad)
    ttk.Spinbox(root, from_=0, to=3000, textvariable=v["y"], width=8).grid(row=10, column=1, sticky="w", **pad)
    ttk.Label(root, text="Größe (%)").grid(row=11, column=0, sticky="w", **pad)
    tk.Scale(root, from_=50, to=250, orient="horizontal", variable=v["scale"], length=150).grid(row=11, column=1, sticky="w", **pad)
    ttk.Label(root, text="Deckkraft (%)").grid(row=12, column=0, sticky="w", **pad)
    tk.Scale(root, from_=30, to=100, orient="horizontal", variable=v["alpha"], length=150).grid(row=12, column=1, sticky="w", **pad)

    ttk.Label(root, text="Anzeige", font=("Segoe UI", 10, "bold")).grid(row=13, column=0, columnspan=2, sticky="w", padx=12, pady=(12, 3))
    ttk.Checkbutton(root, text="Nur in Spielen anzeigen", variable=v["only_games"]).grid(row=14, column=0, columnspan=2, sticky="w", **pad)
    ttk.Checkbutton(root, text="Vorschau (immer anzeigen, zum Einstellen)", variable=v["preview"]).grid(row=15, column=0, columnspan=2, sticky="w", **pad)
    ttk.Label(root, text="Fenster schließen beendet das Overlay.\nMinimieren lässt es im Hintergrund laufen.",
              foreground="#666").grid(row=16, column=0, columnspan=2, sticky="w", padx=12, pady=(10, 12))

    # --- Overlay-Fenster (Glas-Karte, Mausklicks gehen durch) ---
    ov = tk.Toplevel(root)
    ov.overrideredirect(True)
    ov.attributes("-topmost", True)
    BG, GREY, WHITE, BLUE = "#0c1018", "#b7c2d0", "#ffffff", "#5ad6ff"
    ov.configure(bg=BG, highlightbackground="#3a4250", highlightthickness=1)
    names, vals = {}, {}
    for n in ("FPS", "GPU", "CPU", "RAM"):
        names[n] = tk.Label(ov, text=n, fg=GREY, bg=BG, anchor="w")
        vals[n] = tk.Label(ov, fg=BLUE if n == "FPS" else WHITE, bg=BG, anchor="e")
    ov.update()
    u = ctypes.windll.user32
    hwnd = u.GetParent(ov.winfo_id())
    u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x80000 | 0x20)  # Mausklicks gehen durch
    ov.withdraw()

    def close():
        if pm:
            pm.terminate()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)

    def tick():
        now, game = time.time(), foreground_app()
        while frames and now - frames[0][0] > 1:
            frames.popleft()
        fps = sum(1 for _, n in list(frames) if n == game)
        in_game = fps > 0 and game not in IGNORE
        if not (cfg["preview"] or in_game or not cfg["only_games"]):
            ov.withdraw()
            root.after(1000, tick)
            return

        s = cfg["scale"] / 100
        fn, fv = ("Segoe UI", max(6, round(10 * s))), ("Consolas", max(6, round(11 * s)), "bold")
        px, py = round(14 * s), round(3 * s)
        gu, gt = gpu() if (cfg["gpu_use"] or cfg["gpu_temp"]) else ("", "")
        rows = {
            "FPS": str(fps) if cfg["fps"] else "",
            "GPU": " · ".join(t for t, on in ((gu, cfg["gpu_use"]), (gt, cfg["gpu_temp"])) if on),
            "CPU": " · ".join(t for t, on in ((f"{psutil.cpu_percent():.0f}%", cfg["cpu_use"]), (cpu_temp, cfg["cpu_temp"])) if on),
            "RAM": f"{psutil.virtual_memory().used / 2**30:.1f} GB" if cfg["ram"] else "",
        }
        r = 0
        for n, text in rows.items():
            if text:
                names[n].config(font=fn)
                vals[n].config(text=text, font=fv)
                names[n].grid(row=r, column=0, sticky="w", padx=(px, px + 4), pady=py)
                vals[n].grid(row=r, column=1, sticky="e", padx=(0, px), pady=py)
                r += 1
            else:
                names[n].grid_remove()
                vals[n].grid_remove()
        ov.attributes("-alpha", cfg["alpha"] / 100)
        ov.update_idletasks()
        w, h = ov.winfo_reqwidth(), ov.winfo_reqheight()
        sw, sh = ov.winfo_screenwidth(), ov.winfo_screenheight()
        x = cfg["x"] if "links" in cfg["corner"] else sw - w - cfg["x"]
        y = cfg["y"] if "Oben" in cfg["corner"] else sh - h - cfg["y"]
        ov.geometry(f"+{x}+{y}")
        ov.deiconify()
        root.after(1000, tick)

    tick()
    root.mainloop()


if __name__ == "__main__":
    main()
"""FPS-Overlay ohne Hook: eigenes Fenster ueber dem Spiel, misst das Fenster im Vordergrund.
Beenden: Strg+Umschalt+F10. Braucht PresentMon.exe (liegt in der .exe oder neben dem Skript)."""
import collections, ctypes, os, subprocess, sys, threading, time
import psutil

NOWIN = 0x08000000  # kein Konsolenfenster fuer Unterprozesse
frames = collections.deque()  # (Zeit, Prozessname) pro Frame der letzten Sekunde
pm = None


def app_of(line):
    """Prozessname aus einer PresentMon-CSV-Zeile; None bei Kopf- und Leerzeilen."""
    name = line.split(",", 1)[0].strip()
    return None if not name or name == "Application" else name


def fps_reader():
    global pm
    exe = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "PresentMon.exe")
    pm = subprocess.Popen([exe, "--output_stdout", "--stop_existing_session", "--no_console_stats"],
                          stdout=subprocess.PIPE, text=True, creationflags=NOWIN)
    for line in pm.stdout:
        name = app_of(line)
        if name:
            frames.append((time.time(), name.lower()))


def foreground_app():
    u = ctypes.windll.user32
    pid = ctypes.c_ulong()
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    try:
        return psutil.Process(pid.value).name().lower()
    except Exception:
        return ""


def gpu():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
            text=True, creationflags=NOWIN)
        use, temp = out.splitlines()[0].split(",")
        return f"{use.strip()}% · {temp.strip()}°C"
    except Exception:  # shortcut: nur NVIDIA, AMD/Intel zeigen "?"
        return "?"


cpu_temp = "--"  # Windows gibt die CPU-Temperatur nur ueber LibreHardwareMonitor/HWiNFO her


def temp_reader():
    """Liest die CPU-Temperatur aus LibreHardwareMonitor (muss laufen), sonst bleibt '--'."""
    global cpu_temp
    cmd = ("Get-CimInstance -Namespace root/LibreHardwareMonitor -ClassName Sensor -ErrorAction Stop | "
           "Where-Object {$_.SensorType -eq 'Temperature' -and $_.Name -match 'CPU Package|Core \\(Tctl|Core Average|CPU Total'} | "
           "Select-Object -First 1 -ExpandProperty Value")
    while True:
        try:
            v = subprocess.check_output(["powershell", "-NoProfile", "-Command", cmd], text=True,
                                        stderr=subprocess.DEVNULL, creationflags=NOWIN, timeout=10).strip()
            cpu_temp = f"{float(v):.0f}°C"
        except Exception:
            cpu_temp = "--"
        time.sleep(3)


def main():
    import tkinter as tk
    threading.Thread(target=fps_reader, daemon=True).start()
    threading.Thread(target=temp_reader, daemon=True).start()
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-alpha", 0.82)  # Glas-Karte: halbdurchsichtig
    BG, GREY, WHITE, BLUE = "#0c1018", "#b7c2d0", "#ffffff", "#5ad6ff"
    root.configure(bg=BG, highlightbackground="#3a4250", highlightthickness=1)
    root.geometry("+16+16")
    names = ("FPS", "GPU", "CPU", "RAM")
    vals = {}
    for i, n in enumerate(names):
        tk.Label(root, text=n, font=("Segoe UI", 10), fg=GREY, bg=BG, anchor="w").grid(row=i, column=0, sticky="w", padx=(14, 18), pady=(10 if i == 0 else 2, 10 if i == 3 else 2))
        vals[n] = tk.Label(root, font=("Consolas", 11, "bold"), fg=BLUE if n == "FPS" else WHITE, bg=BG, anchor="e")
        vals[n].grid(row=i, column=1, sticky="e", padx=(0, 14), pady=(10 if i == 0 else 2, 10 if i == 3 else 2))
    root.update()
    u = ctypes.windll.user32
    hwnd = u.GetParent(root.winfo_id())
    u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x80000 | 0x20)  # Mausklicks gehen durch

    def quit_check():
        if all(u.GetAsyncKeyState(k) & 0x8000 for k in (0x11, 0x10, 0x79)):  # Strg+Umschalt+F10
            if pm:
                pm.terminate()
            root.destroy()
        else:
            root.after(100, quit_check)

    def tick():
        now, game = time.time(), foreground_app()
        while frames and now - frames[0][0] > 1:
            frames.popleft()
        fps = sum(1 for _, n in list(frames) if n == game)
        vals["FPS"].config(text=str(fps))
        vals["GPU"].config(text=gpu())
        vals["CPU"].config(text=f"{psutil.cpu_percent():.0f}% · {cpu_temp}")
        vals["RAM"].config(text=f"{psutil.virtual_memory().used / 2**30:.1f} GB")
        root.after(1000, tick)

    tick()
    quit_check()
    root.mainloop()


if __name__ == "__main__":
    main()
