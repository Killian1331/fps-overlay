# FPS-Overlay

Kleines Overlay für Windows: zeigt FPS, GPU, CPU und RAM (mit Temperaturen) als Glas-Karte oben links über dem Spiel. Kein Hook, deshalb geht es auch mit Anti-Cheat (EAC).

## Benutzen
1. `FPS-Overlay.exe` unter *Releases* herunterladen.
2. Doppelklick, die Windows-Rückfrage (Administrator) bestätigen.
3. Spiel im **Vollbild-Fenster** (Borderless) starten. Im exklusiven Vollbild ist das Overlay verdeckt.
4. Beenden: **Strg + Umschalt + F10**.

Es misst immer das Programm im Vordergrund.

## Grenzen
- CPU-Temperatur nur, wenn [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) im Hintergrund läuft (als Administrator). Sonst steht `--`.
- GPU-Werte nur mit NVIDIA-Karte (`nvidia-smi`). Bei AMD/Intel steht `GPU ?`, FPS, CPU und RAM gehen trotzdem.
- Windows kann beim ersten Start warnen, weil die Datei nicht signiert ist. "Weitere Informationen" → "Trotzdem ausführen".
- Enthält PresentMon (Intel, MIT-Lizenz) zum Messen der FPS.
