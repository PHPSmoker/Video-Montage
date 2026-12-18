# 🎬 Video Montage Studio — Local Video Compilation Builder (EN / PL)

[![Platform: Windows 10/11](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?logo=windows&logoColor=white)](#-quick-start-english)
[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f)](LICENSE)
[![Release: v2.0.1](https://img.shields.io/badge/Release-v2.0.1-orange)](https://github.com/PHPSmoker/Video-Montage/releases/latest)
[![UI: EN | PL](https://img.shields.io/badge/UI-EN%20%7C%20PL-555)](#-szybki-start-polski)
[![YouTube Tutorial: EN | PL](https://img.shields.io/badge/YouTube-Tutorial%20EN%20%7C%20PL-FF0000?logo=youtube&logoColor=white)](#video-tutorial)

**Turn a folder of raw or trimmed clips into a beat-synced, ready-to-post compilation in minutes — 100% locally on Windows, with zero setup, no account, and no watermarks.**
Double-click `START.bat` to load dozens of clips straight from disk, align cuts to a music drop, auto-follow action into `9:16` Shorts/Reels, drop in Impact FX & kinetic song lyrics, and render fast on your GPU.

- **🎵 Beat-Synced Cuts & Drop Alignment:** Automatically detects your track's tempo and strongest drops so clips cut on the beat, with optional smart music ducking and clip loudness polish.
- **📱 ActionLock Smart Follow (`9:16` / `1:1`) & 30+ Transitions:** Turn horizontal gameplay or event footage into vertical Shorts/Reels/TikTok with smooth gimbal-like action tracking, plus 3 custom optical cuts (*Luma Dissolve*, *Shutter Breath*, *Inertia Whip*) and 30+ smooth `xfade` transitions.
- **💥 Impact FX, Synthesized SFX & Kinetic AI Lyrics:** Add frame-accurate lens flares, punch zooms, shockwaves, RGB glitches, or micro slow-mo right on action peaks — and auto-sync kinetic song lyrics locally in 7 typography styles (no API key).
- **⚡ GPU Rendering, Zero-Setup & Reusable Projects:** Auto-detects **NVENC / AMF / QSV** for fast exports, saves complete edits as `.ecmix` recipes, and accepts 1-click handoffs (with detected **Action DNA** peaks) straight from [EventCut Studio](https://github.com/PHPSmoker/Video-Trimmer).

<p align="center">
  <img src="docs/demo-workflow.gif" alt="Video Montage Studio workflow demo — loading clips, syncing music drop, adding Impact FX and Kinetic Lyrics, and rendering locally" width="880" />
</p>

<p align="center">
  <a href="https://github.com/PHPSmoker/Video-Montage/releases/latest"><strong>⬇️ Download Latest Release (v2.0.1)</strong></a>
  &nbsp;&nbsp;•&nbsp;&nbsp;
  <a href="#video-tutorial"><strong>▶️ Video Tutorial (EN / PL)</strong></a>
  &nbsp;&nbsp;•&nbsp;&nbsp;
  <a href="#-quick-start-english">🇬🇧 Quick Start (EN)</a>
  &nbsp;&nbsp;•&nbsp;&nbsp;
  <a href="#-szybki-start-polski">🇵🇱 Szybki start (PL)</a>
</p>

<details>
<summary><strong>📸 Full UI Screenshot & Scope / Technical Notes</strong></summary>

<p align="center">
  <img src="docs/screenshot-main.png" alt="Video Montage Studio workspace with clip sequence, music & RhythmDNA drop sync, Kinetic Lyrics, Impact FX, and format settings" width="880" />
</p>

- **OS & First Run:** Full 1-click support on **Windows 10 / 11** via `START.bat` (auto-fetches portable Python 3.12 into `.tools/` if missing and portable FFmpeg ~80 MB into `bin/`, or reuses FFmpeg from a sibling EventCut Studio folder; `static-ffmpeg` is a fallback when launching directly via `run.py`). Opens in a clean standalone app window (`Edge / Chrome --app=`, browser fallback) on default port `8775` (automatically picking a free port `8775+` if occupied). **macOS / Linux** are supported *experimentally / cross-platform* via `./start.sh` (which launches `run.py`).
- **GPU Video Encoding vs. Optional CUDA Lyrics:** Hardware video rendering (**NVIDIA NVENC / AMD AMF / Intel QSV**, with automatic CPU fallback) works immediately with no extra downloads. On NVIDIA GPUs, `START.bat` also asks whether to install the optional CUDA runtime (~1.2 GB, one-time) to accelerate Whisper AI Lyrics — it auto-skips after 8 seconds by default, and you can install it anytime in one click via **`ENABLE_GPU_LYRICS.bat`**.
- **Local DSP Engines & Whisper Cache:** **ActionLock Smart Follow** (`framing_engine.py`, pure NumPy + FFmpeg CV-DSP with HUD suppression, action-peak anchors & critically damped spring smoothing) and **RhythmDNA** (`music_dsp.py`, 3-band spectral-flux BPM, beat & drop detector) run 100% locally with zero ML weights. **AI Kinetic Lyrics** (`faster-whisper`) downloads its model only on first use (`large-v3-turbo` ~1.6 GB on NVIDIA CUDA, or `small` ~480 MB on CPU) with clear UI status, caching the full track for audio `<= 60 s` and a padded time window for longer tracks so restyling and tweaks are instant.
- **Zero-Copy & Batch-Safe:** Native **Add videos / Add folder** buttons read clips and music straight from disk without duplicating originals (Drag & Drop is also supported via local workspace cache). Compilations with more than 12 clips automatically render in intermediate batches to keep RAM usage low.
</details>

---

<a id="video-tutorial"></a>
## ▶️ Video Tutorial (EN / PL)

| 🇬🇧 English Walkthrough | 🇵🇱 Poradnik po polsku |
| :---: | :---: |
| [![Video Montage Studio — English Tutorial](https://img.youtube.com/vi/odhOyGJBGo8/maxresdefault.jpg)](https://www.youtube.com/watch?v=odhOyGJBGo8) | [![Video Montage Studio — Polski poradnik](https://img.youtube.com/vi/8i022ZrHCBs/maxresdefault.jpg)](https://www.youtube.com/watch?v=8i022ZrHCBs) |
| **[▶️ Watch on YouTube (EN)](https://www.youtube.com/watch?v=odhOyGJBGo8)** | **[▶️ Obejrzyj na YouTube (PL)](https://www.youtube.com/watch?v=8i022ZrHCBs)** |

---

## 🇬🇧 Quick Start (English)

### Requirements
- **None on Windows 10 / 11!** Double-clicking **`START.bat`** automatically downloads a local portable **Python 3.12** into `.tools/` (if you don't have Python 3.10+ installed), installs dependencies, and fetches portable **FFmpeg + FFprobe** (~80 MB) into `bin/` (or reuses them from a sibling EventCut Studio installation) — no admin rights needed.
- **Optional CUDA for AI Lyrics (NVIDIA):** Hardware GPU video rendering (**NVENC / AMF / QSV**) works out of the box. On NVIDIA PCs, `START.bat` prompts for an optional one-time CUDA runtime install (~1.2 GB; auto-skips after 8 s) to speed up local Whisper AI Lyrics — you can also enable it anytime later by double-clicking **`ENABLE_GPU_LYRICS.bat`**.
- **macOS / Linux *(experimental / cross-platform)*:** Run `./start.sh` (which bootstraps `.venv` and launches `run.py`, using system FFmpeg or `static-ffmpeg` as fallback).

### Option 1: Download ZIP (Windows — zero setup)
1. Download the latest **[Release ZIP (`v2.0.1`)](https://github.com/PHPSmoker/Video-Montage/releases/latest)** (or **Code → Download ZIP**) and extract the folder.
2. Double-click **`START.bat`**.
3. Wait a moment for automatic first-time setup — **Video Montage Studio** opens automatically in a clean standalone app window (default port `8775`, auto-picking a free `8775+` port if busy).

### Option 2: Git Clone (Windows / experimental macOS & Linux)
```bash
git clone https://github.com/PHPSmoker/Video-Montage.git
cd Video-Montage
```
- **Windows:** double-click **`START.bat`** (or run `python run.py` if you already have Python; `static-ffmpeg` is used as a fallback if FFmpeg isn't in `bin/` or `PATH`).
- **macOS / Linux *(experimental)*:** run `./start.sh` (launches `run.py`).

### Features
- **ActionLock Framing — Smart Follow `9:16` / `1:1` (New in v2.0.0)**: Zero-model, 100% local CV-DSP smart reframing engine that tracks motion and action across widescreen clips with HUD suppression, optional Impact FX / action-peak anchors, smooth gimbal-like panning, and disk caching.
- **RhythmDNA — Music Beat, BPM & Drop Sync (New in v2.0.0)**: 100% local spectral-flux DSP engine that detects BPM, beat grid, strong accents, vocal zones, and energy drops — with automatic **Beat-Synced Cuts** and one-click **Start at drop** alignment.
- **Organic Optical Cuts + 30+ `xfade` Transitions & Whoosh SFX (New in v2.0.0)**: Three custom optical transitions (*Luma Dissolve*, *Shutter Breath*, *Inertia Whip*) alongside 30+ classic `xfade` transitions, optional synthesized transition *Whoosh* SFX, per-cut overrides, and random smooth mix mode.
- **Smart Music Ducking & Loudness Polish (New in v2.0.0)**: Automatically ducks background music around clip speech/action peaks and normalizes clip loudness, alongside separate volume sliders for music, original clip audio, and SFX.
- **Living Edit Recipe (`.ecmix`) & Autosave (New in v2.0.0)**: Save and reopen complete montage projects (clips, sequence, per-cut transitions, Impact FX, music, framing, and lyrics cues) via native OS file dialogs, with automatic background session autosave.
- **EventCut Studio Handoff & Auto-FX at Peaks (New in v2.0.0)**: One-click import of recently exported clips from **EventCut Studio** together with their detected **Action DNA** peaks, plus **Auto-FX at peaks** to automatically place Impact FX on key action moments without overwriting manual edits.
- **Hardware GPU Encoding (New in v2.0.0)**: Auto-detects **NVIDIA NVENC**, **AMD AMF**, and **Intel QSV** (with safe CPU fallback) for fast compilation rendering and displays the active encoder directly in the top bar.
- **Kinetic Song Lyrics & AI Auto-Sync (Upgraded in v2.0.0)**: Click **Detect lyrics (AI)** to transcribe and word-sync vocals locally via `faster-whisper` (automatically selecting `large-v3-turbo` on NVIDIA CUDA or `small` on CPU, with background async jobs, hallucination filtering, and smart caching — full track for audio `<= 60 s` or a padded time window for longer tracks so restyling/tweaks are instant), or paste/edit manual timestamps (`LRC`, `SRT`, or `start-end | text`). Includes **7 typography & blend styles** (*Text Cutout*, *Light Drift*, *Kinetic Bold*, *Neon Glow*, *Glass Cinema*, *Karaoke Highlight*, *Minimal Clean*), 3 screen positions, 7 accent colors, text scale, timing sync offset, and language selection (`Auto` / `EN` / `PL`).
- **Impact FX & Synthesized SFX Studio**: Add frame-accurate point effects inside the clip preview modal (with clickable `(X, Y)` targeting on the video frame, `±1 frame` stepping, and instant single-clip FX preview): *Combo: Flare + Punch + Shockwave*, *Lens Flare / Flash Burst*, *Punch Zoom + Camera Shake*, *Shockwave Ring + RGB Split*, *RGB Split / Chromatic Glitch*, and *Micro Slow-Mo / Hitstop* — paired with built-in synthesized stereo SFX and a dedicated SFX volume slider.
- **Zero-Copy Batch Import & Refreshed Timeline UI**: Select multiple video files or entire local folders via native OS dialogs without copying originals (Drag & Drop also supported), with auto-generated thumbnails, preview modal, drag & drop reordering, A–Z / duration sorting, random shuffle, and automatic workspace cache cleanup.
- **Mixed Aspect Ratios & Large-Batch Safe**: `16:9` (1080p/720p), `9:16` (Reels/Shorts/TikTok), `1:1`, or `Match first clip`, with *Smart Follow*, *Blurred BG*, *Fill (Crop)*, and *Black bars* fit modes. Automatically renders in intermediate batches when compiling > 12 clips to keep RAM usage low.

### FAQ (English)

<details>
<summary><strong>Windows shows "Unknown publisher" / SmartScreen warning when opening <code>START.bat</code></strong></summary>

This is normal for any unsigned `.bat` script downloaded in a `.zip` file from GitHub (Windows tags browser downloads with *Mark of the Web*). You have three safe options:
1. Click **Run** (or **More info → Run anyway**).
2. Before extracting the `.zip`, right-click it → **Properties** → check **Unblock** → **OK**, then extract.
3. Download via `git clone` (or run `python run.py` if you already have Python installed), which avoids the `.bat` prompt completely.

All source code is plain-text Python/HTML/JS in this repository so you can inspect everything before running.
</details>

<details>
<summary><strong>Do I need Python or FFmpeg installed on my computer?</strong></summary>

No! On Windows 10 / 11, if Python 3.10+ is missing, `START.bat` automatically downloads a lightweight portable Python 3.12 into a local `.tools/` folder (no admin rights needed, nothing added to system `PATH`). Likewise, if FFmpeg is not found in `bin/`, a sibling EventCut Studio folder, or `PATH`, `START.bat` downloads portable `ffmpeg.exe` and `ffprobe.exe` (~80 MB) into `bin/` automatically on first launch (`static-ffmpeg` acts as an automatic fallback when running `run.py` directly or on macOS / Linux via `./start.sh`).
</details>

<details>
<summary><strong>Does GPU video rendering need the CUDA download? What is <code>ENABLE_GPU_LYRICS.bat</code>?</strong></summary>

No — hardware GPU video rendering (**NVIDIA NVENC**, **AMD AMF**, **Intel QSV**) works out of the box with zero extra downloads! The optional CUDA runtime (~1.2 GB, one-time) is **only** used to accelerate local Whisper AI Lyrics transcription on NVIDIA GPUs. During first launch on an NVIDIA PC, `START.bat` lets you skip it (auto-skipping after 8 seconds by default), and you can install it anytime later in one click by double-clicking **`ENABLE_GPU_LYRICS.bat`**.
</details>

<details>
<summary><strong>Does "Add folder" copy or delete my original video files?</strong></summary>

No. Native **Add videos / Add folder** import reads your clips straight from disk without copying them (standard browser Drag & Drop uses a temporary workspace cache without touching originals). Clicking remove (`✕`) or **Clear** only removes clips from the montage queue — your original source files are never modified or deleted.
</details>

<details>
<summary><strong>Can I combine vertical (9:16) and horizontal (16:9) clips in one compilation?</strong></summary>

Yes. Choose your target output format (`16:9`, `9:16`, `1:1`, or `Auto`) and pick a fit mode: **Smart Follow** (ActionLock tracks motion & action automatically with smooth gimbal-like panning), **Blurred BG** (fills the sides with a blurred version of the clip), **Fill (Crop)**, or **Black bars**.
</details>

<details>
<summary><strong>What if I merge 30, 50, or 100 clips at once?</strong></summary>

When compiling more than 12 clips, the engine automatically renders them in intermediate batches and joins them in a final pass with your single continuous music track, keeping memory usage low and avoiding FFmpeg command limits.
</details>

<details>
<summary><strong>How does automatic song lyrics sync work? Does it need an API key?</strong></summary>

No API key or cloud account is required! Word-level vocal transcription runs 100% locally via `faster-whisper`. The Whisper model is downloaded **only the first time you use AI Lyrics** (with clear progress in the UI): automatically **`large-v3-turbo` (~1.6 GB)** on NVIDIA CUDA or **`small` (~480 MB)** on CPU. Results are cached locally (full track for audio `<= 60 s`, or a padded time window for longer tracks), making style changes and timing tweaks instant. Click **Detect lyrics (AI)** to preview and edit words/timestamps before rendering, or paste your own `LRC` / `SRT` / `start-end | text` cues directly.
</details>

<details>
<summary><strong>Where are finished videos saved?</strong></summary>

All rendered compilations are saved in the `output/` folder inside the project directory. You can preview and download them directly inside the app, or click **Output folder** in the top bar to open it in Explorer.
</details>

---

## 🇵🇱 Szybki start (Polski)

### Wymagania
- **Brak wymagań na Windows 10 / 11!** Nie musisz mieć zainstalowanego ani Pythona, ani FFmpeg. Przy pierwszym uruchomieniu **`START.bat`** automatycznie pobierze lokalną, przenośną wersję **Pythona 3.12** do folderu `.tools/` (bez uprawnień administratora i bez zaśmiecania systemu), zainstaluje zależności oraz pobierze przenośne **FFmpeg + FFprobe** (~80 MB) do lokalnego folderu `bin/` (lub skorzysta z FFmpeg z sąsiedniego folderu EventCut Studio).
- **Opcjonalne CUDA dla napisów AI (NVIDIA):** Sprzętowy render wideo (**NVENC / AMF / QSV**) działa od razu bez żadnych dodatkowych paczek. Na komputerach z kartą NVIDIA skrypt `START.bat` zapyta o opcjonalną, jednorazową instalację środowiska CUDA (~1.2 GB; domyślne pominięcie po 8 s) dla szybszego Whisper AI — w każdej chwili możesz je też doinstalować 1 kliknięciem przez **`ENABLE_GPU_LYRICS.bat`**.
- **macOS / Linux *(eksperymentalnie / cross-platform)*:** Uruchamianie przez `./start.sh` (tworzy `.venv` i uruchamia `run.py`, korzystając z systemowego FFmpeg lub fallbacku `static-ffmpeg`).

### Uruchomienie (Windows 10 / 11)
1. Pobierz najnowsze wydanie **[Release ZIP (`v2.0.1`)](https://github.com/PHPSmoker/Video-Montage/releases/latest)** (lub **Code → Download ZIP**) i rozpakuj — albo sklonuj przez `git clone https://github.com/PHPSmoker/Video-Montage.git`.
2. Kliknij dwukrotnie **`START.bat`**.
3. Przy pierwszym uruchomieniu skrypt pobierze wszystko automatycznie i otworzy **Video Montage Studio** w czystym, samodzielnym oknie aplikacji (domyślny port `8775`, z automatycznym doborem wolnego portu `8775+` w razie kolizji).

### Najważniejsze funkcje
- **ActionLock Framing — inteligentne śledzenie akcji `9:16` / `1:1` (Nowość w v2.0.0)**: W 100% lokalny, bezmodelowy silnik CV-DSP z tłumieniem statycznego HUD-u, kotwicami ze szczytów akcji / Impact FX, płynnym prowadzeniem kadru jak na gimbalu i cache'owaniem na dysku.
- **RhythmDNA — analiza BPM, bitów i dropów muzyki (Nowość w v2.0.0)**: Lokalny silnik DSP wykrywający tempo, siatkę bitów, mocne akcenty, strefy wokalu i dropy — z automatyczną opcją **Cięcia w rytm muzyki** oraz przyciskiem **Start od dropu** dopasowującym start utworu pod kulminację.
- **Autorskie przejścia optyczne + 30+ przejść `xfade` i Whoosh SFX (Nowość w v2.0.0)**: 3 autorskie przejścia optyczne (*Przenikanie światłem / Luma Dissolve*, *Oddech migawki / Shutter Breath*, *Bezwładny przesuw / Inertia Whip*) obok 30+ klasycznych przejść `xfade`, opcjonalny dźwięk przejść *Whoosh*, tryb *Losowe przejścia* oraz nadpisywanie przejścia na wybranym cięciu.
- **Auto-przyciszanie muzyki i wyrównywanie głośności (Nowość w v2.0.0)**: Inteligentne ściszanie podkładu pod momentami akcji/mowy w klipach (*ducking*) oraz normalizacja głośności klipów obok osobnych suwaków głośności muzyki, oryginalnego audio i SFX.
- **Projekty Living Edit Recipe (`.ecmix`) i auto-zapis (Nowość w v2.0.0)**: Zapisywanie i ponowne otwieranie całych projektów montażowych (klipy, kolejność, przejścia, Impact FX, muzyka, kadrowanie i napisy) przez natywne okna systemowe oraz automatyczny zapis sesji w tle.
- **Handoff z EventCut Studio + Auto-FX w szczytach akcji (Nowość w v2.0.0)**: Wczytywanie 1 kliknięciem świeżo przyciętych klipów z **EventCut Studio** wraz z wykrytymi momentami akcji (**Action DNA**) oraz przycisk **Auto-FX w szczytach** automatycznie nakładający Impact FX na kluczowe piki bez nadpisywania ręcznych zmian.
- **Sprzętowe kodowanie GPU (Nowość w v2.0.0)**: Automatyczne wykrywanie **NVIDIA NVENC**, **AMD AMF** i **Intel QSV** (z bezpiecznym fallbackiem na CPU) oraz wskaźnik aktywnego enkodera na górnym pasku aplikacji.
- **Kinetyczne napisy piosenki / Kinetic Lyrics (Ulepszone w v2.0.0)**: Przycisk **Wykryj słowa (AI)** uruchamia lokalne rozpoznawanie i synchronizację słów przez `faster-whisper` (automatycznie `large-v3-turbo` na NVIDIA CUDA lub `small` na CPU, zadania w tle, filtr halucynacji oraz inteligentny cache — cały utwór dla plików `<= 60 s` lub buforowane okno czasowe z zapasem dla dłuższych utworów, dzięki czemu zmiana stylu i korekty są natychmiastowe). Obsługuje też ręczne napisy `LRC`, `SRT` i `start-end | tekst` w **7 stylach** (*Text Cutout*, *Light Drift*, *Kinetic Bold*, *Neon Glow*, *Glass Cinema*, *Karaoke Highlight*, *Minimal Clean*), z 3 pozycjami, 7 kolorami akcentu, skalą, przesunięciem sync i wyborem języka (`Auto` / `EN` / `PL`).
- **Efekty uderzenia Impact FX & SFX**: Dodawanie efektów punktowych w podglądzie klipu z dokładnością co do 1 klatki, klikalnym celownikiem `(X, Y)` i szybkim podglądem pojedynczego klipu (*Combo: Rozbłysk + Punch + Fala*, *Rozbłysk / Lens Flare*, *Punch Zoom + Camera Shake*, *Fala uderzeniowa + RGB Split*, *RGB Split / Chromatic Glitch*, *Micro Slow-Mo / Hitstop*) wraz z syntezowanymi dźwiękami SFX i osobnym suwakiem głośności.
- **Masowy import zero-copy i odświeżony interfejs**: Natywne okna wyboru plików i folderów z dysku bez kopiowania oryginałów, Drag & Drop, miniatury, zmiana kolejności, sortowanie A–Z / po czasie, losowanie oraz automatyczne sprzątanie cache roboczego.
- **Formaty `16:9`, `9:16`, `1:1` i `Auto`** z dopasowaniem *Śledź akcję (ActionLock)*, *Rozmyte tło*, *Wypełnij* oraz *Czarne pasy*, automatyczny batching powyżej 12 klipów oraz przełącznik języka **`PL | EN`** w górnym pasku.

### FAQ (Polski)

<details>
<summary><strong>Windows pokazuje komunikat „Nie można zweryfikować wydawcy” / SmartScreen przy <code>START.bat</code></strong></summary>

To standardowe zabezpieczenie systemu Windows dla każdego niepodpisanego pliku `.bat` pobranego z przeglądarki w archiwum `.zip`. Masz trzy bezpieczne rozwiązania:
1. Kliknij **Uruchom** (lub **Więcej informacji → Uruchom mimo to**).
2. Przed rozpakowaniem pliku `.zip` kliknij go prawym przyciskiem → **Właściwości** → zaznacz **Odblokuj** → **OK** i dopiero rozpakuj.
3. Pobierz repozytorium przez `git clone` (lub uruchom `python run.py`, jeśli masz Pythona) — wtedy komunikat w ogóle się nie pojawia.

Cały kod projektu jest jawny w tym repozytorium i możesz go przejrzeć przed uruchomieniem.
</details>

<details>
<summary><strong>Czy muszę mieć zainstalowanego Pythona albo FFmpeg?</strong></summary>

Nie! Na Windows 10 / 11, jeśli nie masz Pythona 3.10+, skrypt `START.bat` automatycznie pobierze lekką, przenośną wersję Pythona 3.12 do lokalnego folderu `.tools/` (bez uprawnień administratora i bez zmian w systemie). Tak samo, jeśli brakuje FFmpeg w `bin/`, sąsiednim folderze EventCut Studio lub w `PATH`, skrypt pobierze przenośne `ffmpeg.exe` i `ffprobe.exe` (~80 MB) do lokalnego folderu `bin/` automatycznie przy pierwszym uruchomieniu (przy uruchamianiu przez `run.py` lub `./start.sh` na macOS / Linux dostępny jest fallback `static-ffmpeg`).
</details>

<details>
<summary><strong>Czy render wideo na GPU wymaga pobierania CUDA? Do czego służy <code>ENABLE_GPU_LYRICS.bat</code>?</strong></summary>

Nie — sprzętowe kodowanie wideo GPU (**NVIDIA NVENC**, **AMD AMF**, **Intel QSV**) działa od razu bez żadnych dodatkowych paczek! Opcjonalne biblioteki CUDA (~1.2 GB, jednorazowo) służą **wyłącznie** do przyspieszenia lokalnej transkrypcji napisów Whisper AI na kartach NVIDIA. Przy pierwszym uruchomieniu na karcie NVIDIA `START.bat` pozwala pominąć ich pobieranie (domyślnie pomija po 8 sekundach), a w dowolnym momencie możesz je doinstalować jednym kliknięciem przez **`ENABLE_GPU_LYRICS.bat`**.
</details>

<details>
<summary><strong>Czy „Dodaj folder” kopiuje albo usuwa moje oryginalne filmy?</strong></summary>

Nie. Natywny import (**Dodaj filmy / Dodaj folder**) odczytuje pliki bezpośrednio z dysku bez ich kopiowania (przeciąganie Drag & Drop korzysta z tymczasowego cache roboczego bez ruszania oryginałów). Kliknięcie `✕` lub **Wyczyść** usuwa klip wyłącznie z kolejki montażu — oryginalne pliki na dysku pozostają nietknięte.
</details>

<details>
<summary><strong>Czy mogę łączyć w jednym filmie klipy pionowe (9:16) i poziome (16:9)?</strong></summary>

Tak. Wybierz docelowy format (`16:9`, `9:16`, `1:1` lub `Auto`) oraz tryb dopasowania: **Śledź akcję** (ActionLock automatycznie śledzi akcję z płynnym ruchem kamery), **Rozmyte tło**, **Wypełnij** albo **Czarne pasy**.
</details>

<details>
<summary><strong>Co jeśli wrzucę naraz 30, 50 albo 100 przyciętych klipów?</strong></summary>

Powyżej 12 klipów silnik automatycznie łączy materiał etapami (batching), dzięki czemu FFmpeg nie przepełnia pamięci RAM, a podkład muzyczny nakładany jest jako jedna ciągła ścieżka w przebiegu finalnym.
</details>

<details>
<summary><strong>Jak działa automatyczne wykrywanie tekstu piosenki? Czy wymaga klucza API?</strong></summary>

Nie wymaga żadnego klucza API ani płatnego konta! Transkrypcja wokalu z dokładnością do słowa działa w 100% lokalnie przez `faster-whisper`. Model Whisper pobiera się **dopiero przy pierwszym użyciu AI Lyrics** (z czytelnym statusem w interfejsie): automatycznie **`large-v3-turbo` (~1.6 GB)** na NVIDIA CUDA lub **`small` (~480 MB)** na CPU. Wyniki są buforowane lokalnie (pełny utwór dla plików `<= 60 s` lub buforowane okno czasowe z zapasem dla dłuższych utworów), dzięki czemu zmiana stylu napisów i poprawki są natychmiastowe. Kliknij **Wykryj słowa (AI)**, aby sprawdzić i edytować tekst przed renderem, albo wklej własne napisy `LRC`, `SRT` lub `start-end | tekst`.
</details>

<details>
<summary><strong>Gdzie zapisują się gotowe kompilacje?</strong></summary>

W folderze `output/` w katalogu projektu. Gotowy film możesz od razu obejrzeć w aplikacji, pobrać przyciskiem **Pobierz MP4** lub otworzyć katalog przyciskiem **Folder output** na górnym pasku.
</details>

---

## 🧩 PHPSmoker Studio Ecosystem

**Video Montage Studio (`Video-Montage`)** is part of **[PHPSmoker Studio](https://github.com/PHPSmoker)** — it works standalone and powers our local-first open-source video editing pipeline:
- ✂️ **[EventCut Studio (`Video-Trimmer`)](https://github.com/PHPSmoker/Video-Trimmer)** — lossless, Smart Cut & GPU-accelerated batch video trimmer with 1-click handoff straight into Video Montage Studio.
- 🎞️ **[Video Montage Studio (`Video-Montage`)](https://github.com/PHPSmoker/Video-Montage)** *(this repo)* — compilation builder with **ActionLock Smart Framing**, **RhythmDNA beat & drop sync**, **Organic Optical Cuts**, `.ecmix` project recipes, **Impact FX & SFX**, **AI Kinetic Song Lyrics**, GPU encoding, and continuous background music.
- 🤖 **[AI Video Director MCP (`Video-Director-MCP`)](https://github.com/PHPSmoker/Video-Director-MCP)** — local MCP server, AI Director skill & Social Media Trends specialist that connects both apps so an AI agent can detect highlights, inspect storyboards, trim clips, and render finished edits automatically.

---

## License
[MIT](LICENSE)
