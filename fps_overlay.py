"""FPS-Overlay: Einstellungs-App + Overlay, das nur in Spielen erscheint. Kein Hook, geht auch mit Anti-Cheat.
Braucht PresentMon.exe (liegt in der .exe oder neben dem Skript). Einstellungen: %APPDATA%\\FPS-Overlay\\settings.json"""
import collections, ctypes, json, os, subprocess, sys, threading, time

NOWIN = 0x08000000  # kein Konsolenfenster fuer Unterprozesse
CORNERS = ["Oben links", "Oben rechts", "Unten links", "Unten rechts"]
# Programme, die Bilder zeigen, aber keine Spiele sind (Overlay bleibt dort aus)
IGNORE = {"explorer.exe", "dwm.exe", "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe",
          "discord.exe", "spotify.exe", "steam.exe", "steamwebhelper.exe", "epicgameslauncher.exe", "claude.exe",
          "code.exe", "taskmgr.exe", "vlc.exe", "python.exe", "pythonw.exe", "fps-overlay.exe",
          "applicationframehost.exe", "searchhost.exe", "shellexperiencehost.exe"}
DEFAULTS = dict(fps=True, gpu_use=True, gpu_temp=True, cpu_use=True, cpu_temp=False, ram=True,
                only_games=True, preview=False, corner="Oben links", x=16, y=16, scale=100, alpha=82, games="")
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


k32 = ctypes.windll.kernel32
k32.OpenProcess.restype = ctypes.c_void_p
k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
k32.CloseHandle.argtypes = [ctypes.c_void_p]
k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)]


def foreground_app():
    """Programmname des Fensters im Vordergrund, klein geschrieben; '' wenn nicht lesbar."""
    u = ctypes.windll.user32
    pid = ctypes.c_ulong()
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, 0, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    buf, n = ctypes.create_unicode_buffer(520), ctypes.c_ulong(520)
    ok = k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
    k32.CloseHandle(h)
    return os.path.basename(buf.value).lower() if ok else ""


class MemStatus(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                ("avail", ctypes.c_ulonglong), ("pf_total", ctypes.c_ulonglong), ("pf_avail", ctypes.c_ulonglong),
                ("virt_total", ctypes.c_ulonglong), ("virt_avail", ctypes.c_ulonglong), ("ext", ctypes.c_ulonglong)]


def ram_gb():
    m = MemStatus()
    m.length = ctypes.sizeof(m)
    k32.GlobalMemoryStatusEx(ctypes.byref(m))
    return (m.total - m.avail) / 2**30


last_cpu = None  # (idle, kernel, user) vom letzten Aufruf


def cpu_percent():
    """CPU-Auslastung seit dem letzten Aufruf in Prozent."""
    global last_cpu
    t = [ctypes.c_ulonglong() for _ in range(3)]
    k32.GetSystemTimes(*[ctypes.byref(x) for x in t])
    cur = [x.value for x in t]
    old, last_cpu = last_cpu, cur
    if not old:
        return 0.0
    total = (cur[1] - old[1]) + (cur[2] - old[2])  # kernel enthaelt die Leerlaufzeit
    return 100 * (1 - (cur[0] - old[0]) / total) if total else 0.0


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
    ttk.Label(root, text="Nur diese Spiele (z.B. 7DaysToDie.exe, mit Komma; leer = alle)").grid(row=16, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 0))
    ttk.Entry(root, textvariable=v["games"], width=38).grid(row=17, column=0, columnspan=2, sticky="w", **pad)

    def add_game():  # laufendes Spiel = Programm mit den meisten Bildern der letzten Sekunde
        c = collections.Counter(n for _, n in list(frames) if n not in IGNORE)
        if c:
            g = c.most_common(1)[0][0]
            cur = [x.strip() for x in v["games"].get().split(",") if x.strip()]
            if g not in [x.lower() for x in cur]:
                v["games"].set(", ".join(cur + [g]))

    ttk.Button(root, text="Laufendes Spiel hinzufügen", command=add_game).grid(row=18, column=0, columnspan=2, sticky="w", **pad)
    ttk.Label(root, text="Fenster schließen beendet das Overlay.\nMinimieren lässt es im Hintergrund laufen.",
              foreground="#666").grid(row=19, column=0, columnspan=2, sticky="w", padx=12, pady=(10, 12))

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
        allowed = [g.strip().lower() for g in str(cfg["games"]).split(",") if g.strip()]
        cnt = collections.Counter(n for _, n in list(frames) if n not in IGNORE and (not allowed or n in allowed))
        if not cnt[game] and cnt:  # Spiel laeuft weiter, auch wenn z.B. Discord vorne ist
            game = cnt.most_common(1)[0][0]
        fps = sum(1 for _, n in list(frames) if n == game)
        in_game = fps > 0 and game not in IGNORE and (not allowed or game in allowed)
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
            "CPU": " · ".join(t for t, on in ((f"{cpu_percent():.0f}%", cfg["cpu_use"]), (cpu_temp, cfg["cpu_temp"])) if on),
            "RAM": f"{ram_gb():.1f} GB" if cfg["ram"] else "",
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
