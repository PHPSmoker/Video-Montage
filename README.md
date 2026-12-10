# 🎬 Video Montage Studio (FFmpeg) — EN / PL

Local web app built with **Python (FastAPI)** and **FFmpeg** for batch-merging trimmed video clips into one compilation with smooth `xfade` transitions, **Impact FX & SFX**, **AI Kinetic Song Lyrics**, and a single continuous background music track.

- **Zero manual FFmpeg setup** — automatically uses your local FFmpeg if installed, or downloads static `ffmpeg` + `ffprobe` automatically on first run (`static-ffmpeg`).
- **Built-in `PL | EN` language switcher** in the top bar (auto-detects browser language and remembers your choice).

---

## 🇬🇧 Quick Start (English)

### Requirements
- **None!** On Windows, macOS, and Linux, `start.bat` / `start.sh` automatically downloads a local portable **Python 3.12** (if you don't have Python installed), installs dependencies, and fetches **FFmpeg + FFprobe** automatically on first launch — without admin rights or modifying your system.

### Option 1: Download ZIP (Windows — zero setup)
1. Click **Code → Download ZIP** on GitHub and extract the folder.
2. Double-click **`start.bat`**.
3. Wait a moment for automatic first-time setup — your browser will open automatically at `http://127.0.0.1:8765`.

### Option 2: Git Clone (Windows / macOS / Linux)
```bash
git clone https://github.com/PHPSmoker/Video-Montage.git
cd Video-Montage
```
- **Windows:** double-click `start.bat` (or run `python run.py` if you already have Python)
- **macOS / Linux:** run `./start.sh` (or `python3 run.py`)

### Features
- **Batch clip import**: Drag & drop dozens of video files at once, or load an entire local folder from disk without copying files.
- **Timeline & preview**: Auto-generated thumbnails, in-browser video preview modal, drag & drop reordering, A–Z / duration sorting, and random shuffle.
- **30+ FFmpeg `xfade` transitions**: Includes a *Random smooth transitions* mode, adjustable transition duration, global video fade-in/out, and optional per-cut transition overrides.
- **Kinetic Song Lyrics & AI Auto-Sync (New in v1.2.0)**: Automatically transcribe and word-sync vocals from your background music track locally via `faster-whisper` (with disk caching), or paste/edit manual timestamps (`LRC`, `SRT`, or `start-end | text`) before rendering. Includes **7 typography & blend styles** (*Text Cutout* with dark moody BG + natural vivid clip inside giant drifting letters, *Light Drift* Screen-blend glow, *Kinetic Bold*, *Neon Glow*, *Glass Cinema*, *Karaoke Highlight*, and *Minimal Clean*), 3 screen positions, 7 accent colors, text scale, timing sync offset, and language selection (`Auto` / `EN` / `PL`).
- **Impact FX & SFX Studio (v1.1.0)**: Add frame-accurate point effects directly inside the clip preview modal (with clickable `(X, Y)` targeting on the video frame, `±1 frame` stepping, and instant single-clip FX preview): *Combo Super Impact*, *Anamorphic Lens Flare*, *Punch Zoom + Camera Shake*, *Shockwave Ring + RGB Split*, *RGB Chromatic Glitch*, and *Micro Slow-Mo / Hitstop* — paired with built-in synthesized stereo SFX (*Whoosh → Bass Boom*, *Bass Boom*, *Impact Punch*, *Neon Energy Burst*, *Slow-Mo Bass Dive*) and a dedicated SFX volume slider.
- **One continuous background music track**: Upload MP3/WAV/M4A/FLAC/OGG with audio preview, auto-looping for longer compilations, custom start time (seconds), fade-in/fade-out, and separate volume sliders for music and original clip audio (with one-click mute).
- **Mixed aspect ratios**: `16:9` (1080p/720p), `9:16` (Reels/Shorts/TikTok), `1:1`, or `Match first clip`, with *Blurred BG*, *Fill (Crop)*, and *Black bars* fit modes.
- **Large batch safe**: Automatically merges in intermediate batches when compiling > 12 clips to keep RAM usage low, applying one continuous soundtrack on the final pass.

### FAQ (English)

<details>
<summary><strong>Windows shows "Unknown publisher" / SmartScreen warning when opening <code>start.bat</code></strong></summary>

This is normal for any unsigned `.bat` script downloaded in a `.zip` file from GitHub (Windows tags browser downloads with *Mark of the Web*). You have three safe options:
1. Click **Run** (or **More info → Run anyway**).
2. Before extracting the `.zip`, right-click it → **Properties** → check **Unblock** → **OK**, then extract.
3. Run via Python instead: `python run.py` (or download via `git clone`), which avoids the `.bat` prompt completely.

All source code is plain-text Python/HTML/JS in this repository so you can inspect everything before running.
</details>

<details>
<summary><strong>Do I need Python or FFmpeg installed on my computer?</strong></summary>

No! If Python 3.10+ is missing, `start.bat` / `start.sh` automatically downloads a lightweight portable Python 3.12 into a local `.tools/` folder (no admin rights needed). Likewise, if FFmpeg is not found in `PATH` or `bin/`, `static-ffmpeg` downloads `ffmpeg` and `ffprobe` automatically on first run.
</details>

<details>
<summary><strong>Does "Load folder from disk" copy or delete my original video files?</strong></summary>

No. Folder import only reads your clips directly from disk without copying them. Clicking remove (`✕`) or **Clear** only removes clips from the montage timeline — your original source files are never modified or deleted.
</details>

<details>
<summary><strong>Can I combine vertical (9:16) and horizontal (16:9) clips in one compilation?</strong></summary>

Yes. Choose your target output format (`16:9`, `9:16`, `1:1`, or `Auto`) and pick a fit mode: **Blurred BG** (fills the sides with a blurred version of the clip), **Fill (Crop)**, or **Black bars**.
</details>

<details>
<summary><strong>What if I merge 30, 50, or 100 clips at once?</strong></summary>

When compiling more than 12 clips, the engine automatically renders them in intermediate batches and joins them in a final pass with your single continuous music track, keeping memory usage low and avoiding FFmpeg command limits.
</details>

<details>
<summary><strong>How does automatic song lyrics sync work? Does it need an API key?</strong></summary>

No API key or cloud account is required! Word-level vocal transcription runs 100% locally using `faster-whisper` (the small Whisper model is downloaded automatically on first use and cached locally, along with transcription results per track segment). You can also click **✨ Detect lyrics from music** to preview and tweak words/timestamps before rendering, or paste your own `LRC` / `SRT` / `start-end | text` cues directly.
</details>

<details>
<summary><strong>Where are finished videos saved?</strong></summary>

All rendered compilations are saved in the `output/` folder inside the project directory. You can also preview and download them directly in the browser, or click **📁 Output folder** in the top bar.
</details>

---

## 🇵🇱 Szybki start (Polski)

### Wymagania
- **Brak wymagań!** Nie musisz mieć zainstalowanego ani Pythona, ani FFmpeg. Przy pierwszym uruchomieniu `start.bat` (Windows) lub `start.sh` (macOS/Linux) automatycznie pobierze przenośnego **Pythona 3.12** do lokalnego folderu `.tools/` (bez uprawnień administratora), zainstaluje pakiety oraz pobierze **FFmpeg + FFprobe**.

### Uruchomienie (Windows)
1. Pobierz repozytorium (**Code → Download ZIP**) i rozpakuj albo sklonuj przez `git clone https://github.com/PHPSmoker/Video-Montage.git`.
2. Kliknij dwukrotnie **`start.bat`**.
3. Przy pierwszym uruchomieniu skrypt pobierze wszystko automatycznie i otworzy aplikację w przeglądarce pod adresem `http://127.0.0.1:8765`.

### Najważniejsze funkcje
- **Masowe dodawanie klipów**: Drag & Drop wielu filmów naraz **lub** błyskawiczne wczytanie całego folderu z dysku bez kopiowania.
- **Podgląd i kolejność**: miniatury, podgląd każdego klipu w oknie modalnym, zmiana kolejności metodą Drag & Drop, sortowanie A–Z / po czasie oraz losowanie kolejności.
- **Ponad 30 przejść wideo (`xfade`)**: tryb *Losowe przejścia*, regulacja czasu przejścia oraz opcja nadpisania przejścia na konkretnym cięciu.
- **Kinetyczne napisy piosenki / Kinetic Lyrics (Nowość w v1.2.0)**: automatyczne, lokalne rozpoznawanie i synchronizacja słów z podkładu muzycznego przez `faster-whisper` (z cache'owaniem wyników) **lub** ręczne wklejenie/edycja timestampów (`LRC`, `SRT` lub `start-end | tekst`) przed renderem. Do wyboru **7 stylów napisów** (*Text Cutout* — ciemny kadr i naturalny kolor klipu w wielkich przesuwających się literach, *Light Drift* z trybem Screen, *Kinetic Bold*, *Neon Glow*, *Glass Cinema*, *Karaoke Highlight*, *Minimal Clean*), 3 pozycje na ekranie, 7 kolorów akcentu, rozmiar tekstu, przesunięcie synchronizacji (offset) i wybór języka (`Auto` / `EN` / `PL`).
- **Efekty uderzenia Impact FX & SFX (v1.1.0)**: dodawanie efektów punktowych w podglądzie klipu z dokładnością co do 1 klatki, klikalnym celownikiem `(X, Y)` bezpośrednio na kadrze oraz szybkim podglądem pojedynczego klipu z efektami: *Combo (Rozbłysk + Punch + Fala)*, *Rozbłysk / Lens Flare*, *Punch Zoom + Camera Shake*, *Fala uderzeniowa + RGB Split*, *RGB Split / Glitch* oraz *Micro Slow-Mo / Hitstop* — wraz z wbudowanymi dźwiękami SFX (*Whoosh → Bass Boom*, *Bass Boom*, *Impact Punch*, *Neon Energy Burst*, *Slow-Mo Bass Dive*) i osobnym suwakiem głośności SFX.
- **Jeden długi podkład muzyczny**: ciągła ścieżka przez całą kompilację z automatycznym zapętleniem, wyborem sekundy startu, fade-in/out oraz osobną głośnością podkładu i oryginalnego audio klipów.
- **Formaty `16:9`, `9:16`, `1:1` i `Auto`** z dopasowaniem *Rozmyte tło (Blur)*, *Wypełnij (Crop)* oraz *Czarne pasy*.
- **Przełącznik języka `PL | EN`** w prawym górnym rogu.

### FAQ (Polski)

<details>
<summary><strong>Windows pokazuje komunikat „Nie można zweryfikować wydawcy” / SmartScreen przy <code>start.bat</code></strong></summary>

To standardowe zabezpieczenie systemu Windows dla każdego niepodpisanego pliku `.bat` pobranego z przeglądarki w archiwum `.zip`. Masz trzy bezpieczne rozwiązania:
1. Kliknij **Uruchom** (lub **Więcej informacji → Uruchom mimo to**).
2. Przed rozpakowaniem pliku `.zip` kliknij go prawym przyciskiem → **Właściwości** → zaznacz **Odblokuj** → **OK** i dopiero rozpakuj.
3. Uruchom aplikację poleceniem `python run.py` w terminalu (albo pobierz repozytorium przez `git clone`) — wtedy komunikat w ogóle się nie pojawia.

Cały kod projektu jest jawny w tym repozytorium i możesz go przejrzeć przed uruchomieniem.
</details>

<details>
<summary><strong>Czy muszę mieć zainstalowanego Pythona albo FFmpeg?</strong></summary>

Nie! Jeśli nie masz Pythona 3.10+, skrypt `start.bat` / `start.sh` automatycznie pobierze lekką, przenośną wersję Pythona 3.12 do lokalnego folderu `.tools/` (bez uprawnień administratora i bez zaśmiecania systemu). Tak samo, jeśli brakuje FFmpeg w `PATH` lub `bin/`, aplikacja pobierze `ffmpeg` i `ffprobe` automatycznie przez `static-ffmpeg`.
</details>

<details>
<summary><strong>Czy wczytanie folderu z dysku kopiuje albo usuwa moje oryginalne filmy?</strong></summary>

Nie. Import z folderu tylko odczytuje pliki bez ich kopiowania. Kliknięcie `✕` lub **Wyczyść** usuwa klip wyłącznie z listy montażu — oryginalne pliki na dysku pozostają nietknięte.
</details>

<details>
<summary><strong>Czy mogę łączyć w jednym filmie klipy pionowe (9:16) i poziome (16:9)?</strong></summary>

Tak. Wybierz docelowy format (`16:9`, `9:16`, `1:1` lub `Auto`) oraz tryb dopasowania: **Rozmyte tło**, **Wypełnij (Crop)** albo **Czarne pasy**.
</details>

<details>
<summary><strong>Co jeśli wrzucę naraz 30, 50 albo 100 przyciętych klipów?</strong></summary>

Powyżej 12 klipów silnik automatycznie łączy materiał etapami (batching), dzięki czemu FFmpeg nie przepełnia pamięci RAM, a podkład muzyczny nakładany jest jako jedna ciągła ścieżka w przebiegu finalnym.
</details>

<details>
<summary><strong>Jak działa automatyczne wykrywanie tekstu piosenki? Czy wymaga klucza API?</strong></summary>

Nie wymaga żadnego klucza API ani płatnego konta! Transkrypcja wokalu z dokładnością do słowa działa w 100% lokalnie przez `faster-whisper` (przy pierwszym użyciu model Whisper pobiera się automatycznie, a wyniki dla danego fragmentu utworu są zapamiętywane w lokalnym cache). Możesz też kliknąć **✨ Wykryj słowa z muzyki**, poprawić wykryty tekst przed renderem albo wkleić własne napisy w formacie `LRC`, `SRT` lub `start-end | tekst`.
</details>

<details>
<summary><strong>Gdzie zapisują się gotowe kompilacje?</strong></summary>

W folderze `output/` w katalogu projektu. Gotowy film możesz też od razu obejrzeć w przeglądarce, pobrać przyciskiem **⬇ Pobierz MP4** lub otworzyć folder przyciskiem **📁 Folder output**.
</details>

---

## 🧩 Related Projects / Ekosystem AI Video Studio

**Video Montage Studio (`Video-Montage`)** works standalone and also powers the local AI video editing ecosystem:
- ✂️ **[EventCut Studio (`Video-Trimmer`)](https://github.com/PHPSmoker/Video-Trimmer)** — lossless & frame-exact batch video trimmer (great for prepping clips before montage).
- 🎞️ **[Video Montage Studio (`Video-Montage`)](https://github.com/PHPSmoker/Video-Montage)** *(this repo)* — compilation builder with 30+ `xfade` transitions, **Impact FX & SFX**, **AI Kinetic Song Lyrics**, and continuous background music.
- 🤖 **[AI Video Director MCP (`Video-Director-MCP`)](https://github.com/PHPSmoker/Video-Director-MCP)** — local MCP server & AI Director skill that connects both apps so an AI agent can watch storyboards, detect highlights, trim clips, and render finished edits automatically.

---

## License
[MIT](LICENSE)
