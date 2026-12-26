(() => {
  "use strict";

  const STORAGE_KEY = "studio_lang";
  const LEGACY_STORAGE_KEY = "montage_studio_lang";

  const TRANSITION_LABELS = {
    pl: {
      groups: {
        Autorskie: "Autorskie",
        Automatyczne: "Automatyczne",
        Podstawowe: "Podstawowe",
        Przesunięcia: "Przesunięcia",
        Ścieranie: "Ścieranie",
        Odkrywanie: "Odkrywanie",
        Efektowne: "Efektowne",
      },
      items: {
        luma_dissolve: "Przenikanie światłem (Luma Dissolve)",
        shutter_breath: "Oddech migawki (Shutter Breath)",
        inertia_whip: "Bezwładny przesuw (Inertia Whip)",
        random: "Losowe przejścia (mix płynnych)",
        none: "Brak (ostre cięcie)",
        fade: "Przenikanie (Fade)",
        dissolve: "Rozpuszczenie (Dissolve)",
        fadeblack: "Przez czerń (Fade Black)",
        fadewhite: "Przez biel (Fade White)",
        fadegrays: "Przez szarość (Fade Grays)",
        smoothleft: "Płynne przesunięcie w lewo",
        smoothright: "Płynne przesunięcie w prawo",
        smoothup: "Płynne przesunięcie w górę",
        smoothdown: "Płynne przesunięcie w dół",
        slideleft: "Wjazd z prawej (Slide Left)",
        slideright: "Wjazd z lewej (Slide Right)",
        slideup: "Wjazd z dołu (Slide Up)",
        slidedown: "Wjazd z góry (Slide Down)",
        wipeleft: "Ścieranie w lewo (Wipe Left)",
        wiperight: "Ścieranie w prawo (Wipe Right)",
        wipeup: "Ścieranie w górę (Wipe Up)",
        wipedown: "Ścieranie w dół (Wipe Down)",
        coverleft: "Nakrycie z prawej (Cover Left)",
        coverright: "Nakrycie z lewej (Cover Right)",
        revealleft: "Odsłonięcie w lewo (Reveal Left)",
        revealright: "Odsłonięcie w prawo (Reveal Right)",
        circleopen: "Otwarcie koła (Circle Open)",
        circleclose: "Zamknięcie koła (Circle Close)",
        radial: "Zegar / Radialne (Radial)",
        zoomin: "Przybliżenie (Zoom In)",
        hblur: "Rozmycie poziome (H-Blur)",
        pixelize: "Pikselizacja (Pixelize)",
        horzopen: "Kurtyna pozioma (Horz Open)",
        vertopen: "Kurtyna pionowa (Vert Open)",
        diagtl: "Skos góra-lewo (Diag TL)",
        diagtr: "Skos góra-prawo (Diag TR)",
      },
    },
    en: {
      groups: {
        Autorskie: "Organic",
        Automatyczne: "Automatic",
        Podstawowe: "Basic",
        Przesunięcia: "Slides",
        Ścieranie: "Wipes",
        Odkrywanie: "Cover & Reveal",
        Efektowne: "Stylized",
      },
      items: {
        luma_dissolve: "Luma Dissolve",
        shutter_breath: "Shutter Breath",
        inertia_whip: "Inertia Whip",
        random: "Random transitions (smooth mix)",
        none: "None (hard cut)",
        fade: "Crossfade (Fade)",
        dissolve: "Dissolve",
        fadeblack: "Fade through Black",
        fadewhite: "Fade through White",
        fadegrays: "Fade through Gray",
        smoothleft: "Smooth Left",
        smoothright: "Smooth Right",
        smoothup: "Smooth Up",
        smoothdown: "Smooth Down",
        slideleft: "Slide Left",
        slideright: "Slide Right",
        slideup: "Slide Up",
        slidedown: "Slide Down",
        wipeleft: "Wipe Left",
        wiperight: "Wipe Right",
        wipeup: "Wipe Up",
        wipedown: "Wipe Down",
        coverleft: "Cover Left",
        coverright: "Cover Right",
        revealleft: "Reveal Left",
        revealright: "Reveal Right",
        circleopen: "Circle Open",
        circleclose: "Circle Close",
        radial: "Radial Wipe",
        zoomin: "Zoom In",
        hblur: "Horizontal Blur",
        pixelize: "Pixelize",
        horzopen: "Horizontal Curtain",
        vertopen: "Vertical Curtain",
        diagtl: "Diagonal Top-Left",
        diagtr: "Diagonal Top-Right",
      },
    },
  };

  const DICT = {
    pl: {
      page_title: "Video Montage Studio — Kompilacje wideo",
      ffmpeg_checking: "Sprawdzanie FFmpeg...",
      ffmpeg_ready: "FFmpeg gotowy",
      ffmpeg_missing: "Brak FFmpeg!",
      ffmpeg_offline: "Brak połączenia",
      ffmpeg_path_label: "Ścieżka",
      encoder_tooltip: "Aktywny enkoder wideo: {name}",

      btn_add_files: "Dodaj filmy",
      btn_add_files_title: "Wybierz pliki wideo z dysku (zero-copy)",
      btn_add_folder: "Dodaj folder",
      btn_add_folder_title: "Wczytaj wszystkie filmy z folderu (zero-copy)",
      btn_load_handoff: "Wczytaj ostatnie cięcia ({n})",
      btn_load_handoff_title: "Wczytaj klipy wyeksportowane z EventCut Studio wraz z wykrytymi momentami akcji",
      btn_auto_fx_peaks: "Auto-FX w szczytach",
      btn_auto_fx_peaks_title: "Automatycznie dodaj Impact FX w wykrytych momentach akcji (nie nadpisuje ręcznych FX)",
      btn_history: "Historia",
      btn_history_title: "Wygenerowane kompilacje (output/)",
      btn_save_project: "Zapisz",
      btn_save_project_title: "Zapisz projekt (.ecmix)",
      btn_open_project: "Otwórz",
      btn_open_project_title: "Otwórz projekt (.ecmix)",
      btn_open_output: "Folder output",
      btn_open_output_title: "Otwórz folder output w Eksploratorze",

      hero_title: "Łącz klipy w płynne kompilacje",
      hero_subtitle_html:
        "Wybierz przycięte nagrania, dodaj przejścia, efekty <strong>Impact FX</strong>, napisy i ciągłą muzykę — 100% lokalnie bez kopiowania plików źródłowych.",
      hero_btn_files: "Wybierz filmy z dysku",
      hero_btn_folder: "Wybierz cały folder",
      hero_drop_note: "lub przeciągnij i upuść pliki wideo / audio bezpośrednio w to okno",
      hero_feat_zerocopy: "ActionLock 9:16 (śledź akcję)",
      hero_feat_transitions: "RhythmDNA (bity i drop)",
      hero_feat_fx: "Impact FX, napisy AI i GPU",
      hero_manual_folder: "Wklej ścieżkę folderu ręcznie",
      folder_placeholder: "np. D:\\filmy\\Przyciete",
      checkbox_subfolders: "Podfoldery",
      checkbox_subfolders_title: "Uwzględnij również podfoldery",
      btn_import_folder: "Wczytaj",
      btn_importing_folder: "Wczytywanie...",

      drag_title: "Upuść pliki wideo lub muzykę",
      drag_desc: "Wideo (MP4, MOV, MKV, WEBM) doda klipy • Audio (MP3, WAV, M4A) ustawi podkład",
      upload_label_default: "Wczytywanie klipów...",
      upload_sending: "Przesyłanie {n} plików...",
      upload_analyzing: "Analizowanie metadanych klipów...",

      clips_heading: "Kolejność klipów",
      raw_duration_label: "Suma:",
      est_duration_label: "Kompilacja:",
      btn_sort_name: "A–Z",
      btn_sort_name_title: "Sortuj po nazwie A–Z",
      btn_sort_duration: "Czas",
      btn_sort_duration_title: "Sortuj od najkrótszych",
      btn_shuffle: "Losuj",
      btn_shuffle_title: "Losowo przemieszaj kolejność klipów",
      btn_clear_clips: "Wyczyść",
      btn_clear_clips_confirm: "Potwierdź?",
      btn_clear_clips_title: "Usuń wszystkie klipy z listy",
      drag_hint_html:
        "Przeciągaj karty za uchwyt <strong>⋮⋮</strong>, aby zmienić kolejność. Kliknij miniaturę, aby otworzyć podgląd i Impact FX.",

      clip_drag_title: "Przeciągnij, aby zmienić kolejność",
      clip_preview_title: "Kliknij, aby otworzyć podgląd i efekty FX",
      clip_has_audio: "audio",
      clip_no_audio: "bez audio",
      clip_trans_title: "Opcjonalne przejście przed tym klipem",
      clip_trans_global: "Przejście: globalne",
      clip_move_up: "Przesuń w górę",
      clip_move_down: "Przesuń w dół",
      clip_remove: "Usuń z listy",

      result_heading: "Gotowa kompilacja",
      btn_download_mp4: "Pobierz MP4",
      btn_show_in_folder: "Pokaż w folderze",
      btn_dismiss: "Ukryj",

      outputs_heading: "Wygenerowane kompilacje",
      btn_refresh: "Odśwież",
      outputs_empty_html:
        "Brak wyrenderowanych plików w folderze <code>output/</code>.",
      btn_preview: "Podgląd",
      btn_download_title: "Pobierz MP4",
      btn_delete_output_title: "Usuń plik wynikowy",
      btn_delete_confirm: "Usuń?",

      music_heading: "Muzyka i dźwięk",
      music_tag: "1 ciągła ścieżka",
      music_drop_title: "Wybierz lub upuść utwór muzyczny",
      music_drop_subtitle: "MP3, WAV, M4A, FLAC — bez kopiowania pliku",
      btn_pick_music: "Wybierz utwór",
      btn_change_music: "Zmień",
      btn_remove_music_title: "Usuń podkład",
      lbl_music_volume: "Głośność muzyki",
      lbl_orig_volume: "Oryginalne audio klipów",
      lbl_sfx_volume: "Głośność efektów SFX",
      btn_mute_orig: "Wycisz",
      lbl_music_start: "Start utworu (s)",
      btn_start_at_drop: "Start od dropu",
      btn_start_at_drop_loading: "Analiza...",
      btn_start_at_drop_title: "Wykryj najmocniejszy drop w utworze (kolejne kliknięcia przełączają top dropy)",
      lbl_loop_music: "Zapętl, jeśli film jest dłuższy",
      lbl_music_fade_in: "Fade-in muzyki",
      lbl_music_fade_out: "Fade-out muzyki",
      lbl_smart_ducking: "Auto-przyciszanie muzyki",
      lbl_normalize_clip_audio: "Wyrównaj głośność klipów",

      lyrics_enable_label: "Kinetyczny tekst piosenki (Kinetic Lyrics)",
      lyrics_tag: "Auto-sync AI",
      lyrics_lbl_style: "Styl napisów",
      lyrics_lbl_position: "Pozycja na ekranie",
      lyrics_pos_upper: "Góra",
      lyrics_pos_center: "Środek",
      lyrics_pos_lower: "Dół",
      lyrics_lbl_color: "Kolor akcentu",
      lyrics_lbl_scale: "Rozmiar tekstu",
      lyrics_lbl_offset: "Przesunięcie (sync)",
      lyrics_lbl_lang: "Język wokalu",
      lyrics_lang_auto: "Auto (wykryj)",
      lyrics_btn_detect: "Wykryj słowa (AI)",
      lyrics_btn_detecting: "Rozpoznawanie...",
      lyrics_lbl_text: "Słowa / timestampy (opcjonalnie edytuj)",
      lyrics_btn_clear: "Wyczyść",
      lyrics_text_placeholder:
        "Zostaw puste dla Auto-AI, kliknij „Wykryj słowa”, albo wklej LRC / format:\n0.50-1.15 | ONE DAY\n1.20-1.90 | YOU'LL LEAVE",
      lyrics_stage_cache: "Sprawdzanie pamięci podręcznej...",
      lyrics_stage_extract: "Wyodrębnianie pasma wokalu...",
      lyrics_stage_model: "Ładowanie modelu Whisper AI...",
      lyrics_stage_transcribe: "Rozpoznawanie słów (Whisper AI)...",
      lyrics_stage_done: "Gotowe!",
      toast_lyrics_need_music: "Dodaj najpierw podkład muzyczny, aby wykryć tekst.",
      toast_lyrics_detected: "Wykryto {n} słów ({lang}). Możesz je edytować przed renderem.",
      toast_lyrics_empty: "Nie wykryto wokalu w wybranym fragmencie utworu.",
      toast_lyrics_err: "Błąd wykrywania tekstu: {err}",

      transitions_heading: "Przejścia wideo",
      lbl_default_transition: "Domyślny styl przejścia",
      lbl_transition_duration: "Czas przejścia",
      lbl_transition_whoosh: "Dźwięk przejść (Whoosh)",
      lbl_beat_sync: "Cięcia w rytm muzyki",

      format_heading: "Format obrazu",
      lbl_resolution: "Rozdzielczość i proporcje",
      res_16_9_1080: "16:9 — Full HD (1920×1080, YouTube)",
      res_16_9_720: "16:9 — HD (1280×720, szybciej)",
      res_9_16_1080: "9:16 — Pionowy Full HD (1080×1920, Reels / Shorts / TikTok)",
      res_9_16_720: "9:16 — Pionowy HD (720×1280, szybciej)",
      res_1_1_1080: "1:1 — Kwadrat (1080×1080)",
      res_auto: "Jak pierwszy klip (Auto)",
      lbl_fit_mode: "Dopasowanie proporcji",
      fit_blur: "Rozmyte tło",
      fit_crop: "Wypełnij",
      fit_pad: "Czarne pasy",
      fit_smart_follow: "Śledź akcję",
      fit_smart_follow_title: "Lokalne inteligentne śledzenie akcji w kadrze (idealne do 9:16, bez ciężkich modeli AI)",

      advanced_heading: "Zaawansowane",
      advanced_hint: "FPS, jakość, fade, nazwa pliku",
      lbl_fps: "Klatkaż (FPS)",
      fps_24: "24 fps (kinowy)",
      fps_30: "30 fps (standard)",
      fps_60: "60 fps (płynny)",
      lbl_quality: "Jakość / Szybkość",
      quality_fast: "Szybki (CRF 23)",
      quality_balanced: "Zbalansowany (CRF 20)",
      quality_high: "Wysoka (CRF 17)",
      lbl_video_fade_in: "Fade-in obrazu",
      lbl_video_fade_out: "Fade-out obrazu",
      lbl_output_name: "Nazwa pliku wynikowego",
      output_name_placeholder: "kompilacja_automatyczna.mp4",

      footer_empty: "Brak klipów w kolejce",
      footer_summary: "{n} {word} • ~{dur}",
      btn_render_empty: "Dodaj klipy, aby rozpocząć",
      btn_render_busy: "Renderowanie...",
      btn_render_ready: "Generuj kompilację ({n} {word})",
      word_clip_1: "klip",
      word_clip_few: "klipy",
      word_clip_many: "klipów",

      render_stage_starting: "Uruchamianie FFmpeg...",
      render_stage_preparing: "Przygotowywanie...",
      render_stage_processing: "Przetwarzanie...",
      render_stage_lyrics: "Generowanie kinetycznych napisów...",
      render_stage_fx_clip: "Nakładanie efektów FX na klip {index}/{total}...",
      render_stage_render_single: "Renderowanie kompilacji ({count} {word})...",
      render_stage_render_batch: "Etap {step}/{total_steps}: paczka klipów {from}–{to}...",
      render_stage_render_final: "Etap {step}/{total_steps}: finalny montaż i audio...",
      render_stage_done: "Kompilacja gotowa!",
      render_stage_cancelled: "Anulowano renderowanie",
      render_stage_error: "Błąd renderowania",
      render_cancelling: "Anulowanie...",
      render_elapsed: "{s}s",
      render_video_progress: " • {cur} / {tot}",
      btn_cancel: "Anuluj",

      modal_default_title: "Podgląd klipu",
      btn_close: "Zamknij",
      clip_fx_btn: "Efekty",
      clip_fx_btn_count: "{n} FX",
      clip_fx_btn_title: "Dodaj efekty uderzenia (Impact FX i SFX)",
      fx_step_prev: "-1 kl.",
      fx_step_next: "+1 kl.",
      fx_view_orig: "Oryginał (ustaw klatkę)",
      fx_view_rendered: "Podgląd z FX",
      fx_view_rendering: "Renderuję FX...",
      fx_view_rendered_empty_title: "Dodaj najpierw co najmniej jeden efekt, aby zobaczyć podgląd z FX",
      fx_panel_title: "Efekty uderzenia (Impact FX)",
      fx_point_hint: "Zatrzymaj na klatce akcji i kliknij kadr wideo, aby wskazać punkt uderzenia.",
      fx_lbl_type: "Styl efektu",
      fx_lbl_color: "Kolor rozbłysku / fali",
      fx_btn_center: "Wyśrodkuj",
      fx_lbl_intensity: "Siła efektu",
      fx_lbl_duration: "Czas trwania",
      fx_lbl_sfx: "Dźwięk uderzenia (SFX)",
      fx_test_sfx_title: "Odsłuchaj wybrany dźwięk SFX",
      fx_add_btn: "Dodaj efekt na {t}s",
      fx_list_heading: "Efekty na tym klipie",
      fx_list_empty: "Brak efektów. Przewiń do momentu uderzenia i kliknij „Dodaj efekt”.",
      fx_jump_title: "Przejdź do tej sekundy",
      fx_delete_title: "Usuń efekt",
      fx_peak_pin_title: "Sugerowany moment akcji ({t}s)",
      fx_peak_pin_reason_audio: "dźwięk",
      fx_peak_pin_reason_motion: "ruch",
      fx_peak_pin_reason_both: "dźwięk + ruch",
      toast_handoff_loaded: "Wczytano {n} {word} z EventCut Studio.",
      toast_auto_fx_applied: "Dodano Auto-FX do {n} {word}.",
      toast_auto_fx_none: "Wszystkie klipy ze szczytami akcji mają już efekty FX.",
      toast_drop_applied: "Drop #{idx} • {bpm} BPM → {start}s",
      toast_drop_none: "Nie wykryto wyraźnych dropów w tym utworze.",
      toast_drop_err: "Błąd analizy rytmu: {err}",
      toast_project_saved: "Zapisano projekt: {name}",
      toast_project_loaded: "Otwarto projekt: {name} ({n} {word})",
      toast_project_missing: "Pominięto {n} brakujący(ch) plik(ów) z projektu.",
      toast_fx_added: "Dodano efekt na {t}s.",
      toast_fx_removed: "Usunięto efekt.",
      toast_fx_save_err: "Błąd zapisu efektów: {err}",
      toast_fx_preview_ready: "Podgląd z efektami gotowy.",
      toast_fx_preview_empty: "Dodaj najpierw przynajmniej jeden efekt na tym klipie.",
      toast_fx_preview_err: "Błąd generowania podglądu FX: {err}",

      toast_connect_err: "Nie udało się połączyć z serwerem: {err}",
      toast_save_trans_err: "Błąd zapisu przejścia: {err}",
      toast_save_order_err: "Nie udało się zapisać kolejności: {err}",
      toast_delete_clip_err: "Błąd usuwania klipu: {err}",
      toast_added_clips: "Dodano {n} {word}.",
      toast_skipped_files: "Pominięto {n} plik(ów): {err}",
      toast_upload_err: "Błąd przesyłania: {err}",
      toast_upload_conn_err: "Błąd połączenia podczas przesyłania plików.",
      toast_enter_folder: "Wpisz ścieżkę folderu lub użyj przycisku Dodaj folder.",
      toast_loaded_folder: "Wczytano {n} {word} z folderu.",
      toast_browse_unsupported: "Natywne okno wyboru nie jest dostępne — użyj przeciągania lub wpisz ścieżkę.",
      toast_sorted_name: "Posortowano klipy alfabetycznie.",
      toast_sorted_duration: "Posortowano klipy od najkrótszych.",
      toast_shuffled: "Przemieszano kolejność klipów.",
      toast_cleared: "Wyczyszczono listę klipów.",
      toast_loading_music: "Ładowanie podkładu: {name}...",
      toast_music_ready: "Podkład muzyczny gotowy ({dur}).",
      toast_music_err: "Błąd ładowania muzyki: {err}",
      toast_music_removed: "Usunięto podkład muzyczny.",
      toast_output_deleted: "Usunięto plik wynikowy.",
      toast_outputs_err: "Błąd odświeżania historii: {err}",
      toast_render_done: "Kompilacja została wygenerowana!",
      toast_render_err: "Błąd podczas renderowania kompilacji.",
      toast_render_cancelled: "Renderowanie zostało anulowane.",
      toast_poll_err: "Utracono połączenie z zadaniem: {err}",
      err_server: "Błąd serwera ({code})",
      err_ffmpeg_generic: "Wystąpił błąd FFmpeg.",

      upd_badge_title: "Wersja aplikacji — kliknij, aby sprawdzić aktualizacje",
      upd_badge_available_title: "Dostępna nowa wersja v{ver} — kliknij, aby zaktualizować",
      upd_modal_title: "Aktualizacje",
      upd_status_checking: "Sprawdzanie aktualizacji...",
      upd_status_up_to_date: "Masz najnowszą wersję",
      upd_status_available: "Dostępna nowa wersja!",
      upd_status_not_checked: "Nie sprawdzano jeszcze aktualizacji",
      upd_meta_last_checked: "Ostatnie sprawdzenie: {time}",
      upd_meta_published: "Opublikowano: {date}",
      upd_meta_size: "Rozmiar paczki: {size}",
      upd_whats_new: "Co nowego",
      upd_btn_install: "Zaktualizuj i uruchom ponownie",
      upd_btn_install_git: "Pobierz (git pull) i uruchom ponownie",
      upd_btn_check: "Sprawdź teraz",
      upd_btn_checking: "Sprawdzanie...",
      upd_btn_skip: "Pomiń tę wersję",
      upd_btn_unskip: "Przypomnij o v{ver}",
      upd_btn_github: "Zobacz na GitHubie",
      upd_auto_check_label: "Automatycznie sprawdzaj aktualizacje przy starcie",
      upd_safety_note: "Twoje klipy, projekty (.ecmix), wyniki w output/ oraz .venv i FFmpeg pozostają nienaruszone. Poprzedni kod zapisywany jest w kopii zapasowej (.update_backup/).",
      upd_notice_git_dirty: "Wykryto repozytorium Git z lokalnymi niezapisanymi zmianami. Automatyczna aktualizacja jest zablokowana, aby chronić Twoją pracę — użyj ręcznie `git pull`.",
      upd_notice_git_clean: "Tryb deweloperski Git (czyste repozytorium na gałęzi {branch}). Aktualizacja wykona bezpieczne `git pull --ff-only` i zrestartuje aplikację.",
      upd_notice_busy_render: "Trwa renderowanie wideo — zakończ lub anuluj render przed aktualizacją.",
      upd_notice_busy_lyrics: "Trwa transkrypcja napisów AI — poczekaj na zakończenie przed aktualizacją.",
      upd_stage_checking: "Sprawdzanie najnowszego wydania...",
      upd_stage_downloading: "Pobieranie paczki aktualizacji...",
      upd_stage_verifying: "Weryfikacja integralności SHA-256...",
      upd_stage_extracting: "Rozpakowywanie plików aktualizacji...",
      upd_stage_staging: "Przygotowanie bezpiecznej podmiany...",
      upd_stage_git_pull: "Pobieranie zmian (git pull --ff-only)...",
      upd_stage_restarting: "Podmieniam pliki i uruchamiam ponownie serwer...",
      upd_stage_waiting: "Czekam na ponowne uruchomienie serwera (strona odświeży się sama)...",
      upd_toast_up_to_date: "Masz już najnowszą wersję v{ver}.",
      upd_toast_available: "Dostępna nowa wersja v{ver}!",
      upd_toast_skipped: "Ukryto powiadomienie dla wersji v{ver}.",
      upd_toast_updated: "Zaktualizowano aplikację do wersji v{ver}!",
      upd_toast_pref_saved: "Zapisano ustawienie sprawdzania aktualizacji.",
    },

    en: {
      page_title: "Video Montage Studio — Video Compilations",
      ffmpeg_checking: "Checking FFmpeg...",
      ffmpeg_ready: "FFmpeg ready",
      ffmpeg_missing: "FFmpeg missing!",
      ffmpeg_offline: "Disconnected",
      ffmpeg_path_label: "Path",
      encoder_tooltip: "Active video encoder: {name}",

      btn_add_files: "Add videos",
      btn_add_files_title: "Select video files from disk (zero-copy)",
      btn_add_folder: "Add folder",
      btn_add_folder_title: "Load all videos from a local folder (zero-copy)",
      btn_load_handoff: "Load latest trims ({n})",
      btn_load_handoff_title: "Load clips exported from EventCut Studio with detected action peaks",
      btn_auto_fx_peaks: "Auto-FX at peaks",
      btn_auto_fx_peaks_title: "Automatically add Impact FX at detected action peaks (preserves manual FX)",
      btn_history: "History",
      btn_history_title: "Rendered compilations (output/)",
      btn_save_project: "Save",
      btn_save_project_title: "Save project (.ecmix)",
      btn_open_project: "Open",
      btn_open_project_title: "Open project (.ecmix)",
      btn_open_output: "Output folder",
      btn_open_output_title: "Open output folder in Explorer",

      hero_title: "Assemble clips into smooth compilations",
      hero_subtitle_html:
        "Pick trimmed videos, add transitions, <strong>Impact FX</strong>, kinetic lyrics and a continuous soundtrack — 100% locally with zero file duplication.",
      hero_btn_files: "Choose videos from disk",
      hero_btn_folder: "Choose entire folder",
      hero_drop_note: "or drag & drop video / audio files straight into this window",
      hero_feat_zerocopy: "ActionLock 9:16 Smart Follow",
      hero_feat_transitions: "RhythmDNA Beat & Drop Sync",
      hero_feat_fx: "Impact FX, AI Lyrics & GPU",
      hero_manual_folder: "Paste folder path manually",
      folder_placeholder: "e.g. D:\\videos\\Trimmed",
      checkbox_subfolders: "Subfolders",
      checkbox_subfolders_title: "Include nested subfolders",
      btn_import_folder: "Load",
      btn_importing_folder: "Loading...",

      drag_title: "Drop videos or music here",
      drag_desc: "Video files (MP4, MOV, MKV, WEBM) add clips • Audio (MP3, WAV, M4A) sets music",
      upload_label_default: "Loading clips...",
      upload_sending: "Uploading {n} files...",
      upload_analyzing: "Analyzing clip metadata...",

      clips_heading: "Clip sequence",
      raw_duration_label: "Raw:",
      est_duration_label: "Montage:",
      btn_sort_name: "A–Z",
      btn_sort_name_title: "Sort by name A–Z",
      btn_sort_duration: "Length",
      btn_sort_duration_title: "Sort shortest first",
      btn_shuffle: "Shuffle",
      btn_shuffle_title: "Randomly shuffle clip order",
      btn_clear_clips: "Clear",
      btn_clear_clips_confirm: "Confirm?",
      btn_clear_clips_title: "Remove all clips from list",
      drag_hint_html:
        "Drag cards by the <strong>⋮⋮</strong> handle to reorder. Click any thumbnail to preview & add Impact FX.",

      clip_drag_title: "Drag to reorder",
      clip_preview_title: "Click to preview clip & Impact FX",
      clip_has_audio: "audio",
      clip_no_audio: "no audio",
      clip_trans_title: "Optional transition before this clip",
      clip_trans_global: "Transition: global",
      clip_move_up: "Move up",
      clip_move_down: "Move down",
      clip_remove: "Remove from list",

      result_heading: "Finished compilation",
      btn_download_mp4: "Download MP4",
      btn_show_in_folder: "Show in folder",
      btn_dismiss: "Dismiss",

      outputs_heading: "Rendered compilations",
      btn_refresh: "Refresh",
      outputs_empty_html:
        "No rendered files yet in <code>output/</code>.",
      btn_preview: "Preview",
      btn_download_title: "Download MP4",
      btn_delete_output_title: "Delete output file",
      btn_delete_confirm: "Delete?",

      music_heading: "Music & audio",
      music_tag: "1 continuous track",
      music_drop_title: "Choose or drop a music track",
      music_drop_subtitle: "MP3, WAV, M4A, FLAC — zero-copy from disk",
      btn_pick_music: "Choose track",
      btn_change_music: "Change",
      btn_remove_music_title: "Remove music",
      lbl_music_volume: "Music volume",
      lbl_orig_volume: "Original clip audio",
      lbl_sfx_volume: "Impact SFX volume",
      btn_mute_orig: "Mute",
      lbl_music_start: "Track start (s)",
      btn_start_at_drop: "Start at drop",
      btn_start_at_drop_loading: "Analyzing...",
      btn_start_at_drop_title: "Detect strongest drop in track (click again to cycle top drops)",
      lbl_loop_music: "Loop if montage is longer",
      lbl_music_fade_in: "Music fade-in",
      lbl_music_fade_out: "Music fade-out",
      lbl_smart_ducking: "Smart Music Ducking",
      lbl_normalize_clip_audio: "Normalize clip loudness",

      lyrics_enable_label: "Kinetic song lyrics",
      lyrics_tag: "AI Auto-sync",
      lyrics_lbl_style: "Lyrics style",
      lyrics_lbl_position: "Screen position",
      lyrics_pos_upper: "Upper",
      lyrics_pos_center: "Center",
      lyrics_pos_lower: "Lower",
      lyrics_lbl_color: "Accent color",
      lyrics_lbl_scale: "Text size",
      lyrics_lbl_offset: "Timing offset (sync)",
      lyrics_lbl_lang: "Vocal language",
      lyrics_lang_auto: "Auto-detect",
      lyrics_btn_detect: "Detect lyrics (AI)",
      lyrics_btn_detecting: "Transcribing...",
      lyrics_lbl_text: "Lyrics / timestamps (optional edit)",
      lyrics_btn_clear: "Clear",
      lyrics_text_placeholder:
        "Leave empty for AI auto-sync, click 'Detect lyrics', or paste LRC / format:\n0.50-1.15 | ONE DAY\n1.20-1.90 | YOU'LL LEAVE",
      lyrics_stage_cache: "Checking lyrics cache...",
      lyrics_stage_extract: "Extracting vocal band...",
      lyrics_stage_model: "Loading Whisper AI model...",
      lyrics_stage_transcribe: "Recognizing words (Whisper AI)...",
      lyrics_stage_done: "Done!",
      toast_lyrics_need_music: "Add a music track first to detect lyrics.",
      toast_lyrics_detected: "Detected {n} words ({lang}). You can tweak them before rendering.",
      toast_lyrics_empty: "No vocals detected in this segment.",
      toast_lyrics_err: "Lyrics detection error: {err}",

      transitions_heading: "Video transitions",
      lbl_default_transition: "Default transition style",
      lbl_transition_duration: "Transition duration",
      lbl_transition_whoosh: "Transition Whoosh",
      lbl_beat_sync: "Beat-Synced Cuts",

      format_heading: "Video format",
      lbl_resolution: "Resolution & aspect ratio",
      res_16_9_1080: "16:9 — Full HD (1920×1080, YouTube)",
      res_16_9_720: "16:9 — HD (1280×720, faster)",
      res_9_16_1080: "9:16 — Vertical Full HD (1080×1920, Reels / Shorts / TikTok)",
      res_9_16_720: "9:16 — Vertical HD (720×1280, faster)",
      res_1_1_1080: "1:1 — Square (1080×1080)",
      res_auto: "Match first clip (Auto)",
      lbl_fit_mode: "Aspect ratio fit",
      fit_blur: "Blurred BG",
      fit_crop: "Fill (Crop)",
      fit_pad: "Black bars",
      fit_smart_follow: "Smart Follow",
      fit_smart_follow_title: "Local motion-aware smart framing that tracks the action (ideal for 9:16, no heavy AI models)",

      advanced_heading: "Advanced",
      advanced_hint: "FPS, quality, fades, filename",
      lbl_fps: "Frame rate (FPS)",
      fps_24: "24 fps (cinematic)",
      fps_30: "30 fps (standard)",
      fps_60: "60 fps (smooth)",
      lbl_quality: "Quality / Speed",
      quality_fast: "Fast (CRF 23)",
      quality_balanced: "Balanced (CRF 20)",
      quality_high: "High (CRF 17)",
      lbl_video_fade_in: "Video fade-in",
      lbl_video_fade_out: "Video fade-out",
      lbl_output_name: "Output filename",
      output_name_placeholder: "compilation_auto.mp4",

      footer_empty: "No clips in queue",
      footer_summary: "{n} {word} • ~{dur}",
      btn_render_empty: "Add clips to start",
      btn_render_busy: "Rendering...",
      btn_render_ready: "Render compilation ({n} {word})",
      word_clip_1: "clip",
      word_clip_few: "clips",
      word_clip_many: "clips",

      render_stage_starting: "Starting FFmpeg...",
      render_stage_preparing: "Preparing...",
      render_stage_processing: "Processing...",
      render_stage_lyrics: "Generating kinetic lyrics...",
      render_stage_fx_clip: "Applying Impact FX to clip {index}/{total}...",
      render_stage_render_single: "Rendering compilation ({count} {word})...",
      render_stage_render_batch: "Step {step}/{total_steps}: merging clip batch {from}–{to}...",
      render_stage_render_final: "Step {step}/{total_steps}: final montage & audio mix...",
      render_stage_done: "Compilation ready!",
      render_stage_cancelled: "Rendering cancelled",
      render_stage_error: "Render failed",
      render_cancelling: "Cancelling...",
      render_elapsed: "{s}s",
      render_video_progress: " • {cur} / {tot}",
      btn_cancel: "Cancel",

      modal_default_title: "Clip preview",
      btn_close: "Close",
      clip_fx_btn: "Effects",
      clip_fx_btn_count: "{n} FX",
      clip_fx_btn_title: "Add impact effects (Impact FX & SFX)",
      fx_step_prev: "-1 fr",
      fx_step_next: "+1 fr",
      fx_view_orig: "Original (pick frame)",
      fx_view_rendered: "FX Preview",
      fx_view_rendering: "Rendering FX...",
      fx_view_rendered_empty_title: "Add at least one effect first to preview FX",
      fx_panel_title: "Impact Effects (FX)",
      fx_point_hint: "Pause on the impact frame and click the video to aim the effect.",
      fx_lbl_type: "Effect style",
      fx_lbl_color: "Flare / shockwave color",
      fx_btn_center: "Center",
      fx_lbl_intensity: "Intensity",
      fx_lbl_duration: "Duration",
      fx_lbl_sfx: "Impact sound (SFX)",
      fx_test_sfx_title: "Audition selected SFX",
      fx_add_btn: "Add effect at {t}s",
      fx_list_heading: "Effects on this clip",
      fx_list_empty: "No effects yet. Seek to the impact frame and click 'Add effect'.",
      fx_jump_title: "Jump to timestamp",
      fx_delete_title: "Remove effect",
      fx_peak_pin_title: "Suggested action peak ({t}s)",
      fx_peak_pin_reason_audio: "audio",
      fx_peak_pin_reason_motion: "motion",
      fx_peak_pin_reason_both: "audio + motion",
      toast_handoff_loaded: "Loaded {n} {word} from EventCut Studio.",
      toast_auto_fx_applied: "Applied Auto-FX to {n} {word}.",
      toast_auto_fx_none: "All clips with action peaks already have FX.",
      toast_drop_applied: "Drop #{idx} • {bpm} BPM → {start}s",
      toast_drop_none: "No strong drops detected in this track.",
      toast_drop_err: "Rhythm analysis error: {err}",
      toast_project_saved: "Saved project: {name}",
      toast_project_loaded: "Opened project: {name} ({n} {word})",
      toast_project_missing: "Skipped {n} missing file(s) from project.",
      toast_fx_added: "Added effect at {t}s.",
      toast_fx_removed: "Removed effect.",
      toast_fx_save_err: "Failed to save effects: {err}",
      toast_fx_preview_ready: "FX preview ready.",
      toast_fx_preview_empty: "Add at least one effect to this clip first.",
      toast_fx_preview_err: "Failed to render FX preview: {err}",

      toast_connect_err: "Failed to connect to server: {err}",
      toast_save_trans_err: "Failed to save transition: {err}",
      toast_save_order_err: "Failed to save clip order: {err}",
      toast_delete_clip_err: "Failed to remove clip: {err}",
      toast_added_clips: "Added {n} {word}.",
      toast_skipped_files: "Skipped {n} file(s): {err}",
      toast_upload_err: "Upload error: {err}",
      toast_upload_conn_err: "Connection error while uploading files.",
      toast_enter_folder: "Enter a folder path or use Add folder.",
      toast_loaded_folder: "Loaded {n} {word} from folder.",
      toast_browse_unsupported: "Native picker unavailable — drag & drop files or paste a folder path.",
      toast_sorted_name: "Sorted clips alphabetically.",
      toast_sorted_duration: "Sorted clips shortest first.",
      toast_shuffled: "Shuffled clip order.",
      toast_cleared: "Cleared clip list.",
      toast_loading_music: "Loading music track: {name}...",
      toast_music_ready: "Background music ready ({dur}).",
      toast_music_err: "Failed to load music: {err}",
      toast_music_removed: "Removed background music.",
      toast_output_deleted: "Deleted output file.",
      toast_outputs_err: "Failed to refresh history: {err}",
      toast_render_done: "Compilation rendered successfully!",
      toast_render_err: "Error while rendering compilation.",
      toast_render_cancelled: "Rendering cancelled.",
      toast_poll_err: "Lost connection to render job: {err}",
      err_server: "Server error ({code})",
      err_ffmpeg_generic: "FFmpeg encountered an error.",

      upd_badge_title: "App version — click to check for updates",
      upd_badge_available_title: "New version v{ver} available — click to update",
      upd_modal_title: "Updates",
      upd_status_checking: "Checking for updates...",
      upd_status_up_to_date: "You are up to date",
      upd_status_available: "New version available!",
      upd_status_not_checked: "Not checked yet",
      upd_meta_last_checked: "Last checked: {time}",
      upd_meta_published: "Published: {date}",
      upd_meta_size: "Package size: {size}",
      upd_whats_new: "What's new",
      upd_btn_install: "Update & restart",
      upd_btn_install_git: "Pull (git pull) & restart",
      upd_btn_check: "Check now",
      upd_btn_checking: "Checking...",
      upd_btn_skip: "Skip this version",
      upd_btn_unskip: "Remind me about v{ver}",
      upd_btn_github: "View on GitHub",
      upd_auto_check_label: "Automatically check for updates on startup",
      upd_safety_note: "Your clips, projects (.ecmix), outputs, .venv, and FFmpeg are never touched. Previous code files are backed up to .update_backup/.",
      upd_notice_git_dirty: "Git repository with uncommitted local changes detected. Auto-update is blocked to protect your work — run `git pull` manually.",
      upd_notice_git_clean: "Git developer mode (clean repo on branch {branch}). Updating will run a safe `git pull --ff-only` and restart the app.",
      upd_notice_busy_render: "A video render is in progress — finish or cancel it before updating.",
      upd_notice_busy_lyrics: "AI lyrics transcription is running — wait for it to finish before updating.",
      upd_stage_checking: "Checking latest release...",
      upd_stage_downloading: "Downloading update archive...",
      upd_stage_verifying: "Verifying SHA-256 checksum...",
      upd_stage_extracting: "Extracting update files...",
      upd_stage_staging: "Preparing safe file swap...",
      upd_stage_git_pull: "Pulling changes (git pull --ff-only)...",
      upd_stage_restarting: "Applying files and restarting server...",
      upd_stage_waiting: "Waiting for server to come back online (page will reload automatically)...",
      upd_toast_up_to_date: "You are already on the latest version v{ver}.",
      upd_toast_available: "New version v{ver} is available!",
      upd_toast_skipped: "Notification hidden for version v{ver}.",
      upd_toast_updated: "Updated successfully to v{ver}!",
      upd_toast_pref_saved: "Update check preference saved.",
    },
  };

  function detectInitialLang() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "pl" || saved === "en") return saved;
      const legacy = localStorage.getItem(LEGACY_STORAGE_KEY);
      if (legacy === "pl" || legacy === "en") {
        localStorage.setItem(STORAGE_KEY, legacy);
        return legacy;
      }
    } catch (_) {}
    const nav = (navigator.language || navigator.userLanguage || "en").toLowerCase();
    return nav.startsWith("pl") ? "pl" : "en";
  }

  let currentLang = detectInitialLang();
  const listeners = [];

  function t(key, vars = {}) {
    const pack = DICT[currentLang] || DICT.en;
    let str = pack[key] !== undefined ? pack[key] : DICT.en[key] ?? DICT.pl[key] ?? key;
    for (const [k, v] of Object.entries(vars)) {
      str = str.replaceAll(`{${k}}`, String(v));
    }
    return str;
  }

  function clipWord(n) {
    if (currentLang === "en") {
      return n === 1 ? t("word_clip_1") : t("word_clip_many");
    }
    if (n === 1) return t("word_clip_1");
    const mod10 = n % 10;
    const mod100 = n % 100;
    if (mod10 >= 2 && mod10 <= 4 && !(mod100 >= 12 && mod100 <= 14)) {
      return t("word_clip_few");
    }
    return t("word_clip_many");
  }

  function transitionLabel(id, fallback) {
    return TRANSITION_LABELS[currentLang]?.items?.[id] || fallback || id;
  }

  function transitionGroup(groupKey) {
    return TRANSITION_LABELS[currentLang]?.groups?.[groupKey] || groupKey;
  }

  function formatRenderStage(stageCode, stageParams = {}, fallbackText = "") {
    const params = stageParams || {};
    switch (stageCode) {
      case "starting":
        return t("render_stage_starting");
      case "preparing":
        return t("render_stage_preparing");
      case "lyrics":
        return t("render_stage_lyrics");
      case "fx_clip":
        return t("render_stage_fx_clip", { index: params.index || 1, total: params.total || 1 });
      case "render_single": {
        const count = Number(params.count || 0);
        return t("render_stage_render_single", { count, word: clipWord(count) });
      }
      case "render_batch":
        return t("render_stage_render_batch", {
          step: params.step || 1,
          total_steps: params.total_steps || 1,
          from: params.from || 1,
          to: params.to || 1,
        });
      case "render_final":
        return t("render_stage_render_final", {
          step: params.step || 1,
          total_steps: params.total_steps || 1,
        });
      case "done":
        return t("render_stage_done");
      case "cancelled":
        return t("render_stage_cancelled");
      case "error":
        return t("render_stage_error");
      case "processing":
        return t("render_stage_processing");
      default:
        return params.text || fallbackText || t("render_stage_processing");
    }
  }

  function formatLyricsStage(stageCode, fallbackDetail = "") {
    const key = `lyrics_stage_${stageCode}`;
    const pack = DICT[currentLang] || DICT.en;
    if (pack[key]) return pack[key];
    return fallbackDetail || t("lyrics_btn_detecting");
  }

  function applyStaticTranslations() {
    document.documentElement.lang = currentLang;
    document.title = t("page_title");

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.dataset.i18n;
      if (key) el.textContent = t(key);
    });
    document.querySelectorAll("[data-i18n-html]").forEach((el) => {
      const key = el.dataset.i18nHtml;
      if (key) el.innerHTML = t(key);
    });
    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      const key = el.dataset.i18nTitle;
      if (key) el.title = t(key);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      if (!el.dataset.customPlaceholder) {
        const key = el.dataset.i18nPlaceholder;
        if (key) el.placeholder = t(key);
      }
    });
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.lang === currentLang);
    });
  }

  function setLang(lang) {
    if (lang !== "pl" && lang !== "en") return;
    currentLang = lang;
    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch (_) {}
    applyStaticTranslations();
    listeners.forEach((fn) => {
      try {
        fn(lang);
      } catch (_) {}
    });
  }

  function getLang() {
    return currentLang;
  }

  function onLangChange(fn) {
    listeners.push(fn);
  }

  function locale() {
    return currentLang === "pl" ? "pl-PL" : "en-GB";
  }

  window.I18N = {
    t,
    clipWord,
    transitionLabel,
    transitionGroup,
    formatRenderStage,
    formatLyricsStage,
    applyStaticTranslations,
    setLang,
    getLang,
    onLangChange,
    locale,
  };
})();
