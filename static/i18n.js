(() => {
  "use strict";

  const STORAGE_KEY = "montage_studio_lang";

  const TRANSITION_LABELS = {
    pl: {
      groups: {
        Automatyczne: "Automatyczne",
        Podstawowe: "Podstawowe",
        Przesunięcia: "Przesunięcia",
        Ścieranie: "Ścieranie",
        Odkrywanie: "Odkrywanie",
        Efektowne: "Efektowne",
      },
      items: {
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
        Automatyczne: "Automatic",
        Podstawowe: "Basic",
        Przesunięcia: "Slides",
        Ścieranie: "Wipes",
        Odkrywanie: "Cover & Reveal",
        Efektowne: "Stylized",
      },
      items: {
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
      page_title: "Montaż Kompilacji — FFmpeg Studio",
      app_title: "Montaż Kompilacji",
      app_subtitle: "Masowe łączenie klipów z przejściami i ciągłym podkładem muzycznym",
      ffmpeg_checking: "Sprawdzanie FFmpeg...",
      ffmpeg_ready: "FFmpeg gotowy",
      ffmpeg_missing: "Brak FFmpeg!",
      ffmpeg_path_label: "Ścieżka",
      btn_open_output: "📁 Folder output",
      btn_open_output_title: "Otwórz folder output w Eksploratorze",

      drop_title: "Przeciągnij i upuść przycięte filmy tutaj",
      drop_subtitle: "albo kliknij, aby wybrać wiele plików naraz (MP4, MOV, MKV, WEBM, AVI)",
      btn_pick_videos: "Wybierz pliki",
      upload_label_default: "Przesyłanie klipów...",
      upload_sending: "Przesyłanie {n} plików...",
      upload_analyzing: "Analizowanie klipów i generowanie miniatur...",

      folder_label: "Lub wczytaj cały folder z dysku (bez kopiowania):",
      folder_placeholder: "np. D:\\filmy\\przyciete",
      btn_browse_folder: "📂 Przeglądaj",
      btn_browse_folder_title: "Wybierz folder w oknie systemowym",
      checkbox_subfolders: "Podfoldery",
      checkbox_subfolders_title: "Uwzględnij również podfoldery",
      btn_import_folder: "Wczytaj",
      btn_importing_folder: "Wczytywanie...",

      clips_heading: "Kolejność klipów",
      raw_duration_label: "Suma klipów:",
      est_duration_label: "Szacowana kompilacja:",
      btn_sort_name: "A–Z",
      btn_sort_name_title: "Sortuj po nazwie A–Z",
      btn_sort_duration: "⏱ Czas",
      btn_sort_duration_title: "Sortuj od najkrótszych",
      btn_shuffle: "🎲 Losuj",
      btn_shuffle_title: "Losowo przemieszaj kolejność klipów",
      btn_clear_clips: "🗑 Wyczyść",
      btn_clear_clips_title: "Usuń wszystkie klipy z listy",
      drag_hint_html:
        "Przeciągaj karty za uchwyt <strong>⋮⋮</strong>, aby zmienić kolejność. Kliknij miniaturę, aby zobaczyć podgląd klipu.",
      empty_clips_title: "Lista klipów jest pusta",
      empty_clips_subtitle: "Wrzuć przycięte filmiki metodą Drag & Drop albo wczytaj folder z dysku.",

      clip_drag_title: "Przeciągnij, aby zmienić kolejność",
      clip_preview_title: "Kliknij, aby odtworzyć podgląd klipu",
      clip_has_audio: "🔊 audio",
      clip_no_audio: "🔇 bez audio",
      clip_trans_title: "Opcjonalne inne przejście przed tym klipem",
      clip_trans_global: "Przejście: globalne",
      clip_move_up: "Przesuń w górę",
      clip_move_down: "Przesuń w dół",
      clip_remove: "Usuń z listy",

      result_heading: "✅ Gotowa kompilacja",
      btn_download_mp4: "⬇ Pobierz MP4",
      btn_show_in_folder: "📁 Pokaż w folderze",

      outputs_heading: "📁 Wygenerowane kompilacje",
      btn_refresh: "↻ Odśwież",
      outputs_empty_html:
        "Tutaj pojawią się Twoje zmontowane kompilacje (folder <code>output/</code>).",
      btn_preview: "▶ Podgląd",
      btn_download_title: "Pobierz MP4",
      btn_delete_output_title: "Usuń plik wynikowy",

      music_heading: "🎵 Podkład muzyczny i dźwięk",
      music_tag: "1 ciągła ścieżka",
      music_drop_title: "Wrzuć utwór muzyczny (MP3, WAV, M4A...)",
      music_drop_subtitle: "Zagra jako jeden długi, płynny podkład przez całą kompilację",
      btn_change_music: "Zmień",
      btn_remove_music_title: "Usuń podkład",
      lbl_music_volume: "Głośność podkładu muzycznego",
      lbl_orig_volume: "Głośność oryginalnego audio klipów",
      lbl_sfx_volume: "Głośność dźwięków efektów (SFX)",
      btn_mute_orig: "🔇 Wycisz",
      lbl_music_start: "Start utworu (sek.)",
      lbl_loop_music: "Zapętl muzykę, jeśli film jest dłuższy",
      lbl_music_fade_in: "Fade-in muzyki",
      lbl_music_fade_out: "Fade-out muzyki",

      lyrics_heading: "🎤 Tekst piosenki (Kinetic Lyrics)",
      lyrics_tag: "Auto-sync AI",
      lyrics_enable_label: "Wyświetlaj kinetyczny tekst piosenki na wideo",
      lyrics_lbl_style: "Styl napisów",
      lyrics_lbl_position: "Pozycja na ekranie",
      lyrics_pos_upper: "Góra-środek",
      lyrics_pos_center: "Środek",
      lyrics_pos_lower: "Dół-środek",
      lyrics_lbl_color: "Kolor akcentu / poświaty",
      lyrics_lbl_scale: "Rozmiar tekstu",
      lyrics_lbl_offset: "Przesunięcie (sync)",
      lyrics_lbl_lang: "Język piosenki",
      lyrics_lang_auto: "Auto (wykryj)",
      lyrics_btn_detect: "✨ Wykryj słowa z muzyki",
      lyrics_btn_detecting: "⏳ Rozpoznaję wokal...",
      lyrics_lbl_text: "Słowa / timestampy (opcjonalnie edytuj przed renderem)",
      lyrics_btn_clear: "Wyczyść",
      lyrics_text_placeholder:
        "Zostaw puste dla pełnego Auto-AI z muzyki, kliknij „Wykryj słowa”, albo wklej LRC / format:\n0.50-1.15 | ONE DAY\n1.20-1.90 | YOU'LL LEAVE",
      toast_lyrics_need_music: "Dodaj najpierw podkład muzyczny (MP3/WAV), aby wykryć tekst.",
      toast_lyrics_detected: "Wykryto {n} słów ({lang})! Możesz je poprawić przed renderem.",
      toast_lyrics_empty: "Nie wykryto wokalu w wybranym fragmencie utworu (spróbuj innego startu muzyki).",
      toast_lyrics_err: "Błąd wykrywania tekstu: {err}",

      transitions_heading: "✨ Przejścia wideo (xfade)",
      lbl_default_transition: "Domyślny styl przejścia",
      lbl_transition_duration: "Czas trwania przejścia",
      lbl_video_fade_in: "Fade-in startu filmu",
      lbl_video_fade_out: "Fade-out końca filmu",

      format_heading: "📐 Format obrazu i eksport",
      lbl_resolution: "Rozdzielczość i proporcje",
      res_16_9_1080: "16:9 — Full HD (1920×1080, YouTube)",
      res_16_9_720: "16:9 — HD (1280×720, szybciej)",
      res_9_16_1080: "9:16 — Pionowy Full HD (1080×1920, Reels / Shorts / TikTok)",
      res_9_16_720: "9:16 — Pionowy HD (720×1280, szybciej)",
      res_1_1_1080: "1:1 — Kwadrat (1080×1080)",
      res_auto: "Jak pierwszy klip (Auto)",
      lbl_fit_mode: "Dopasowanie klipów o innych proporcjach",
      fit_blur: "Rozmyte tło",
      fit_crop: "Wypełnij (Crop)",
      fit_pad: "Czarne pasy",
      lbl_fps: "Klatkaż (FPS)",
      fps_24: "24 fps (kinowy)",
      fps_30: "30 fps (standard)",
      fps_60: "60 fps (płynny)",
      lbl_quality: "Jakość / Szybkość",
      quality_fast: "Szybki (CRF 23)",
      quality_balanced: "Zbalansowany (CRF 20)",
      quality_high: "Wysoka jakość (CRF 17)",
      lbl_output_name: "Nazwa pliku wynikowego (opcjonalnie)",
      output_name_placeholder: "kompilacja_automatyczna.mp4",

      btn_render_empty: "🚀 Dodaj klipy, aby rozpocząć",
      btn_render_busy: "⏳ Trwa renderowanie...",
      btn_render_ready: "🚀 Generuj kompilację ({n} {word})",
      word_clip_1: "klip",
      word_clip_few: "klipy",
      word_clip_many: "klipów",
      render_preparing: "Przygotowywanie...",
      render_starting: "Uruchamianie FFmpeg...",
      render_processing: "Przetwarzanie...",
      render_cancelling: "Anulowanie...",
      render_elapsed: "Upłynęło: {s}s",
      render_video_progress: " • Postęp filmu: {cur} / {tot}",
      btn_cancel: "✕ Anuluj",

      modal_default_title: "Podgląd klipu",
      btn_close: "✕ Zamknij",
      clip_fx_btn: "⚡ Efekty",
      clip_fx_btn_count: "⚡ {n} FX",
      clip_fx_btn_title: "Dodaj efekty uderzenia (rozbłysk, shake, fala, slow-mo, SFX)",
      fx_step_prev: "◀ -1 kl.",
      fx_step_next: "+1 kl. ▶",
      fx_view_orig: "Oryginał (ustaw klatkę)",
      fx_view_rendered: "⚡ Podgląd z FX",
      fx_btn_render_preview: "🎬 Podgląd z efektami",
      fx_btn_rendering_preview: "⏳ Renderuję FX...",
      fx_panel_title: "⚡ Efekty uderzenia (Impact FX)",
      fx_point_hint: "Zatrzymaj na klatce uderzenia i kliknij kadr wideo (np. piłkę), aby ustawić środek efektu.",
      fx_lbl_type: "Styl efektu",
      fx_lbl_color: "Kolor rozbłysku / fali",
      fx_btn_center: "⌖ Wyśrodkuj",
      fx_lbl_intensity: "Siła efektu",
      fx_lbl_duration: "Czas trwania",
      fx_lbl_sfx: "Dźwięk uderzenia (SFX)",
      fx_test_sfx_title: "Odsłuchaj wybrany dźwięk SFX",
      fx_add_btn: "⚡ Dodaj efekt na {t}s",
      fx_list_heading: "Efekty na tym klipie",
      fx_list_empty: "Brak efektów. Przewiń do momentu uderzenia i kliknij „Dodaj efekt”.",
      fx_jump_title: "Przejdź do tej sekundy",
      fx_delete_title: "Usuń efekt",
      toast_fx_added: "Dodano efekt na {t}s.",
      toast_fx_removed: "Usunięto efekt.",
      toast_fx_save_err: "Błąd zapisu efektów: {err}",
      toast_fx_preview_ready: "Podgląd z efektami gotowy!",
      toast_fx_preview_empty: "Dodaj najpierw przynajmniej jeden efekt na tym klipie.",
      toast_fx_preview_err: "Błąd generowania podglądu FX: {err}",

      confirm_clear_clips: "Usunąć wszystkie {n} klipów z listy montażu?",
      confirm_delete_output: "Usunąć plik {name}?",

      toast_connect_err: "Nie udało się połączyć z serwerem: {err}",
      toast_save_trans_err: "Błąd zapisu przejścia: {err}",
      toast_save_order_err: "Nie udało się zapisać kolejności: {err}",
      toast_delete_clip_err: "Błąd usuwania klipu: {err}",
      toast_added_clips: "Dodano {n} klipów.",
      toast_skipped_files: "Pominięto {n} plików: {err}",
      toast_upload_err: "Błąd przesyłania: {err}",
      toast_upload_conn_err: "Błąd połączenia podczas przesyłania plików.",
      toast_enter_folder: "Wpisz ścieżkę folderu lub użyj przycisku Przeglądaj.",
      toast_loaded_folder: "Wczytano {n} filmów z folderu.",
      toast_browse_unsupported: "Okno wyboru folderu nie jest wspierane — wklej ścieżkę ręcznie.",
      toast_sorted_name: "Posortowano klipy alfabetycznie.",
      toast_sorted_duration: "Posortowano klipy od najkrótszych.",
      toast_shuffled: "Losowo przemieszano kolejność klipów 🎲",
      toast_cleared: "Wyczyszczono listę klipów.",
      toast_loading_music: "Ładowanie podkładu: {name}...",
      toast_music_ready: "Podkład muzyczny gotowy ({dur}).",
      toast_music_err: "Błąd ładowania muzyki: {err}",
      toast_music_removed: "Usunięto podkład muzyczny.",
      toast_output_deleted: "Usunięto plik wynikowy.",
      toast_outputs_err: "Błąd odświeżania listy: {err}",
      toast_render_done: "Kompilacja została wygenerowana!",
      toast_render_err: "Błąd podczas renderowania kompilacji.",
      toast_render_cancelled: "Renderowanie zostało anulowane.",
      toast_poll_err: "Utracono połączenie z zadaniem: {err}",
      err_server: "Błąd serwera ({code})",
      err_ffmpeg_generic: "Wystąpił błąd FFmpeg.",
    },

    en: {
      page_title: "Video Montage Studio — FFmpeg",
      app_title: "Video Montage Studio",
      app_subtitle: "Batch-merge video clips with smooth transitions and a continuous music track",
      ffmpeg_checking: "Checking FFmpeg...",
      ffmpeg_ready: "FFmpeg ready",
      ffmpeg_missing: "FFmpeg missing!",
      ffmpeg_path_label: "Path",
      btn_open_output: "📁 Output folder",
      btn_open_output_title: "Open output folder in Explorer",

      drop_title: "Drag & drop your trimmed video clips here",
      drop_subtitle: "or click to pick multiple files at once (MP4, MOV, MKV, WEBM, AVI)",
      btn_pick_videos: "Choose files",
      upload_label_default: "Uploading clips...",
      upload_sending: "Uploading {n} files...",
      upload_analyzing: "Analyzing clips and generating thumbnails...",

      folder_label: "Or load an entire local folder from disk (without copying):",
      folder_placeholder: "e.g. D:\\videos\\trimmed",
      btn_browse_folder: "📂 Browse",
      btn_browse_folder_title: "Pick a folder using system dialog",
      checkbox_subfolders: "Subfolders",
      checkbox_subfolders_title: "Include nested subfolders",
      btn_import_folder: "Load",
      btn_importing_folder: "Loading...",

      clips_heading: "Clip timeline",
      raw_duration_label: "Total clips:",
      est_duration_label: "Estimated montage:",
      btn_sort_name: "A–Z",
      btn_sort_name_title: "Sort by name A–Z",
      btn_sort_duration: "⏱ Length",
      btn_sort_duration_title: "Sort shortest first",
      btn_shuffle: "🎲 Shuffle",
      btn_shuffle_title: "Randomly shuffle clip order",
      btn_clear_clips: "🗑 Clear",
      btn_clear_clips_title: "Remove all clips from list",
      drag_hint_html:
        "Drag cards by the <strong>⋮⋮</strong> handle to reorder. Click any thumbnail to preview the clip.",
      empty_clips_title: "Clip list is empty",
      empty_clips_subtitle: "Drop your trimmed videos above or import a local folder from disk.",

      clip_drag_title: "Drag to reorder",
      clip_preview_title: "Click to preview clip",
      clip_has_audio: "🔊 audio",
      clip_no_audio: "🔇 no audio",
      clip_trans_title: "Optional custom transition before this clip",
      clip_trans_global: "Transition: global",
      clip_move_up: "Move up",
      clip_move_down: "Move down",
      clip_remove: "Remove from list",

      result_heading: "✅ Finished compilation",
      btn_download_mp4: "⬇ Download MP4",
      btn_show_in_folder: "📁 Show in folder",

      outputs_heading: "📁 Rendered compilations",
      btn_refresh: "↻ Refresh",
      outputs_empty_html:
        "Your rendered compilations will appear here (<code>output/</code> folder).",
      btn_preview: "▶ Preview",
      btn_download_title: "Download MP4",
      btn_delete_output_title: "Delete output file",

      music_heading: "🎵 Background music & audio",
      music_tag: "1 continuous track",
      music_drop_title: "Drop a music track (MP3, WAV, M4A...)",
      music_drop_subtitle: "Plays as one continuous soundtrack across the entire compilation",
      btn_change_music: "Change",
      btn_remove_music_title: "Remove music",
      lbl_music_volume: "Background music volume",
      lbl_orig_volume: "Original clip audio volume",
      lbl_sfx_volume: "Impact SFX volume",
      btn_mute_orig: "🔇 Mute",
      lbl_music_start: "Track start (sec.)",
      lbl_loop_music: "Loop music if video is longer",
      lbl_music_fade_in: "Music fade-in",
      lbl_music_fade_out: "Music fade-out",

      lyrics_heading: "🎤 Song Lyrics (Kinetic Text)",
      lyrics_tag: "AI Auto-sync",
      lyrics_enable_label: "Display kinetic song lyrics on video",
      lyrics_lbl_style: "Lyrics style",
      lyrics_lbl_position: "Screen position",
      lyrics_pos_upper: "Upper-center",
      lyrics_pos_center: "Center",
      lyrics_pos_lower: "Lower-center",
      lyrics_lbl_color: "Accent / glow color",
      lyrics_lbl_scale: "Text size",
      lyrics_lbl_offset: "Timing offset (sync)",
      lyrics_lbl_lang: "Song language",
      lyrics_lang_auto: "Auto-detect",
      lyrics_btn_detect: "✨ Detect lyrics from music",
      lyrics_btn_detecting: "⏳ Transcribing vocals...",
      lyrics_lbl_text: "Lyrics / timestamps (optional edit before render)",
      lyrics_btn_clear: "Clear",
      lyrics_text_placeholder:
        "Leave empty for automatic AI sync from music, click 'Detect lyrics', or paste LRC / format:\n0.50-1.15 | ONE DAY\n1.20-1.90 | YOU'LL LEAVE",
      toast_lyrics_need_music: "Upload a background music track first to detect lyrics.",
      toast_lyrics_detected: "Detected {n} words ({lang})! You can tweak them before rendering.",
      toast_lyrics_empty: "No vocals detected in this music segment (try a different track start).",
      toast_lyrics_err: "Lyrics detection error: {err}",

      transitions_heading: "✨ Video transitions (xfade)",
      lbl_default_transition: "Default transition style",
      lbl_transition_duration: "Transition duration",
      lbl_video_fade_in: "Video fade-in (start)",
      lbl_video_fade_out: "Video fade-out (end)",

      format_heading: "📐 Video format & export",
      lbl_resolution: "Resolution & aspect ratio",
      res_16_9_1080: "16:9 — Full HD (1920×1080, YouTube)",
      res_16_9_720: "16:9 — HD (1280×720, faster)",
      res_9_16_1080: "9:16 — Vertical Full HD (1080×1920, Reels / Shorts / TikTok)",
      res_9_16_720: "9:16 — Vertical HD (720×1280, faster)",
      res_1_1_1080: "1:1 — Square (1080×1080)",
      res_auto: "Match first clip (Auto)",
      lbl_fit_mode: "Fit mode for mixed aspect ratios",
      fit_blur: "Blurred BG",
      fit_crop: "Fill (Crop)",
      fit_pad: "Black bars",
      lbl_fps: "Frame rate (FPS)",
      fps_24: "24 fps (cinematic)",
      fps_30: "30 fps (standard)",
      fps_60: "60 fps (smooth)",
      lbl_quality: "Quality / Speed",
      quality_fast: "Fast (CRF 23)",
      quality_balanced: "Balanced (CRF 20)",
      quality_high: "High quality (CRF 17)",
      lbl_output_name: "Output filename (optional)",
      output_name_placeholder: "compilation_auto.mp4",

      btn_render_empty: "🚀 Add clips to get started",
      btn_render_busy: "⏳ Rendering...",
      btn_render_ready: "🚀 Render compilation ({n} {word})",
      word_clip_1: "clip",
      word_clip_few: "clips",
      word_clip_many: "clips",
      render_preparing: "Preparing...",
      render_starting: "Starting FFmpeg...",
      render_processing: "Processing...",
      render_cancelling: "Cancelling...",
      render_elapsed: "Elapsed: {s}s",
      render_video_progress: " • Video progress: {cur} / {tot}",
      btn_cancel: "✕ Cancel",

      modal_default_title: "Clip preview",
      btn_close: "✕ Close",
      clip_fx_btn: "⚡ Effects",
      clip_fx_btn_count: "⚡ {n} FX",
      clip_fx_btn_title: "Add impact effects (lens flare, shake, shockwave, slow-mo, SFX)",
      fx_step_prev: "◀ -1 fr",
      fx_step_next: "+1 fr ▶",
      fx_view_orig: "Original (pick frame)",
      fx_view_rendered: "⚡ FX Preview",
      fx_btn_render_preview: "🎬 Preview with FX",
      fx_btn_rendering_preview: "⏳ Rendering FX...",
      fx_panel_title: "⚡ Impact Effects (FX)",
      fx_point_hint: "Pause on the hit frame and click anywhere on the video (e.g. the ball) to aim the effect.",
      fx_lbl_type: "Effect style",
      fx_lbl_color: "Flare / shockwave color",
      fx_btn_center: "⌖ Center",
      fx_lbl_intensity: "Intensity",
      fx_lbl_duration: "Duration",
      fx_lbl_sfx: "Impact sound (SFX)",
      fx_test_sfx_title: "Audition selected SFX",
      fx_add_btn: "⚡ Add effect at {t}s",
      fx_list_heading: "Effects on this clip",
      fx_list_empty: "No effects yet. Seek to the impact frame and click 'Add effect'.",
      fx_jump_title: "Jump to timestamp",
      fx_delete_title: "Remove effect",
      toast_fx_added: "Added effect at {t}s.",
      toast_fx_removed: "Removed effect.",
      toast_fx_save_err: "Failed to save effects: {err}",
      toast_fx_preview_ready: "FX preview ready!",
      toast_fx_preview_empty: "Add at least one effect to this clip first.",
      toast_fx_preview_err: "Failed to render FX preview: {err}",

      confirm_clear_clips: "Remove all {n} clips from the timeline?",
      confirm_delete_output: "Delete file {name}?",

      toast_connect_err: "Failed to connect to server: {err}",
      toast_save_trans_err: "Failed to save transition: {err}",
      toast_save_order_err: "Failed to save clip order: {err}",
      toast_delete_clip_err: "Failed to remove clip: {err}",
      toast_added_clips: "Added {n} clip(s).",
      toast_skipped_files: "Skipped {n} file(s): {err}",
      toast_upload_err: "Upload error: {err}",
      toast_upload_conn_err: "Connection error while uploading files.",
      toast_enter_folder: "Enter a folder path or use the Browse button.",
      toast_loaded_folder: "Loaded {n} video(s) from folder.",
      toast_browse_unsupported: "Folder picker is unavailable — please paste the path manually.",
      toast_sorted_name: "Sorted clips alphabetically.",
      toast_sorted_duration: "Sorted clips shortest first.",
      toast_shuffled: "Shuffled clip order 🎲",
      toast_cleared: "Cleared clip list.",
      toast_loading_music: "Loading music track: {name}...",
      toast_music_ready: "Background music ready ({dur}).",
      toast_music_err: "Failed to load music: {err}",
      toast_music_removed: "Removed background music.",
      toast_output_deleted: "Deleted output file.",
      toast_outputs_err: "Failed to refresh outputs: {err}",
      toast_render_done: "Compilation rendered successfully!",
      toast_render_err: "Error while rendering compilation.",
      toast_render_cancelled: "Rendering cancelled.",
      toast_poll_err: "Lost connection to render job: {err}",
      err_server: "Server error ({code})",
      err_ffmpeg_generic: "FFmpeg encountered an error.",
    },
  };

  function detectInitialLang() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "pl" || saved === "en") return saved;
    } catch (_) {}
    const nav = (navigator.language || navigator.userLanguage || "en").toLowerCase();
    return nav.startsWith("pl") ? "pl" : "en";
  }

  let currentLang = detectInitialLang();

  function t(key, vars = {}) {
    const pack = DICT[currentLang] || DICT.en;
    let str = pack[key] ?? DICT.pl[key] ?? key;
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

  function translateStage(stageText) {
    if (!stageText || currentLang === "pl") return stageText;
    let m;
    if (stageText.startsWith("Uruchamianie FFmpeg")) return "Starting FFmpeg...";
    if (stageText.startsWith("Przygotowywanie")) return "Preparing...";
    if (stageText.startsWith("Gotowe") || stageText.startsWith("Kompilacja gotowa")) return "Compilation ready!";
    if (stageText.startsWith("Błąd renderowania")) return "Render failed";
    if (stageText.includes("anulowane")) return "Rendering cancelled by user.";
    if (stageText.startsWith("Generowanie kinetycznych napisów")) return "Generating kinetic song lyrics...";
    m = stageText.match(/^Nakładanie efektów FX na klip (\d+)\/(\d+)\.\.\.$/);
    if (m) return `Applying Impact FX to clip ${m[1]}/${m[2]}...`;
    m = stageText.match(/^Renderowanie kompilacji \((\d+) klipów\)\.\.\.$/);
    if (m) return `Rendering compilation (${m[1]} ${Number(m[1]) === 1 ? "clip" : "clips"})...`;
    m = stageText.match(/^Etap (\d+)\/(\d+): łączenie paczki klipów (\d+)[–-](\d+)\.\.\.$/);
    if (m) return `Step ${m[1]}/${m[2]}: merging clip batch ${m[3]}–${m[4]}...`;
    m = stageText.match(/^Etap (\d+)\/(\d+): finalny montaż/);
    if (m) return `Step ${m[1]}/${m[2]}: final montage & music mix...`;
    return stageText;
  }

  function applyStaticTranslations() {
    document.documentElement.lang = currentLang;
    document.title = t("page_title");

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-html]").forEach((el) => {
      el.innerHTML = t(el.dataset.i18nHtml);
    });
    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      el.title = t(el.dataset.i18nTitle);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      if (!el.dataset.customPlaceholder) {
        el.placeholder = t(el.dataset.i18nPlaceholder);
      }
    });
  }

  function setLang(lang) {
    if (lang !== "pl" && lang !== "en") return;
    currentLang = lang;
    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch (_) {}
    applyStaticTranslations();
  }

  function getLang() {
    return currentLang;
  }

  function locale() {
    return currentLang === "pl" ? "pl-PL" : "en-GB";
  }

  window.I18N = {
    t,
    clipWord,
    transitionLabel,
    transitionGroup,
    translateStage,
    applyStaticTranslations,
    setLang,
    getLang,
    locale,
  };
})();
