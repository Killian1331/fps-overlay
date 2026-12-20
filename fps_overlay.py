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
