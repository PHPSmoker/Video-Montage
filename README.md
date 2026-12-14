# 🎬 Video Montage Studio (FFmpeg) — EN / PL

Local web app built with **Python (FastAPI)** and **FFmpeg** for batch-merging trimmed video clips into one compilation with **30+ `xfade` & Organic Optical transitions**, **ActionLock Smart Follow Framing**, **RhythmDNA beat & drop sync**, **Impact FX & SFX**, **AI Kinetic Song Lyrics**, **Living Edit Recipe (`.ecmix`)** projects, hardware GPU encoding, and a single continuous background music track.

- **Zero manual FFmpeg setup** — automatically uses your local FFmpeg if installed, or downloads static `ffmpeg` + `ffprobe` automatically on first run (`static-ffmpeg`).
- **Built-in `PL | EN` language switcher** in the top bar (auto-detects browser language and remembers your choice).

---

## 🇬🇧 Quick Start (English)

### Requirements
- **None!** On Windows, macOS, and Linux, `start.bat` / `start.sh` automatically downloads a local portable **Python 3.12** (if you don't have Python installed), installs dependencies, and fetches **FFmpeg + FFprobe** automatically on first launch — without admin rights or modifying your system.

### Option 1: Download ZIP (Windows — zero setup)
1. Click **Code → Download ZIP** on GitHub and extract the folder.
2. Double-click **`start.bat`**.
3. Wait a moment for automatic first-time setup — your browser will open automatically at `http://127.0.0.1:8775`.

### Option 2: Git Clone (Windows / macOS / Linux)
```bash
git clone https://github.com/PHPSmoker/Video-Montage.git
cd Video-Montage
```
- **Windows:** double-click `start.bat` (or run `python run.py` if you already have Python)
- **macOS / Linux:** run `./start.sh` (or `python3 run.py`)

### Features
- **ActionLock Framing — Smart Follow 9:16 / 1:1 (New in v2.0.0)**: Zero-model, 100% local CV-DSP smart reframing engine (`framing_engine.py`, pure NumPy + FFmpeg) that tracks action and motion across widescreen clips with HUD suppression, optional Impact FX / action-peak anchors, critically damped spring smoothing (gimbal-like motion), and disk content-hash caching.
- **RhythmDNA — Music Beat, BPM & Drop Sync (New in v2.0.0)**: 100% local 3-band spectral-flux DSP engine (`music_dsp.py`) that detects BPM, beat grid, strong accents, vocal zones, and energy drops — with automatic **Beat Sync** clip-tail trimming and suggested `music_start` drop alignment.
- **Organic Optical Cuts + Transition Whoosh SFX (New in v2.0.0)**: Three custom optical FFmpeg `xfade` transitions (*Luma Dissolve*, *Shutter Breath*, *Inertia Whip*) alongside 30+ classic `xfade` transitions, optional synthesized transition whoosh SFX, per-cut overrides, and random smooth mode.
- **Smart Audio Breath & Loudness Polish (New in v2.0.0)**: Automatic music ducking around clip audio peaks and per-clip loudness normalization, alongside separate volume sliders for music, original audio, and SFX.
- **Living Edit Recipe (`.ecmix`) & Autosave (New in v2.0.0)**: Save and reopen complete montage projects (clips, order, per-cut transitions, Impact FX, music, framing, and lyrics cues) via native OS file dialogs, with automatic background session autosave.
- **EventCut Studio Handoff & Auto-FX Peaks (New in v2.0.0)**: One-click import of recently exported clips from **EventCut Studio** together with their detected **Action DNA** peaks, plus **Auto-FX in peaks** to automatically place Impact FX on key action moments without overwriting manual edits.
- **Hardware GPU Encoding (New in v2.0.0)**: Auto-detects **NVIDIA NVENC**, **AMD AMF**, and **Intel QSV** (with safe CPU fallback) for fast compilation rendering and displays the active encoder directly in the top bar.
- **Kinetic Song Lyrics & AI Auto-Sync (Upgraded in v2.0.0)**: Automatically transcribe and word-sync vocals from your background music track locally via `faster-whisper` (now with **CUDA GPU acceleration**, automatic `large-v3-turbo` on GPU / `small` on CPU model selection, background async transcription jobs, hallucination filtering, and full-track content-hash caching), or paste/edit manual timestamps (`LRC`, `SRT`, or `start-end | text`). Includes **7 typography & blend styles** (*Text Cutout*, *Light Drift*, *Kinetic Bold*, *Neon Glow*, *Glass Cinema*, *Karaoke Highlight*, *Minimal Clean*), 3 screen positions, 7 accent colors, text scale, timing sync offset, and language selection (`Auto` / `EN` / `PL`).
- **Impact FX & SFX Studio**: Add frame-accurate point effects directly inside the clip preview modal (with clickable `(X, Y)` targeting on the video frame, `±1 frame` stepping, and instant single-clip FX preview): *Combo Super Impact*, *Anamorphic Lens Flare*, *Punch Zoom + Camera Shake*, *Shockwave Ring + RGB Split*, *RGB Chromatic Glitch*, and *Micro Slow-Mo / Hitstop* — paired with built-in synthesized stereo SFX and a dedicated SFX volume slider.
- **Zero-Copy Batch Import & Refreshed Timeline UI**: Select multiple video files or entire local folders via native OS dialogs without copying files (Drag & Drop also supported), with auto-generated thumbnails, preview modal, drag & drop reordering, A–Z / duration sorting, random shuffle, and automatic workspace cache cleanup.
- **Mixed Aspect Ratios & Large Batch Safe**: `16:9` (1080p/720p), `9:16` (Reels/Shorts/TikTok), `1:1`, or `Match first clip`, with *ActionLock Smart Follow*, *Blurred BG*, *Fill (Crop)*, and *Black bars* fit modes. Automatically renders in intermediate batches when compiling > 12 clips to keep RAM usage low.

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

Yes. Choose your target output format (`16:9`, `9:16`, `1:1`, or `Auto`) and pick a fit mode: **ActionLock Smart Follow** (tracks motion & action automatically with smooth gimbal-like panning), **Blurred BG** (fills the sides with a blurred version of the clip), **Fill (Crop)**, or **Black bars**.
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
3. Przy pierwszym uruchomieniu skrypt pobierze wszystko automatycznie i otworzy aplikację w przeglądarce pod adresem `http://127.0.0.1:8775`.

### Najważniejsze funkcje
- **ActionLock Framing — inteligentne śledzenie akcji 9:16 / 1:1 (Nowość w v2.0.0)**: W 100% lokalny, bezmodelowy silnik CV-DSP (`framing_engine.py`, czysty NumPy + FFmpeg) z tłumieniem statycznego HUD-u, kotwicami ze szczytów akcji / Impact FX, płynnym wygładzaniem jak na gimbalu i cache'owaniem na dysku.
- **RhythmDNA — analiza BPM, bitów i dropów muzyki (Nowość w v2.0.0)**: Lokalny 3-pasmowy silnik DSP (`music_dsp.py`) wykrywający tempo, siatkę bitów, mocne akcenty, strefy wokalu i dropy — z automatycznym **Beat Sync** (przycinanie końcówek klipów do bitu) i podpowiedzią startu utworu pod kulminację.
- **Autorskie przejścia optyczne (Organic Optical Cuts) + Whoosh SFX (Nowość w v2.0.0)**: 3 autorskie przejścia optyczne (*Luma Dissolve*, *Shutter Breath*, *Inertia Whip*) obok 30+ klasycznych przejść `xfade`, opcjonalny dźwięk przejścia *Whoosh*, tryb *Losowe przejścia* oraz nadpisywanie przejść na konkretnym cięciu.
- **Smart Audio Breath i wyrównywanie głośności (Nowość w v2.0.0)**: Inteligentne ściszanie muzyki pod momentami akcji/mowy w klipach (*ducking*) oraz normalizacja głośności klipów.
- **Projekty Living Edit Recipe (`.ecmix`) i auto-zapis (Nowość w v2.0.0)**: Zapisywanie i ponowne otwieranie całych projektów montażowych (klipy, kolejność, przejścia, Impact FX, muzyka, kadrowanie i napisy) przez natywne okna systemowe oraz automatyczny zapis sesji w tle.
- **Handoff z EventCut Studio + Auto-FX w szczytach akcji (Nowość w v2.0.0)**: Wczytywanie 1 kliknięciem świeżo przyciętych klipów z **EventCut Studio** wraz z wykrytymi momentami akcji (**Action DNA**) oraz przycisk **Auto-FX w szczytach** automatycznie nakładający Impact FX na kluczowe piki.
- **Sprzętowe kodowanie GPU (Nowość w v2.0.0)**: Automatyczne wykrywanie **NVIDIA NVENC**, **AMD AMF** i **Intel QSV** (z bezpiecznym fallbackiem na CPU) oraz podgląd aktywnego enkodera na pasku aplikacji.
- **Kinetyczne napisy piosenki / Kinetic Lyrics (Ulepszone w v2.0.0)**: Lokalne rozpoznawanie i synchronizacja słów przez `faster-whisper` (teraz z **akceleracją CUDA GPU**, automatycznym wyborem `large-v3-turbo` na GPU / `small` na CPU, zadaniami w tle, filtrem halucynacji i cache całego utworu) lub ręczne `LRC`/`SRT`/`start-end | tekst` w **7 stylach napisów** (*Text Cutout*, *Light Drift*, *Kinetic Bold*, *Neon Glow*, *Glass Cinema*, *Karaoke Highlight*, *Minimal Clean*).
- **Efekty uderzenia Impact FX & SFX**: Dodawanie efektów punktowych w podglądzie klipu z dokładnością co do 1 klatki, klikalnym celownikiem `(X, Y)` i szybkim podglądem pojedynczego klipu (*Combo*, *Lens Flare*, *Punch Zoom + Shake*, *Shockwave + RGB Split*, *RGB Glitch*, *Micro Slow-Mo / Hitstop*) wraz z syntezowanymi dźwiękami SFX i osobnym suwakiem głośności.
- **Masowy import zero-copy i odświeżony interfejs**: Natywne okna wyboru plików i folderów z dysku bez kopiowania, Drag & Drop, miniatury, zmiana kolejności, sortowanie A–Z / po czasie, losowanie oraz automatyczne czyszczenie cache roboczego.
- **Formaty `16:9`, `9:16`, `1:1` i `Auto`** z dopasowaniem *ActionLock Smart Follow*, *Rozmyte tło (Blur)*, *Wypełnij (Crop)* oraz *Czarne pasy*, + automatyczny batching powyżej 12 klipów i przełącznik `PL | EN`.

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

Tak. Wybierz docelowy format (`16:9`, `9:16`, `1:1` lub `Auto`) oraz tryb dopasowania: **ActionLock Smart Follow** (inteligentnie śledzi akcję z płynnym ruchem kamery), **Rozmyte tło**, **Wypełnij (Crop)** albo **Czarne pasy**.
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
- ✂️ **[EventCut Studio (`Video-Trimmer`)](https://github.com/PHPSmoker/Video-Trimmer)** — lossless, Smart Cut & GPU-accelerated batch video trimmer with 1-click handoff straight into Video Montage Studio.
- 🎞️ **[Video Montage Studio (`Video-Montage`)](https://github.com/PHPSmoker/Video-Montage)** *(this repo)* — compilation builder with **ActionLock Smart Framing**, **RhythmDNA beat sync**, **Organic Optical Cuts**, `.ecmix` project recipes, **Impact FX & SFX**, **AI Kinetic Song Lyrics**, GPU encoding, and continuous background music.
- 🤖 **[AI Video Director MCP (`Video-Director-MCP`)](https://github.com/PHPSmoker/Video-Director-MCP)** — local MCP server, AI Director skill & Social Media Trends specialist that connects both apps so an AI agent can detect highlights, inspect storyboards, trim clips, and render finished edits automatically.

---

## License
[MIT](LICENSE)
