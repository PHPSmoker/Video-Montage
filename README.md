# 🎬 Video Montage Studio (FFmpeg) — EN / PL

Local web app built with **Python (FastAPI)** and **FFmpeg** for batch-merging trimmed video clips into one compilation with smooth `xfade` transitions and a single continuous background music track.

- **Zero manual FFmpeg setup** — automatically uses your local FFmpeg if installed, or downloads static `ffmpeg` + `ffprobe` automatically on first run (`static-ffmpeg`).
- **Built-in `PL | EN` language switcher** in the top bar (auto-detects browser language and remembers your choice).

---

## 🇬🇧 Quick Start (English)

### Requirements
- **Python 3.10+** (nothing else — dependencies and FFmpeg are installed automatically on first launch!)

### Option 1: Download ZIP (Windows)
1. Click **Code → Download ZIP** on GitHub and extract the folder.
2. Double-click **`start.bat`**.
3. Wait a few seconds for automatic first-time setup — your browser will open automatically at `http://127.0.0.1:8765`.

### Option 2: Git Clone (Windows / macOS / Linux)
```bash
git clone https://github.com/PHPSmoker/Video-Montage.git
cd Video-Montage
```
- **Windows:** double-click `start.bat` (or run `start.bat` in terminal)
- **macOS / Linux:**
  ```bash
  chmod +x start.sh
  ./start.sh
  ```

### Features
- **Batch clip import**: Drag & drop dozens of video files at once, or load an entire local folder from disk without copying files.
- **Timeline & preview**: Auto-generated thumbnails, in-browser video preview modal, drag & drop reordering, A–Z / duration sorting, and random shuffle.
- **30+ FFmpeg `xfade` transitions**: Includes a *Random smooth transitions* mode, adjustable transition duration, global video fade-in/out, and optional per-cut transition overrides.
- **One continuous background music track**: Upload MP3/WAV/M4A/FLAC/OGG with audio preview, auto-looping for longer compilations, custom start time (seconds), fade-in/fade-out, and separate volume sliders for music and original clip audio (with one-click mute).
- **Mixed aspect ratios**: `16:9` (1080p/720p), `9:16` (Reels/Shorts/TikTok), `1:1`, or `Match first clip`, with *Blurred BG*, *Fill (Crop)*, and *Black bars* fit modes.
- **Large batch safe**: Automatically merges in intermediate batches when compiling > 12 clips to keep RAM usage low, applying one continuous soundtrack on the final pass.

---

## 🇵🇱 Szybki start (Polski)

### Wymagania
- Wystarczy **Python 3.10+** — pozostałe pakiety oraz **FFmpeg / FFprobe** zainstalują się automatycznie przy pierwszym uruchomieniu.

### Uruchomienie (Windows)
1. Pobierz repozytorium (**Code → Download ZIP**) i rozpakuj albo sklonuj przez `git clone https://github.com/PHPSmoker/Video-Montage.git`.
2. Kliknij dwukrotnie **`start.bat`**.
3. Przy pierwszym uruchomieniu skrypt utworzy `.venv`, zainstaluje zależności i otworzy aplikację w przeglądarce pod adresem `http://127.0.0.1:8765`.

### Najważniejsze funkcje
- **Masowe dodawanie klipów**: Drag & Drop wielu filmów naraz **lub** błyskawiczne wczytanie całego folderu z dysku bez kopiowania.
- **Podgląd i kolejność**: miniatury, podgląd każdego klipu w oknie modalnym, zmiana kolejności metodą Drag & Drop, sortowanie A–Z / po czasie oraz losowanie kolejności.
- **Ponad 30 przejść wideo (`xfade`)**: tryb *Losowe przejścia*, regulacja czasu przejścia oraz opcja nadpisania przejścia na konkretnym cięciu.
- **Jeden długi podkład muzyczny**: ciągła ścieżka przez całą kompilację z automatycznym zapętleniem, wyborem sekundy startu, fade-in/out oraz osobną głośnością podkładu i oryginalnego audio klipów.
- **Formaty `16:9`, `9:16`, `1:1` i `Auto`** z dopasowaniem *Rozmyte tło (Blur)*, *Wypełnij (Crop)* oraz *Czarne pasy*.
- **Przełącznik języka `PL | EN`** w prawym górnym rogu.

---

## License
[MIT](LICENSE)
