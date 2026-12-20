# FPS-Overlay

Windows-App mit Einstellungsfenster. Zeigt FPS, GPU, CPU und RAM (mit Temperaturen) als Glas-Karte **nur in Spielen**, nicht auf dem Desktop. Kein Hook, deshalb geht es auch mit Anti-Cheat (EAC).

## Benutzen
1. `FPS-Overlay.exe` unter *Releases* herunterladen.
2. Doppelklick, die Windows-Rückfrage (Administrator) bestätigen. Das Einstellungsfenster öffnet sich.
3. Einstellen: was angezeigt wird, welche Ecke, Abstand, Größe, Deckkraft. Mit **Vorschau** siehst du die Karte sofort auf dem Desktop.
4. Spiel im **Vollbild-Fenster** (Borderless) starten. Im exklusiven Vollbild ist das Overlay verdeckt.
5. Beenden: Einstellungsfenster schließen. Minimieren lässt das Overlay im Hintergrund laufen.

Die Einstellungen werden in %APPDATA%\FPS-Overlay\settings.json gespeichert.

## Grenzen
- Das Overlay erscheint, wenn das Programm im Vordergrund Bilder ausgibt. Browser, Explorer, Discord, Steam u. a. sind ausgenommen. Der Schalter "Nur in Spielen anzeigen" kann aus.
- CPU-Temperatur nur, wenn [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) im Hintergrund läuft (als Administrator). Sonst steht -- .
- GPU-Werte nur mit NVIDIA-Karte (nvidia-smi). Bei AMD/Intel steht ?, FPS, CPU und RAM gehen trotzdem.
- Es gibt nur den Hauptbildschirm.
- Windows kann beim ersten Start warnen, weil die Datei nicht signiert ist. "Weitere Informationen" → "Trotzdem ausführen".
- Enthält PresentMon (Intel, MIT-Lizenz) zum Messen der FPS.
