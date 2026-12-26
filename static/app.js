(() => {
  "use strict";

  const {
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
  } = window.I18N;

  const VIDEO_EXTS = new Set([".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".ts", ".mts", ".m2ts", ".wmv", ".flv"]);
  const AUDIO_EXTS = new Set([".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma"]);

  const SVG_ICONS = {
    play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>',
    bolt: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
    up: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 15l-6-6-6 6"/></svg>',
    down: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9l6 6 6-6"/></svg>',
    close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg>',
    download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3"/></svg>',
  };

  const state = {
    clips: [],
    music: null,
    transitions: [],
    effectPresets: [],
    effectColors: [],
    sfxPresets: [],
    lyricsStyles: [],
    lyricsColors: [],
    lyricsPosition: "upper",
    lyricsAccentColor: "cyan",
    outputs: [],
    fitMode: "blur",
    renderingJobId: null,
    pollTimer: null,
    lyricsJobId: null,
    lyricsPollTimer: null,
    dragSrcIndex: null,
    ffmpegInfo: null,
    hwEncoder: null,
    latestHandoff: null,
    loadedHandoffDir: null,
    lastResult: null,
    isPickingDialog: false,
    isApplyingAutoFx: false,
    isAnalyzingRhythm: false,
    rhythmDrops: null,
    rhythmBpm: null,
    rhythmDropIdx: -1,
    autosaveTimer: null,
    isApplyingRecipe: false,
    // Modal FX state
    modalClipId: null,
    pendingModalSeekTime: null,
    fxTargetX: 0.5,
    fxTargetY: 0.5,
    fxSelectedColor: "gold",
    fxPreviewUrl: null,
    fxRenderedSignature: null,
    fxRenderingPreview: false,
    fxViewMode: "orig", // "orig" | "rendered"
    sfxAudioPlayer: new Audio(),
  };

  const $ = (id) => document.getElementById(id);

  const els = {
    langSwitch: $("langSwitch"),
    ffmpegBadge: $("ffmpegBadge"),
    ffmpegBadgeText: $("ffmpegBadgeText"),
    hwEncoderBadge: $("hwEncoderBadge"),
    footerEncoderLabel: $("footerEncoderLabel"),
    btnTopAddFiles: $("btnTopAddFiles"),
    btnTopAddFolder: $("btnTopAddFolder"),
    btnTopLoadHandoff: $("btnTopLoadHandoff"),
    btnTopLoadHandoffText: $("btnTopLoadHandoffText"),
    btnOpenProject: $("btnOpenProject"),
    btnSaveProject: $("btnSaveProject"),
    btnOpenHistory: $("btnOpenHistory"),
    btnOpenOutput: $("btnOpenOutput"),
    outputsCountBadge: $("outputsCountBadge"),

    videoFileInput: $("videoFileInput"),
    musicFileInput: $("musicFileInput"),
    uploadProgressWrap: $("uploadProgressWrap"),
    uploadProgressLabel: $("uploadProgressLabel"),
    uploadProgressPct: $("uploadProgressPct"),
    uploadProgressBar: $("uploadProgressBar"),

    emptyStage: $("emptyStage"),
    videoDropzone: $("videoDropzone"),
    btnHeroAddFiles: $("btnHeroAddFiles"),
    btnHeroAddFolder: $("btnHeroAddFolder"),
    btnHeroLoadHandoff: $("btnHeroLoadHandoff"),
    btnHeroLoadHandoffText: $("btnHeroLoadHandoffText"),
    folderPathInput: $("folderPathInput"),
    folderRecursive: $("folderRecursive"),
    btnImportFolder: $("btnImportFolder"),

    clipsStage: $("clipsStage"),
    clipCountBadge: $("clipCountBadge"),
    rawDurationText: $("rawDurationText"),
    estDurationText: $("estDurationText"),
    btnAutoFxPeaks: $("btnAutoFxPeaks"),
    btnSortName: $("btnSortName"),
    btnSortDuration: $("btnSortDuration"),
    btnShuffle: $("btnShuffle"),
    btnClearClips: $("btnClearClips"),
    btnClearClipsText: $("btnClearClipsText"),
    dragHint: $("dragHint"),
    clipsList: $("clipsList"),

    resultCard: $("resultCard"),
    resultMetaText: $("resultMetaText"),
    resultVideo: $("resultVideo"),
    btnDownloadResult: $("btnDownloadResult"),
    btnOpenResultFolder: $("btnOpenResultFolder"),
    btnDismissResult: $("btnDismissResult"),

    musicDropzone: $("musicDropzone"),
    musicEmptyView: $("musicEmptyView"),
    musicLoadedView: $("musicLoadedView"),
    btnPickMusic: $("btnPickMusic"),
    musicFileName: $("musicFileName"),
    musicFileMeta: $("musicFileMeta"),
    musicAudioPreview: $("musicAudioPreview"),
    btnChangeMusic: $("btnChangeMusic"),
    btnRemoveMusic: $("btnRemoveMusic"),
    musicSettingsGroup: $("musicSettingsGroup"),

    musicVolumeSlider: $("musicVolumeSlider"),
    musicVolumeVal: $("musicVolumeVal"),
    origVolumeSlider: $("origVolumeSlider"),
    origVolumeVal: $("origVolumeVal"),
    sfxVolumeGroup: $("sfxVolumeGroup"),
    sfxVolumeSlider: $("sfxVolumeSlider"),
    sfxVolumeVal: $("sfxVolumeVal"),
    btnMuteOrig: $("btnMuteOrig"),
    btnLowOrig: $("btnLowOrig"),
    btnFullOrig: $("btnFullOrig"),
    musicStartInput: $("musicStartInput"),
    btnStartAtDrop: $("btnStartAtDrop"),
    btnStartAtDropText: $("btnStartAtDropText"),
    loopMusicCheck: $("loopMusicCheck"),
    musicFadeInSlider: $("musicFadeInSlider"),
    musicFadeInVal: $("musicFadeInVal"),
    musicFadeOutSlider: $("musicFadeOutSlider"),
    musicFadeOutVal: $("musicFadeOutVal"),
    smartDuckingCheck: $("smartDuckingCheck"),
    normalizeClipAudioCheck: $("normalizeClipAudioCheck"),

    lyricsEnabledCheck: $("lyricsEnabledCheck"),
    lyricsOptionsWrap: $("lyricsOptionsWrap"),
    lyricsStyleSelect: $("lyricsStyleSelect"),
    lyricsStyleDesc: $("lyricsStyleDesc"),
    lyricsPosGroup: $("lyricsPosGroup"),
    lyricsColorSwatches: $("lyricsColorSwatches"),
    lyricsScaleSlider: $("lyricsScaleSlider"),
    lyricsScaleVal: $("lyricsScaleVal"),
    lyricsOffsetSlider: $("lyricsOffsetSlider"),
    lyricsOffsetVal: $("lyricsOffsetVal"),
    lyricsLangSelect: $("lyricsLangSelect"),
    btnDetectLyrics: $("btnDetectLyrics"),
    btnDetectLyricsText: $("btnDetectLyricsText"),
    lyricsProgressWrap: $("lyricsProgressWrap"),
    lyricsProgressStage: $("lyricsProgressStage"),
    lyricsProgressPct: $("lyricsProgressPct"),
    lyricsProgressBar: $("lyricsProgressBar"),
    btnClearLyricsText: $("btnClearLyricsText"),
    lyricsTextInput: $("lyricsTextInput"),

    transitionSelect: $("transitionSelect"),
    transitionDurationSlider: $("transitionDurationSlider"),
    transitionDurationVal: $("transitionDurationVal"),
    transitionWhooshWrap: $("transitionWhooshWrap"),
    transitionWhooshCheck: $("transitionWhooshCheck"),
    beatSyncWrap: $("beatSyncWrap"),
    beatSyncCheck: $("beatSyncCheck"),
    videoFadeInSlider: $("videoFadeInSlider"),
    videoFadeInVal: $("videoFadeInVal"),
    videoFadeOutSlider: $("videoFadeOutSlider"),
    videoFadeOutVal: $("videoFadeOutVal"),

    resolutionSelect: $("resolutionSelect"),
    fitModeGroup: $("fitModeGroup"),
    fpsSelect: $("fpsSelect"),
    qualitySelect: $("qualitySelect"),
    outputNameInput: $("outputNameInput"),

    footerSummaryText: $("footerSummaryText"),
    btnRender: $("btnRender"),
    btnRenderText: $("btnRenderText"),
    renderProgressBox: $("renderProgressBox"),
    renderStageText: $("renderStageText"),
    renderPctText: $("renderPctText"),
    renderProgressBar: $("renderProgressBar"),
    renderTimeText: $("renderTimeText"),
    btnCancelRender: $("btnCancelRender"),
    renderErrorBox: $("renderErrorBox"),

    dragOverlay: $("dragOverlay"),

    previewModal: $("previewModal"),
    modalBackdrop: $("modalBackdrop"),
    modalContent: $("modalContent"),
    modalBodyGrid: $("modalBodyGrid"),
    modalTitle: $("modalTitle"),
    modalSubtitle: $("modalSubtitle"),
    modalVideoWrap: $("modalVideoWrap"),
    modalVideo: $("modalVideo"),
    btnCloseModal: $("btnCloseModal"),

    fxTargetOverlay: $("fxTargetOverlay"),
    fxReticle: $("fxReticle"),
    fxTransportBar: $("fxTransportBar"),
    btnStepBackBig: $("btnStepBackBig"),
    btnStepBackFrame: $("btnStepBackFrame"),
    btnStepPlayPause: $("btnStepPlayPause"),
    btnStepFwdFrame: $("btnStepFwdFrame"),
    btnStepFwdBig: $("btnStepFwdBig"),
    fxCurrentTimeBadge: $("fxCurrentTimeBadge"),
    fxTimelineWrap: $("fxTimelineWrap"),
    fxTimelineTrack: $("fxTimelineTrack"),
    fxTimelinePlayhead: $("fxTimelinePlayhead"),
    fxTimelineMarkers: $("fxTimelineMarkers"),
    fxPreviewBar: $("fxPreviewBar"),
    btnFxViewOrig: $("btnFxViewOrig"),
    btnFxViewRendered: $("btnFxViewRendered"),
    btnFxViewRenderedText: $("btnFxViewRenderedText"),
    fxEditorPanel: $("fxEditorPanel"),
    fxPointCoords: $("fxPointCoords"),
    fxPointHint: $("fxPointHint"),
    fxTypeSelect: $("fxTypeSelect"),
    fxTypeDesc: $("fxTypeDesc"),
    fxColorGroup: $("fxColorGroup"),
    fxColorSwatches: $("fxColorSwatches"),
    btnFxCenterPoint: $("btnFxCenterPoint"),
    fxIntensitySlider: $("fxIntensitySlider"),
    fxIntensityVal: $("fxIntensityVal"),
    fxDurationSlider: $("fxDurationSlider"),
    fxDurationVal: $("fxDurationVal"),
    fxSfxSelect: $("fxSfxSelect"),
    btnTestSfx: $("btnTestSfx"),
    btnAddEffect: $("btnAddEffect"),
    btnAddEffectText: $("btnAddEffectText"),
    fxListCount: $("fxListCount"),
    fxListItems: $("fxListItems"),

    outputsModal: $("outputsModal"),
    outputsBackdrop: $("outputsBackdrop"),
    outputsModalCountBadge: $("outputsModalCountBadge"),
    btnRefreshOutputs: $("btnRefreshOutputs"),
    btnCloseOutputs: $("btnCloseOutputs"),
    outputsList: $("outputsList"),

    toastContainer: $("toastContainer"),
  };

  // ── Helpers ────────────────────────────────────────────────────────────────

  function formatDuration(sec) {
    if (!Number.isFinite(sec) || sec < 0) return "0:00";
    const total = Math.floor(sec);
    const hrs = Math.floor(total / 3600);
    const mins = Math.floor((total % 3600) / 60);
    const rem = total % 60;
    const dec = sec < 60 && sec > 0 ? `.${Math.floor((sec - total) * 10)}` : "";
    if (hrs > 0) {
      return `${hrs}:${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
    }
    return `${mins}:${String(rem).padStart(2, "0")}${dec}`;
  }

  function formatSize(bytes) {
    if (!bytes) return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    let i = 0;
    let val = bytes;
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i++;
    }
    return `${val.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
  }

  function formatDate(ts) {
    return new Date(ts * 1000).toLocaleString(locale(), {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fileExt(name) {
    const idx = String(name || "").lastIndexOf(".");
    return idx >= 0 ? name.slice(idx).toLowerCase() : "";
  }

  function toast(msg, type = "info") {
    const el = document.createElement("div");
    el.className = `toast ${type === "ok" ? "toast-ok" : type === "err" ? "toast-err" : ""}`;
    el.textContent = msg;
    els.toastContainer.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(8px)";
      el.style.transition = "all 0.2s ease";
      setTimeout(() => el.remove(), 220);
    }, 3600);
  }

  async function apiJson(url, options = {}) {
    const resp = await fetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || t("err_server", { code: resp.status }));
    }
    return data;
  }

  // Two-step inline confirmation (zero window.confirm popups)
  function armInlineConfirm(btn, labelEl, normalTextFn, confirmTextFn, onConfirm) {
    if (btn.dataset.confirmArmed === "1") {
      clearTimeout(Number(btn.dataset.confirmTimer || 0));
      btn.dataset.confirmArmed = "0";
      btn.classList.remove("btn-confirm-armed");
      if (labelEl) labelEl.textContent = normalTextFn();
      onConfirm();
      return;
    }
    btn.dataset.confirmArmed = "1";
    btn.classList.add("btn-confirm-armed");
    if (labelEl) labelEl.textContent = confirmTextFn();
    const timer = setTimeout(() => {
      btn.dataset.confirmArmed = "0";
      btn.classList.remove("btn-confirm-armed");
      if (labelEl) labelEl.textContent = normalTextFn();
    }, 3000);
    btn.dataset.confirmTimer = String(timer);
  }

  // ── Status & Encoder Badges ────────────────────────────────────────────────

  function shortEncoderTag(hw) {
    if (!hw || !hw.encoder) return "CPU";
    const enc = String(hw.encoder).toLowerCase();
    if (enc.includes("nvenc")) return "NVENC";
    if (enc.includes("qsv")) return "QSV";
    if (enc.includes("amf")) return "AMF";
    return "CPU";
  }

  function renderFfmpegBadge() {
    if (!state.ffmpegInfo) return;
    els.ffmpegBadge.classList.remove("ok", "error");
    if (state.ffmpegInfo.ok) {
      els.ffmpegBadge.classList.add("ok");
      els.ffmpegBadgeText.textContent = t("ffmpeg_ready");
      els.ffmpegBadge.title = `${state.ffmpegInfo.version}\n${t("ffmpeg_path_label")}: ${state.ffmpegInfo.path}`;
    } else if (state.ffmpegInfo.offline) {
      els.ffmpegBadge.classList.add("error");
      els.ffmpegBadgeText.textContent = t("ffmpeg_offline");
      els.ffmpegBadge.title = state.ffmpegInfo.version || "";
    } else {
      els.ffmpegBadge.classList.add("error");
      els.ffmpegBadgeText.textContent = t("ffmpeg_missing");
      els.ffmpegBadge.title = state.ffmpegInfo.version || "";
    }

    if (state.hwEncoder) {
      const tag = shortEncoderTag(state.hwEncoder);
      const isHw = Boolean(state.hwEncoder.is_hw);
      const tooltip = t("encoder_tooltip", { name: state.hwEncoder.name || tag });
      els.hwEncoderBadge.textContent = tag;
      els.hwEncoderBadge.title = tooltip;
      els.hwEncoderBadge.classList.toggle("is-hw", isHw);
      els.hwEncoderBadge.classList.remove("hidden");

      els.footerEncoderLabel.textContent = tag;
      els.footerEncoderLabel.title = tooltip;
      els.footerEncoderLabel.classList.toggle("is-hw", isHw);
    }
  }

  function renderResultMeta() {
    const r = state.lastResult;
    if (!r) return;
    els.resultMetaText.textContent = `${r.filename} • ${r.width}×${r.height} • ${formatDuration(
      r.duration
    )} • ${formatSize(r.size)} • ${r.clips_count} ${clipWord(r.clips_count)}`;
  }

  // ── Visibility & Progressive Disclosure ────────────────────────────────────

  function syncWorkspaceVisibility() {
    const hasClips = state.clips.length > 0;
    els.emptyStage.classList.toggle("hidden", hasClips);
    els.clipsStage.classList.toggle("hidden", !hasClips);
  }

  function syncSfxVisibility() {
    const hasAnyFx = state.clips.some((c) => (c.effects || []).length > 0);
    els.sfxVolumeGroup.classList.toggle("hidden", !hasAnyFx);
  }

  function syncAutoFxButton() {
    const hasAnyPeak = state.clips.some((c) => c.action_peak_sec !== null && c.action_peak_sec !== undefined);
    els.btnAutoFxPeaks.classList.toggle("hidden", !hasAnyPeak);
    els.btnAutoFxPeaks.disabled = state.isApplyingAutoFx;
  }

  function syncHandoffButtons() {
    const h = state.latestHandoff;
    const isAvailable = Boolean(h && h.available && h.output_dir && Number(h.clip_count) > 0);
    const alreadyLoaded =
      isAvailable &&
      state.loadedHandoffDir &&
      state.loadedHandoffDir.toLowerCase() === String(h.output_dir).toLowerCase();
    const show = isAvailable && !alreadyLoaded;

    els.btnTopLoadHandoff.classList.toggle("hidden", !show);
    els.btnHeroLoadHandoff.classList.toggle("hidden", !show);
    if (show) {
      const label = t("btn_load_handoff", { n: h.clip_count });
      els.btnTopLoadHandoffText.textContent = label;
      els.btnHeroLoadHandoffText.textContent = label;
    }
  }

  function syncTransitionWhooshVisibility() {
    const isNone = els.transitionSelect.value === "none";
    els.transitionWhooshWrap.classList.toggle("hidden", isNone);
  }

  function syncBeatSyncVisibility() {
    const hasMusic = Boolean(state.music);
    els.beatSyncWrap.classList.toggle("hidden", !hasMusic);
  }

  function resetRhythmCache() {
    state.rhythmDrops = null;
    state.rhythmBpm = null;
    state.rhythmDropIdx = -1;
  }

  // ── Living Edit Recipe (.ecmix) State Sync & Background Auto-Save ──────────

  function collectProjectState() {
    return {
      music: {
        volume: (parseFloat(els.musicVolumeSlider.value) || 0) / 100,
        start: Math.max(0, parseFloat(els.musicStartInput.value) || 0),
        loop: Boolean(els.loopMusicCheck.checked),
        fade_in: parseFloat(els.musicFadeInSlider.value) || 0,
        fade_out: parseFloat(els.musicFadeOutSlider.value) || 0,
      },
      settings: {
        transition: els.transitionSelect.value || "random",
        transition_duration: parseFloat(els.transitionDurationSlider.value) || 0.7,
        transition_whoosh: Boolean(els.transitionWhooshCheck?.checked),
        beat_sync: Boolean(els.beatSyncCheck?.checked),
        orig_audio_volume: (parseFloat(els.origVolumeSlider.value) || 0) / 100,
        smart_audio_ducking: Boolean(els.smartDuckingCheck?.checked),
        normalize_clip_audio: Boolean(els.normalizeClipAudioCheck?.checked),
        sfx_volume: (parseFloat(els.sfxVolumeSlider.value) || 0) / 100,
        resolution_preset: els.resolutionSelect.value || "16:9_1080",
        fit_mode: state.fitMode || "blur",
        fps: parseInt(els.fpsSelect.value, 10) || 30,
        quality: els.qualitySelect.value || "balanced",
        video_fade_in: parseFloat(els.videoFadeInSlider.value) || 0,
        video_fade_out: parseFloat(els.videoFadeOutSlider.value) || 0,
        output_name: (els.outputNameInput.value || "").trim(),
      },
      lyrics: {
        enabled: Boolean(els.lyricsEnabledCheck?.checked),
        style: els.lyricsStyleSelect?.value || "text_cutout",
        position: state.lyricsPosition || "upper",
        accent_color: state.lyricsAccentColor || "cyan",
        scale: parseFloat(els.lyricsScaleSlider?.value) || 1.0,
        offset: parseFloat(els.lyricsOffsetSlider?.value) || 0.0,
        language: els.lyricsLangSelect?.value || null,
        model_size: "auto",
        text: els.lyricsTextInput?.value || "",
        cues: [],
      },
    };
  }

  function scheduleProjectAutosave() {
    if (state.isApplyingRecipe) return;
    if (state.autosaveTimer) clearTimeout(state.autosaveTimer);
    state.autosaveTimer = setTimeout(() => {
      state.autosaveTimer = null;
      const payload = collectProjectState();
      fetch("/api/project/autosave", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).catch(() => {});
    }, 800);
  }

  function applyProjectSettingsToUI(settings, lyrics, musicCfg) {
    state.isApplyingRecipe = true;
    try {
      const s = settings && typeof settings === "object" ? settings : {};
      const l = lyrics && typeof lyrics === "object" ? lyrics : {};
      const m = musicCfg && typeof musicCfg === "object" ? musicCfg : {};

      const setSlider = (slider, labelEl, val, suffix) => {
        if (slider && labelEl && Number.isFinite(Number(val))) {
          slider.value = String(val);
          labelEl.textContent = `${slider.value}${suffix}`;
        }
      };

      if (m.volume !== undefined) setSlider(els.musicVolumeSlider, els.musicVolumeVal, Math.round(Number(m.volume) * 100), "%");
      if (m.start !== undefined && Number.isFinite(Number(m.start))) els.musicStartInput.value = String(m.start);
      if (typeof m.loop === "boolean") els.loopMusicCheck.checked = m.loop;
      if (m.fade_in !== undefined) setSlider(els.musicFadeInSlider, els.musicFadeInVal, Number(m.fade_in), "s");
      if (m.fade_out !== undefined) setSlider(els.musicFadeOutSlider, els.musicFadeOutVal, Number(m.fade_out), "s");

      if (s.transition && els.transitionSelect.querySelector(`option[value="${s.transition}"]`)) {
        els.transitionSelect.value = s.transition;
      }
      if (s.transition_duration !== undefined) {
        setSlider(els.transitionDurationSlider, els.transitionDurationVal, Number(s.transition_duration), "s");
      }
      if (typeof s.transition_whoosh === "boolean") els.transitionWhooshCheck.checked = s.transition_whoosh;
      if (typeof s.beat_sync === "boolean") els.beatSyncCheck.checked = s.beat_sync;
      if (s.orig_audio_volume !== undefined) {
        setSlider(els.origVolumeSlider, els.origVolumeVal, Math.round(Number(s.orig_audio_volume) * 100), "%");
      }
      if (typeof s.smart_audio_ducking === "boolean") els.smartDuckingCheck.checked = s.smart_audio_ducking;
      if (typeof s.normalize_clip_audio === "boolean") els.normalizeClipAudioCheck.checked = s.normalize_clip_audio;
      if (s.sfx_volume !== undefined) {
        setSlider(els.sfxVolumeSlider, els.sfxVolumeVal, Math.round(Number(s.sfx_volume) * 100), "%");
      }
      if (s.resolution_preset && els.resolutionSelect.querySelector(`option[value="${s.resolution_preset}"]`)) {
        els.resolutionSelect.value = s.resolution_preset;
      }
      if (s.fit_mode) {
        const matchBtn = els.fitModeGroup.querySelector(`.seg-btn[data-fit="${s.fit_mode}"]`);
        if (matchBtn) {
          els.fitModeGroup.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
          matchBtn.classList.add("active");
          state.fitMode = s.fit_mode;
        }
      }
      if (s.fps && els.fpsSelect.querySelector(`option[value="${s.fps}"]`)) {
        els.fpsSelect.value = String(s.fps);
      }
      if (s.quality && els.qualitySelect.querySelector(`option[value="${s.quality}"]`)) {
        els.qualitySelect.value = s.quality;
      }
      if (s.video_fade_in !== undefined) setSlider(els.videoFadeInSlider, els.videoFadeInVal, Number(s.video_fade_in), "s");
      if (s.video_fade_out !== undefined) setSlider(els.videoFadeOutSlider, els.videoFadeOutVal, Number(s.video_fade_out), "s");
      if (typeof s.output_name === "string") els.outputNameInput.value = s.output_name;

      if (typeof l.enabled === "boolean") {
        els.lyricsEnabledCheck.checked = l.enabled;
        els.lyricsOptionsWrap.classList.toggle("hidden", !l.enabled);
      }
      if (l.style && els.lyricsStyleSelect.querySelector(`option[value="${l.style}"]`)) {
        els.lyricsStyleSelect.value = l.style;
        syncLyricsStyleDesc();
      }
      if (l.position) {
        const posBtn = els.lyricsPosGroup.querySelector(`.seg-btn[data-pos="${l.position}"]`);
        if (posBtn) {
          els.lyricsPosGroup.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
          posBtn.classList.add("active");
          state.lyricsPosition = l.position;
        }
      }
      if (l.accent_color) {
        state.lyricsAccentColor = l.accent_color;
        populateLyricsControls();
      }
      if (l.scale !== undefined) setSlider(els.lyricsScaleSlider, els.lyricsScaleVal, Number(l.scale), "x");
      if (l.offset !== undefined) setSlider(els.lyricsOffsetSlider, els.lyricsOffsetVal, Number(l.offset), "s");
      if (l.language !== undefined) {
        els.lyricsLangSelect.value = l.language || "";
      }
      if (typeof l.text === "string") {
        els.lyricsTextInput.value = l.text;
      }

      syncTransitionWhooshVisibility();
      syncBeatSyncVisibility();
      updateDurations();
    } finally {
      state.isApplyingRecipe = false;
    }
  }

  // ── Initial Boot ───────────────────────────────────────────────────────────

  async function init() {
    applyStaticTranslations();
    updateRenderButton();

    try {
      const data = await apiJson("/api/status");
      state.ffmpegInfo = {
        ok: Boolean(data.ffmpeg_ok),
        path: data.ffmpeg_path || "",
        version: data.ffmpeg_version || "",
      };
      state.hwEncoder = data.hw_encoder || { encoder: "libx264", is_hw: false, name: "CPU (libx264)" };
      renderFfmpegBadge();
      if (data.update) {
        applyUpdateStatus(data.update);
        if (data.update.auto_check && !data.update.last_checked_at) {
          setTimeout(() => refreshUpdateStatusSilent(), 2600);
        }
      }
      try {
        const updatedTo = sessionStorage.getItem("vms_updated_to");
        if (updatedTo) {
          sessionStorage.removeItem("vms_updated_to");
          toast(t("upd_toast_updated", { ver: data.app_version || updatedTo }), "ok");
        }
      } catch (_) {}

      if (data.suggested_folder && !els.folderPathInput.value) {
        els.folderPathInput.dataset.customPlaceholder = "1";
        els.folderPathInput.placeholder = data.suggested_folder;
      }

      state.transitions = data.transitions || [];
      state.effectPresets = data.effect_presets || [];
      state.effectColors = data.effect_colors || [];
      state.sfxPresets = data.sfx_presets || [];
      state.lyricsStyles = data.lyrics_styles || [];
      state.lyricsColors = data.lyrics_colors || [];

      populateTransitionsSelect();
      populateFxControls();
      populateLyricsControls();

      state.clips = data.clips || [];
      state.music = data.music || null;
      state.outputs = data.outputs || [];
      state.latestHandoff = data.latest_handoff || { available: false };
      if (
        data.suggested_folder &&
        state.clips.length > 0 &&
        state.latestHandoff.available &&
        String(data.suggested_folder).toLowerCase() === String(state.latestHandoff.output_dir || "").toLowerCase()
      ) {
        state.loadedHandoffDir = state.latestHandoff.output_dir;
      }

      if (
        (data.session_settings && Object.keys(data.session_settings).length > 0) ||
        (data.session_lyrics && Object.keys(data.session_lyrics).length > 0) ||
        (data.session_music_config && Object.keys(data.session_music_config).length > 0)
      ) {
        applyProjectSettingsToUI(data.session_settings, data.session_lyrics, data.session_music_config);
      }

      renderClips();
      renderMusic();
      renderOutputs();
      syncSfxVisibility();
      syncAutoFxButton();
      syncHandoffButtons();
      syncTransitionWhooshVisibility();
      syncBeatSyncVisibility();
      updateRenderButton();
    } catch (err) {
      state.ffmpegInfo = { ok: false, offline: true, version: err.message };
      renderFfmpegBadge();
      toast(t("toast_connect_err", { err: err.message }), "err");
    }
  }

  // ── Populate Dynamic Selects ───────────────────────────────────────────────

  function populateTransitionsSelect() {
    if (!state.transitions.length) return;
    const prevSelected = els.transitionSelect.value || "random";
    const groups = new Map();
    for (const tr of state.transitions) {
      const g = tr.group || "Other";
      if (!groups.has(g)) groups.set(g, []);
      groups.get(g).push(tr);
    }
    els.transitionSelect.innerHTML = "";
    for (const [groupName, items] of groups.entries()) {
      const og = document.createElement("optgroup");
      og.label = transitionGroup(groupName);
      for (const item of items) {
        const opt = document.createElement("option");
        opt.value = item.id;
        opt.textContent = transitionLabel(item.id, item.label);
        if (item.id === prevSelected) opt.selected = true;
        og.appendChild(opt);
      }
      els.transitionSelect.appendChild(og);
    }
  }

  function populateLyricsControls() {
    if (!els.lyricsStyleSelect) return;
    const prevStyle = els.lyricsStyleSelect.value || "text_cutout";
    els.lyricsStyleSelect.innerHTML = "";
    for (const st of state.lyricsStyles) {
      const opt = document.createElement("option");
      opt.value = st.id;
      opt.textContent = getLang() === "en" ? st.label_en || st.label : st.label;
      if (st.id === prevStyle) opt.selected = true;
      els.lyricsStyleSelect.appendChild(opt);
    }
    syncLyricsStyleDesc();

    if (els.lyricsColorSwatches) {
      els.lyricsColorSwatches.innerHTML = "";
      for (const c of state.lyricsColors) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `fx-color-swatch ${c.id === state.lyricsAccentColor ? "active" : ""}`;
        btn.style.setProperty("--swatch", c.hex);
        btn.title = getLang() === "en" ? c.label_en || c.label : c.label;
        btn.addEventListener("click", () => {
          state.lyricsAccentColor = c.id;
          els.lyricsColorSwatches.querySelectorAll(".fx-color-swatch").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          scheduleProjectAutosave();
        });
        els.lyricsColorSwatches.appendChild(btn);
      }
    }
  }

  function syncLyricsStyleDesc() {
    if (!els.lyricsStyleDesc) return;
    const chosen = state.lyricsStyles.find((s) => s.id === els.lyricsStyleSelect.value);
    els.lyricsStyleDesc.textContent = chosen
      ? getLang() === "en"
        ? chosen.description_en || chosen.description || ""
        : chosen.description || ""
      : "";
  }

  // ── Duration & Footer Calculations ─────────────────────────────────────────

  function estimateClipDuration(clip) {
    let dur = clip.duration || 0;
    const fxList = clip.effects || [];
    for (const fx of fxList) {
      if (fx.type === "slowmo_hit") {
        const d = Math.min(dur, fx.duration || 0.6);
        const speed = Math.max(0.28, Math.min(0.62, 0.65 - 0.25 * (fx.intensity || 1.0)));
        dur += d * (1 / speed - 1);
      }
    }
    return dur;
  }

  function computeDurations() {
    const clips = state.clips;
    if (!clips.length) return { rawTotal: 0, estTotal: 0 };
    const effDurs = clips.map(estimateClipDuration);
    const rawTotal = effDurs.reduce((acc, d) => acc + d, 0);
    const globalTrans = els.transitionSelect.value;
    const reqDur = parseFloat(els.transitionDurationSlider.value) || 0;

    let estTotal = effDurs[0] || 0;
    for (let i = 1; i < clips.length; i++) {
      const tName = clips[i].transition || globalTrans;
      let tDur = 0;
      if (tName !== "none" && reqDur > 0.05) {
        const maxAllowed = Math.min(effDurs[i - 1] * 0.42, effDurs[i] * 0.42);
        if (maxAllowed >= 0.12) {
          tDur = Math.min(reqDur, maxAllowed);
        }
      }
      estTotal += effDurs[i] - tDur;
    }
    return { rawTotal, estTotal: Math.max(0, estTotal) };
  }

  function getEstimatedMontageSeconds() {
    if (!state.clips.length) return 25;
    const { estTotal } = computeDurations();
    return Math.max(5, Math.round(estTotal * 10) / 10);
  }

  function updateDurations() {
    const count = state.clips.length;
    els.clipCountBadge.textContent = String(count);
    const { rawTotal, estTotal } = computeDurations();
    els.rawDurationText.textContent = formatDuration(rawTotal);
    els.estDurationText.textContent = formatDuration(estTotal);
    els.footerSummaryText.textContent =
      count === 0
        ? t("footer_empty")
        : t("footer_summary", { n: count, word: clipWord(count), dur: formatDuration(estTotal) });
  }

  function updateRenderButton() {
    const busy = Boolean(state.renderingJobId);
    const count = state.clips.length;
    els.btnRender.disabled = busy || count === 0;
    els.btnRenderText.textContent = busy
      ? t("btn_render_busy")
      : count === 0
      ? t("btn_render_empty")
      : t("btn_render_ready", { n: count, word: clipWord(count) });
  }

  // ── Clip List Rendering & Targeted DOM Updates ─────────────────────────────

  function buildClipTransitionSelect(clip) {
    const sel = document.createElement("select");
    sel.className = "clip-trans-select";
    sel.title = t("clip_trans_title");

    const defOpt = document.createElement("option");
    defOpt.value = "";
    defOpt.textContent = t("clip_trans_global");
    sel.appendChild(defOpt);

    for (const tr of state.transitions) {
      if (tr.id === "random") continue;
      const opt = document.createElement("option");
      opt.value = tr.id;
      opt.textContent = `↳ ${transitionLabel(tr.id, tr.label)}`;
      if (clip.transition === tr.id) opt.selected = true;
      sel.appendChild(opt);
    }

    sel.addEventListener("change", async () => {
      const val = sel.value || null;
      clip.transition = val;
      updateDurations();
      try {
        await apiJson(`/api/clips/${clip.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ transition: val }),
        });
      } catch (err) {
        toast(t("toast_save_trans_err", { err: err.message }), "err");
      }
    });

    return sel;
  }

  function updateClipCardFx(clip) {
    const row = els.clipsList.querySelector(`.clip-item[data-id="${clip.id}"]`);
    if (row) {
      const btnFx = row.querySelector(".clip-fx-btn");
      if (btnFx) {
        const fxCount = (clip.effects || []).length;
        btnFx.classList.toggle("has-fx", fxCount > 0);
        const label = btnFx.querySelector(".clip-fx-lbl");
        if (label) {
          label.textContent = fxCount > 0 ? t("clip_fx_btn_count", { n: fxCount }) : t("clip_fx_btn");
        }
      }
    }
    syncSfxVisibility();
    updateDurations();
  }

  function renderClips() {
    syncWorkspaceVisibility();
    els.clipsList.innerHTML = "";

    const frag = document.createDocumentFragment();
    state.clips.forEach((clip, idx) => {
      const row = document.createElement("div");
      row.className = "clip-item";
      row.draggable = true;
      row.dataset.index = String(idx);
      row.dataset.id = clip.id;

      const handle = document.createElement("div");
      handle.className = "drag-handle";
      handle.textContent = "⋮⋮";
      handle.title = t("clip_drag_title");

      const indexBadge = document.createElement("div");
      indexBadge.className = "clip-index";
      indexBadge.textContent = `#${idx + 1}`;

      const thumbBtn = document.createElement("button");
      thumbBtn.type = "button";
      thumbBtn.className = "clip-thumb-btn";
      thumbBtn.title = t("clip_preview_title");
      if (clip.thumb_url) {
        const img = document.createElement("img");
        img.src = clip.thumb_url;
        img.alt = clip.name;
        img.loading = "lazy";
        thumbBtn.appendChild(img);
      }
      const playOverlay = document.createElement("span");
      playOverlay.className = "clip-thumb-play";
      playOverlay.innerHTML = SVG_ICONS.play;
      const durBadge = document.createElement("span");
      durBadge.className = "clip-duration-badge";
      durBadge.textContent = formatDuration(clip.duration);
      thumbBtn.append(playOverlay, durBadge);
      thumbBtn.addEventListener("click", () => openClipFxModal(clip.id));

      const info = document.createElement("div");
      info.className = "clip-info";
      const nameEl = document.createElement("div");
      nameEl.className = "clip-name";
      nameEl.textContent = clip.name;
      nameEl.title = clip.name;

      const metaRow = document.createElement("div");
      metaRow.className = "clip-meta-row";
      metaRow.innerHTML = `
        <span class="badge">${clip.width}×${clip.height}</span>
        <span class="badge">${Math.round(clip.fps || 30)} fps</span>
        <span class="badge">${escapeHtml(clip.has_audio ? t("clip_has_audio") : t("clip_no_audio"))}</span>
        <span class="badge">${formatSize(clip.size)}</span>
      `;

      const fxCount = (clip.effects || []).length;
      const btnFx = document.createElement("button");
      btnFx.type = "button";
      btnFx.className = `clip-fx-btn ${fxCount > 0 ? "has-fx" : ""}`;
      btnFx.title = t("clip_fx_btn_title");
      btnFx.innerHTML = `${SVG_ICONS.bolt}<span class="clip-fx-lbl">${escapeHtml(
        fxCount > 0 ? t("clip_fx_btn_count", { n: fxCount }) : t("clip_fx_btn")
      )}</span>`;
      btnFx.addEventListener("click", () => openClipFxModal(clip.id));
      metaRow.appendChild(btnFx);

      if (idx > 0) {
        metaRow.appendChild(buildClipTransitionSelect(clip));
      }

      info.append(nameEl, metaRow);

      const controls = document.createElement("div");
      controls.className = "clip-controls";

      const btnUp = document.createElement("button");
      btnUp.type = "button";
      btnUp.className = "icon-btn";
      btnUp.innerHTML = SVG_ICONS.up;
      btnUp.title = t("clip_move_up");
      btnUp.disabled = idx === 0;
      btnUp.addEventListener("click", () => moveClip(idx, idx - 1));

      const btnDown = document.createElement("button");
      btnDown.type = "button";
      btnDown.className = "icon-btn";
      btnDown.innerHTML = SVG_ICONS.down;
      btnDown.title = t("clip_move_down");
      btnDown.disabled = idx === state.clips.length - 1;
      btnDown.addEventListener("click", () => moveClip(idx, idx + 1));

      const btnDel = document.createElement("button");
      btnDel.type = "button";
      btnDel.className = "icon-btn danger";
      btnDel.innerHTML = SVG_ICONS.close;
      btnDel.title = t("clip_remove");
      btnDel.addEventListener("click", () => deleteClip(clip.id));

      controls.append(btnUp, btnDown, btnDel);
      row.append(handle, indexBadge, thumbBtn, info, controls);

      // Drag & Drop Reorder
      row.addEventListener("dragstart", (e) => {
        state.dragSrcIndex = idx;
        row.classList.add("dragging");
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", String(idx));
      });
      row.addEventListener("dragend", () => {
        row.classList.remove("dragging");
        state.dragSrcIndex = null;
        els.clipsList.querySelectorAll(".clip-item").forEach((el) => {
          el.classList.remove("drag-over-top", "drag-over-bottom");
        });
      });
      row.addEventListener("dragover", (e) => {
        if (state.dragSrcIndex === null) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = "move";
        const rect = row.getBoundingClientRect();
        const isTop = e.clientY < rect.top + rect.height / 2;
        row.classList.toggle("drag-over-top", isTop);
        row.classList.toggle("drag-over-bottom", !isTop);
      });
      row.addEventListener("dragleave", () => {
        row.classList.remove("drag-over-top", "drag-over-bottom");
      });
      row.addEventListener("drop", (e) => {
        if (state.dragSrcIndex === null) return;
        e.preventDefault();
        const fromIdx = state.dragSrcIndex;
        const rect = row.getBoundingClientRect();
        const isTop = e.clientY < rect.top + rect.height / 2;
        let toIdx = isTop ? idx : idx + 1;
        if (fromIdx < toIdx) toIdx--;
        if (fromIdx !== toIdx) moveClip(fromIdx, toIdx);
      });

      frag.appendChild(row);
    });

    els.clipsList.appendChild(frag);
    syncSfxVisibility();
    syncAutoFxButton();
    updateDurations();
    updateRenderButton();
  }

  async function persistClipOrder() {
    try {
      await apiJson("/api/clips/reorder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ clip_ids: state.clips.map((c) => c.id) }),
      });
    } catch (err) {
      toast(t("toast_save_order_err", { err: err.message }), "err");
    }
  }

  function moveClip(fromIdx, toIdx) {
    if (toIdx < 0 || toIdx >= state.clips.length || fromIdx === toIdx) return;
    const [item] = state.clips.splice(fromIdx, 1);
    state.clips.splice(toIdx, 0, item);
    renderClips();
    persistClipOrder();
  }

  async function deleteClip(clipId) {
    try {
      await apiJson(`/api/clips/${clipId}`, { method: "DELETE" });
      state.clips = state.clips.filter((c) => c.id !== clipId);
      renderClips();
    } catch (err) {
      toast(t("toast_delete_clip_err", { err: err.message }), "err");
    }
  }

  // ── Zero-Copy Native Dialogs & Drag-Drop Upload ────────────────────────────

  async function triggerPickVideoFiles() {
    if (state.isPickingDialog) return;
    state.isPickingDialog = true;
    try {
      const res = await apiJson(`/api/browse-video-files?lang=${getLang()}`, { method: "POST" });
      if (res.supported === false) {
        els.videoFileInput.click();
        return;
      }
      if (!res.cancelled) {
        if (res.added && res.added.length) {
          state.clips.push(...res.added);
          renderClips();
          toast(t("toast_added_clips", { n: res.added.length, word: clipWord(res.added.length) }), "ok");
        }
        if (res.errors && res.errors.length) {
          toast(t("toast_skipped_files", { n: res.errors.length, err: res.errors[0] }), "err");
        }
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      state.isPickingDialog = false;
    }
  }

  async function triggerPickFolder() {
    if (state.isPickingDialog) return;
    state.isPickingDialog = true;
    try {
      const res = await apiJson(`/api/browse-folder?lang=${getLang()}`, { method: "POST" });
      if (res.supported === false) {
        toast(t("toast_browse_unsupported"), "err");
        return;
      }
      if (res.path) {
        els.folderPathInput.value = res.path;
        await importFromFolder(res.path);
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      state.isPickingDialog = false;
    }
  }

  async function triggerPickMusicFile() {
    if (state.isPickingDialog) return;
    state.isPickingDialog = true;
    try {
      const res = await apiJson(`/api/browse-audio-file?lang=${getLang()}`, { method: "POST" });
      if (res.supported === false) {
        els.musicFileInput.click();
        return;
      }
      if (!res.cancelled && res.music) {
        resetRhythmCache();
        state.music = res.music;
        renderMusic();
        toast(t("toast_music_ready", { dur: formatDuration(state.music.duration) }), "ok");
      }
    } catch (err) {
      toast(t("toast_music_err", { err: err.message }), "err");
    } finally {
      state.isPickingDialog = false;
    }
  }

  async function importFromFolder(explicitPath = null) {
    const path = (explicitPath !== null ? explicitPath : els.folderPathInput.value).trim();
    if (!path) {
      toast(t("toast_enter_folder"), "err");
      return;
    }
    if (els.btnImportFolder) {
      els.btnImportFolder.disabled = true;
      els.btnImportFolder.textContent = t("btn_importing_folder");
    }
    try {
      const res = await apiJson("/api/clips/import-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          folder_path: path,
          recursive: Boolean(els.folderRecursive?.checked),
        }),
      });
      if (res.added && res.added.length) {
        state.clips.push(...res.added);
        renderClips();
        toast(t("toast_loaded_folder", { n: res.added.length, word: clipWord(res.added.length) }), "ok");
      }
      if (res.errors && res.errors.length) {
        toast(t("toast_skipped_files", { n: res.errors.length, err: res.errors[0] }), "err");
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      if (els.btnImportFolder) {
        els.btnImportFolder.disabled = false;
        els.btnImportFolder.textContent = t("btn_import_folder");
      }
    }
  }

  async function loadLatestHandoff() {
    const h = state.latestHandoff;
    if (!h || !h.available || !h.output_dir) return;
    els.btnTopLoadHandoff.disabled = true;
    els.btnHeroLoadHandoff.disabled = true;
    try {
      const res = await apiJson("/api/handoff/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ directory: h.output_dir, replace: true }),
      });
      state.clips = res.clips || res.added || [];
      state.loadedHandoffDir = h.output_dir;
      renderClips();
      syncHandoffButtons();
      toast(t("toast_handoff_loaded", { n: state.clips.length, word: clipWord(state.clips.length) }), "ok");
      if (res.errors && res.errors.length) {
        toast(t("toast_skipped_files", { n: res.errors.length, err: res.errors[0] }), "err");
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      els.btnTopLoadHandoff.disabled = false;
      els.btnHeroLoadHandoff.disabled = false;
    }
  }

  async function applyAutoFxPeaks() {
    if (state.isApplyingAutoFx) return;
    state.isApplyingAutoFx = true;
    syncAutoFxButton();
    try {
      const res = await apiJson("/api/clips/auto-fx-peaks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ preset: "super_impact" }),
      });
      const updatedClips = res.clips || [];
      const byId = new Map(updatedClips.map((c) => [c.id, c]));
      for (const clip of state.clips) {
        const fresh = byId.get(clip.id);
        if (fresh) {
          clip.effects = fresh.effects || [];
          updateClipCardFx(clip);
        }
      }
      const applied = Number(res.applied || 0);
      if (applied > 0) {
        toast(t("toast_auto_fx_applied", { n: applied, word: clipWord(applied) }), "ok");
      } else {
        toast(t("toast_auto_fx_none"));
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      state.isApplyingAutoFx = false;
      syncAutoFxButton();
    }
  }

  function uploadVideoFiles(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) return;

    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));

    els.uploadProgressWrap.classList.remove("hidden");
    els.uploadProgressLabel.textContent = t("upload_sending", { n: files.length });
    els.uploadProgressPct.textContent = "0%";
    els.uploadProgressBar.style.width = "0%";

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/clips/upload");

    xhr.upload.addEventListener("progress", (e) => {
      if (e.lengthComputable) {
        const pct = Math.round((e.loaded / e.total) * 100);
        els.uploadProgressPct.textContent = `${pct}%`;
        els.uploadProgressBar.style.width = `${pct}%`;
        if (pct >= 100) {
          els.uploadProgressLabel.textContent = t("upload_analyzing");
        }
      }
    });

    xhr.addEventListener("load", () => {
      els.uploadProgressWrap.classList.add("hidden");
      try {
        const res = JSON.parse(xhr.responseText || "{}");
        if (xhr.status >= 400) {
          throw new Error(res.detail || t("err_server", { code: xhr.status }));
        }
        if (res.added && res.added.length) {
          state.clips.push(...res.added);
          renderClips();
          toast(t("toast_added_clips", { n: res.added.length, word: clipWord(res.added.length) }), "ok");
        }
        if (res.errors && res.errors.length) {
          toast(t("toast_skipped_files", { n: res.errors.length, err: res.errors[0] }), "err");
        }
      } catch (err) {
        toast(t("toast_upload_err", { err: err.message }), "err");
      }
    });

    xhr.addEventListener("error", () => {
      els.uploadProgressWrap.classList.add("hidden");
      toast(t("toast_upload_conn_err"), "err");
    });

    xhr.send(formData);
  }

  // ── Background Music & Async Whisper Lyrics ────────────────────────────────

  function renderMusic() {
    const m = state.music;
    syncBeatSyncVisibility();
    if (!m) {
      resetRhythmCache();
      els.musicEmptyView.classList.remove("hidden");
      els.musicLoadedView.classList.add("hidden");
      els.musicSettingsGroup.classList.add("hidden");
      els.musicDropzone.classList.add("clickable");
      els.musicAudioPreview.removeAttribute("src");
      return;
    }
    els.musicEmptyView.classList.add("hidden");
    els.musicLoadedView.classList.remove("hidden");
    els.musicSettingsGroup.classList.remove("hidden");
    els.musicDropzone.classList.remove("clickable");
    els.musicFileName.textContent = m.name;
    els.musicFileMeta.textContent = `${formatDuration(m.duration)} • ${formatSize(m.size)} • ${(m.codec || "").toUpperCase()}`;
    els.musicAudioPreview.src = m.stream_url;
  }

  async function jumpToNextMusicDrop() {
    if (!state.music || state.isAnalyzingRhythm) return;

    const applyDropAt = (idx) => {
      const drops = state.rhythmDrops || [];
      if (!drops.length) {
        toast(t("toast_drop_none"));
        return;
      }
      state.rhythmDropIdx = idx % drops.length;
      const drop = drops[state.rhythmDropIdx];
      const targetStart = Math.max(0, Number(drop.suggested_music_start ?? drop.time ?? 0));
      els.musicStartInput.value = String(Math.round(targetStart * 10) / 10);
      scheduleProjectAutosave();
      toast(
        t("toast_drop_applied", {
          idx: state.rhythmDropIdx + 1,
          bpm: Math.round(Number(state.rhythmBpm || 0)),
          start: targetStart.toFixed(1),
        }),
        "ok"
      );
    };

    if (Array.isArray(state.rhythmDrops) && state.rhythmDrops.length > 0) {
      applyDropAt(state.rhythmDropIdx + 1);
      return;
    }

    state.isAnalyzingRhythm = true;
    els.btnStartAtDrop.disabled = true;
    els.btnStartAtDropText.textContent = t("btn_start_at_drop_loading");
    try {
      const res = await apiJson("/api/music/analyze-rhythm");
      state.rhythmBpm = Number(res.bpm || 0);
      state.rhythmDrops = Array.isArray(res.drops) ? res.drops : [];
      state.rhythmDropIdx = -1;
      applyDropAt(0);
    } catch (err) {
      toast(t("toast_drop_err", { err: err.message }), "err");
    } finally {
      state.isAnalyzingRhythm = false;
      els.btnStartAtDrop.disabled = false;
      els.btnStartAtDropText.textContent = t("btn_start_at_drop");
    }
  }

  async function saveProjectDialog() {
    if (state.isPickingDialog) return;
    state.isPickingDialog = true;
    try {
      const proj = collectProjectState();
      const rawOut = (els.outputNameInput.value || "").trim().replace(/\.mp4$/i, "");
      const defaultEcmix = getLang() === "en" ? "project.ecmix" : "projekt.ecmix";
      const res = await apiJson("/api/project/save-dialog", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...proj,
          lang: getLang(),
          default_name: rawOut ? `${rawOut}.ecmix` : defaultEcmix,
        }),
      });
      if (res.saved && !res.cancelled) {
        toast(t("toast_project_saved", { name: res.filename || defaultEcmix }), "ok");
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      state.isPickingDialog = false;
    }
  }

  async function openProjectDialog() {
    if (state.isPickingDialog) return;
    state.isPickingDialog = true;
    try {
      const res = await apiJson(`/api/project/open-dialog?lang=${getLang()}`, { method: "POST" });
      if (res.loaded && !res.cancelled) {
        resetRhythmCache();
        state.clips = res.clips || [];
        state.music = res.music || null;
        state.loadedHandoffDir = null;
        applyProjectSettingsToUI(res.settings, res.lyrics, res.music_config);
        renderClips();
        renderMusic();
        syncHandoffButtons();
        toast(
          t("toast_project_loaded", {
            name: res.filename || "projekt.ecmix",
            n: state.clips.length,
            word: clipWord(state.clips.length),
          }),
          "ok"
        );
        if (res.missing_files && res.missing_files.length) {
          toast(t("toast_project_missing", { n: res.missing_files.length }), "err");
        }
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      state.isPickingDialog = false;
    }
  }

  async function uploadMusicFile(file) {
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    toast(t("toast_loading_music", { name: file.name }));
    try {
      const res = await apiJson("/api/music/upload", {
        method: "POST",
        body: formData,
      });
      resetRhythmCache();
      state.music = res.music;
      renderMusic();
      toast(t("toast_music_ready", { dur: formatDuration(state.music.duration) }), "ok");
    } catch (err) {
      toast(t("toast_music_err", { err: err.message }), "err");
    }
  }

  function stopLyricsPolling() {
    if (state.lyricsPollTimer) {
      clearInterval(state.lyricsPollTimer);
      state.lyricsPollTimer = null;
    }
    state.lyricsJobId = null;
  }

  async function detectLyricsFromMusic() {
    if (!state.music) {
      toast(t("toast_lyrics_need_music"), "err");
      return;
    }
    if (state.lyricsJobId) return;

    els.btnDetectLyrics.disabled = true;
    els.btnDetectLyricsText.textContent = t("lyrics_btn_detecting");
    els.lyricsProgressWrap.classList.remove("hidden");
    els.lyricsProgressBar.style.width = "8%";
    els.lyricsProgressPct.textContent = "8%";
    els.lyricsProgressStage.textContent = formatLyricsStage("cache");

    try {
      const duration = getEstimatedMontageSeconds();
      const { job_id } = await apiJson("/api/music/transcribe-lyrics/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          music_start: Math.max(0, parseFloat(els.musicStartInput.value) || 0),
          duration,
          loop_music: els.loopMusicCheck.checked,
          language: els.lyricsLangSelect.value || null,
          model_size: "auto",
          ui_lang: getLang(),
        }),
      });
      state.lyricsJobId = job_id;
      pollLyricsJob(job_id);
    } catch (err) {
      els.btnDetectLyrics.disabled = false;
      els.btnDetectLyricsText.textContent = t("lyrics_btn_detect");
      els.lyricsProgressWrap.classList.add("hidden");
      toast(t("toast_lyrics_err", { err: err.message }), "err");
    }
  }

  function pollLyricsJob(jobId) {
    stopLyricsPolling();
    state.lyricsJobId = jobId;
    state.lyricsPollTimer = setInterval(async () => {
      try {
        const job = await apiJson(`/api/music/transcribe-lyrics/${jobId}`);
        const pct = Math.max(5, Math.min(100, Number(job.percent) || 0));
        els.lyricsProgressBar.style.width = `${pct}%`;
        els.lyricsProgressPct.textContent = `${Math.round(pct)}%`;
        els.lyricsProgressStage.textContent = formatLyricsStage(job.stage_code, job.detail);

        if (job.status === "done") {
          stopLyricsPolling();
          els.btnDetectLyrics.disabled = false;
          els.btnDetectLyricsText.textContent = t("lyrics_btn_detect");
          setTimeout(() => els.lyricsProgressWrap.classList.add("hidden"), 900);

          const res = job.result || {};
          const count = (res.words || []).length;
          if (count > 0) {
            els.lyricsTextInput.value = res.formatted_text || "";
            scheduleProjectAutosave();
            toast(
              t("toast_lyrics_detected", { n: count, lang: (res.language || "auto").toUpperCase() }),
              "ok"
            );
          } else {
            toast(t("toast_lyrics_empty"), "err");
          }
        } else if (job.status === "error") {
          stopLyricsPolling();
          els.btnDetectLyrics.disabled = false;
          els.btnDetectLyricsText.textContent = t("lyrics_btn_detect");
          els.lyricsProgressWrap.classList.add("hidden");
          toast(t("toast_lyrics_err", { err: job.error || "Unknown error" }), "err");
        }
      } catch (err) {
        stopLyricsPolling();
        els.btnDetectLyrics.disabled = false;
        els.btnDetectLyricsText.textContent = t("lyrics_btn_detect");
        els.lyricsProgressWrap.classList.add("hidden");
        toast(t("toast_lyrics_err", { err: err.message }), "err");
      }
    }, 350);
  }

  // ── Rendered Outputs History Modal ─────────────────────────────────────────

  function renderOutputs() {
    const count = state.outputs.length;
    els.outputsCountBadge.textContent = String(count);
    els.outputsModalCountBadge.textContent = String(count);
    els.outputsList.innerHTML = "";

    if (!count) {
      els.outputsList.innerHTML = `<div class="outputs-empty">${t("outputs_empty_html")}</div>`;
      return;
    }

    const frag = document.createDocumentFragment();
    for (const out of state.outputs) {
      const row = document.createElement("div");
      row.className = "output-row";

      const info = document.createElement("div");
      info.className = "output-row-info";
      info.innerHTML = `
        <strong title="${escapeHtml(out.filename)}">${escapeHtml(out.filename)}</strong>
        <span>${formatSize(out.size)} • ${formatDate(out.modified)}</span>
      `;

      const actions = document.createElement("div");
      actions.className = "output-row-actions";

      const btnPlay = document.createElement("button");
      btnPlay.type = "button";
      btnPlay.className = "btn btn-sm btn-secondary";
      btnPlay.innerHTML = `${SVG_ICONS.play}<span>${escapeHtml(t("btn_preview"))}</span>`;
      btnPlay.addEventListener("click", () => {
        closeOutputsModal();
        openPreviewModal(out.filename, `${formatSize(out.size)} • ${formatDate(out.modified)}`, out.url);
      });

      const btnDl = document.createElement("a");
      btnDl.className = "icon-btn";
      btnDl.innerHTML = SVG_ICONS.download;
      btnDl.title = t("btn_download_title");
      btnDl.href = out.download_url;
      btnDl.setAttribute("download", out.filename);

      const btnDel = document.createElement("button");
      btnDel.type = "button";
      btnDel.className = "btn btn-sm btn-danger-ghost";
      const delLbl = document.createElement("span");
      delLbl.textContent = "×";
      btnDel.appendChild(delLbl);
      btnDel.title = t("btn_delete_output_title");
      btnDel.addEventListener("click", () => {
        armInlineConfirm(
          btnDel,
          delLbl,
          () => "×",
          () => t("btn_delete_confirm"),
          async () => {
            try {
              await apiJson(`/api/outputs/${encodeURIComponent(out.filename)}`, { method: "DELETE" });
              await refreshOutputs();
              toast(t("toast_output_deleted"), "ok");
            } catch (err) {
              toast(err.message, "err");
            }
          }
        );
      });

      actions.append(btnPlay, btnDl, btnDel);
      row.append(info, actions);
      frag.appendChild(row);
    }
    els.outputsList.appendChild(frag);
  }

  async function refreshOutputs() {
    try {
      const data = await apiJson("/api/outputs");
      state.outputs = data.outputs || [];
      renderOutputs();
    } catch (err) {
      toast(t("toast_outputs_err", { err: err.message }), "err");
    }
  }

  function openOutputsModal() {
    els.outputsModal.classList.remove("hidden");
    refreshOutputs();
  }

  function closeOutputsModal() {
    els.outputsModal.classList.add("hidden");
  }

  // ── Montage Render Execution & Progress ────────────────────────────────────

  async function startRender() {
    if (!state.clips.length || state.renderingJobId) return;
    els.renderErrorBox.classList.add("hidden");
    els.renderProgressBox.classList.remove("hidden");
    els.renderProgressBar.style.width = "1%";
    els.renderPctText.textContent = "0%";
    els.renderStageText.textContent = formatRenderStage("starting");
    els.renderTimeText.textContent = t("render_elapsed", { s: 0 });

    const lyricsActive = Boolean(state.music && els.lyricsEnabledCheck?.checked);
    const payload = {
      clip_ids: state.clips.map((c) => c.id),
      resolution_preset: els.resolutionSelect.value,
      fit_mode: state.fitMode,
      fps: parseInt(els.fpsSelect.value, 10) || 30,
      quality: els.qualitySelect.value,
      transition: els.transitionSelect.value,
      transition_duration: parseFloat(els.transitionDurationSlider.value) || 0.7,
      video_fade_in: parseFloat(els.videoFadeInSlider.value) || 0,
      video_fade_out: parseFloat(els.videoFadeOutSlider.value) || 0,
      orig_audio_volume: (parseFloat(els.origVolumeSlider.value) || 0) / 100,
      sfx_volume: (parseFloat(els.sfxVolumeSlider.value) || 0) / 100,
      music_volume: (parseFloat(els.musicVolumeSlider.value) || 0) / 100,
      music_start: Math.max(0, parseFloat(els.musicStartInput.value) || 0),
      loop_music: els.loopMusicCheck.checked,
      music_fade_in: parseFloat(els.musicFadeInSlider.value) || 0,
      music_fade_out: parseFloat(els.musicFadeOutSlider.value) || 0,
      output_name: els.outputNameInput.value.trim() || null,
      lang: getLang(),
      lyrics_enabled: lyricsActive,
      lyrics_mode: (els.lyricsTextInput?.value || "").trim() ? "manual" : "auto",
      lyrics_style: els.lyricsStyleSelect?.value || "text_cutout",
      lyrics_position: state.lyricsPosition || "upper",
      lyrics_accent_color: state.lyricsAccentColor || "cyan",
      lyrics_scale: parseFloat(els.lyricsScaleSlider?.value) || 1.0,
      lyrics_offset: parseFloat(els.lyricsOffsetSlider?.value) || 0.0,
      lyrics_language: els.lyricsLangSelect?.value || null,
      lyrics_text: (els.lyricsTextInput?.value || "").trim() || null,
      transition_whoosh: Boolean(els.transitionSelect.value !== "none" && els.transitionWhooshCheck?.checked),
      smart_audio_ducking: Boolean(state.music && els.smartDuckingCheck?.checked),
      normalize_clip_audio: Boolean(els.normalizeClipAudioCheck?.checked),
      beat_sync: Boolean(state.music && els.beatSyncCheck?.checked),
    };

    try {
      const { job_id } = await apiJson("/api/render", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.renderingJobId = job_id;
      updateRenderButton();
      pollRenderJob(job_id);
    } catch (err) {
      els.renderProgressBox.classList.add("hidden");
      els.renderErrorBox.textContent = err.message;
      els.renderErrorBox.classList.remove("hidden");
      toast(err.message, "err");
    }
  }

  function pollRenderJob(jobId) {
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = setInterval(async () => {
      try {
        const job = await apiJson(`/api/render/${jobId}`);
        const pct = Math.min(100, Math.max(0, job.percent || 0));
        els.renderProgressBar.style.width = `${pct}%`;
        els.renderPctText.textContent = `${Math.round(pct)}%`;
        els.renderStageText.textContent = formatRenderStage(job.stage_code, job.stage_params, job.stage);
        els.renderTimeText.textContent =
          t("render_elapsed", { s: job.elapsed }) +
          (job.total_time > 0
            ? t("render_video_progress", {
                cur: formatDuration(job.current_time),
                tot: formatDuration(job.total_time),
              })
            : "");

        if (job.status === "done") {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          state.renderingJobId = null;
          updateRenderButton();
          setTimeout(() => els.renderProgressBox.classList.add("hidden"), 1100);
          showRenderResult(job.result);
          refreshOutputs();
          toast(t("toast_render_done"), "ok");
        } else if (job.status === "error") {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          state.renderingJobId = null;
          updateRenderButton();
          els.renderProgressBox.classList.add("hidden");
          els.renderErrorBox.textContent = job.error || t("err_ffmpeg_generic");
          els.renderErrorBox.classList.remove("hidden");
          toast(t("toast_render_err"), "err");
        } else if (job.status === "cancelled") {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          state.renderingJobId = null;
          updateRenderButton();
          els.renderProgressBox.classList.add("hidden");
          toast(t("toast_render_cancelled"));
        }
      } catch (err) {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        state.renderingJobId = null;
        updateRenderButton();
        toast(t("toast_poll_err", { err: err.message }), "err");
      }
    }, 450);
  }

  function showRenderResult(result) {
    if (!result) return;
    state.lastResult = result;
    els.resultCard.classList.remove("hidden");
    renderResultMeta();
    els.btnDownloadResult.href = result.download_url;
    els.btnDownloadResult.setAttribute("download", result.filename);
    els.resultVideo.src = `${result.url}?t=${Date.now()}`;
    els.resultCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // ── Impact FX Studio Modal (Unified Preview Tab + Targeted DOM Sync) ───────

  function getActiveModalClip() {
    if (!state.modalClipId) return null;
    return state.clips.find((c) => c.id === state.modalClipId) || null;
  }

  function computeFxSignature(clip) {
    if (!clip) return "";
    return JSON.stringify({
      effects: clip.effects || [],
      sfxVol: parseFloat(els.sfxVolumeSlider.value) || 100,
    });
  }

  function fxLabel(preset) {
    if (!preset) return "";
    return getLang() === "en" ? preset.label_en || preset.label : preset.label;
  }

  function fxDesc(preset) {
    if (!preset) return "";
    return getLang() === "en" ? preset.description_en || preset.description : preset.description;
  }

  function colorHex(colorId) {
    const found = state.effectColors.find((c) => c.id === colorId);
    return found ? found.hex : "#ffd15c";
  }

  function sfxLabel(sfxId) {
    const found = state.sfxPresets.find((s) => s.id === sfxId);
    if (!found) return sfxId || "";
    return getLang() === "en" ? found.label_en || found.label : found.label;
  }

  function populateFxControls() {
    if (!state.effectPresets.length) return;
    const prevType = els.fxTypeSelect.value || "super_impact";
    els.fxTypeSelect.innerHTML = "";
    for (const p of state.effectPresets) {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = fxLabel(p);
      if (p.id === prevType) opt.selected = true;
      els.fxTypeSelect.appendChild(opt);
    }

    const prevSfx = els.fxSfxSelect.value || "whoosh_boom";
    els.fxSfxSelect.innerHTML = "";
    for (const s of state.sfxPresets) {
      const opt = document.createElement("option");
      opt.value = s.id;
      opt.textContent = getLang() === "en" ? s.label_en || s.label : s.label;
      if (s.id === prevSfx) opt.selected = true;
      els.fxSfxSelect.appendChild(opt);
    }

    renderColorSwatches();
    syncFxPresetDetails(false);
  }

  function renderColorSwatches() {
    els.fxColorSwatches.innerHTML = "";
    for (const c of state.effectColors) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `fx-swatch ${state.fxSelectedColor === c.id ? "active" : ""}`;
      btn.style.background = c.hex;
      btn.style.color = c.hex;
      btn.title = getLang() === "en" ? c.label_en || c.label : c.label;
      btn.addEventListener("click", () => {
        state.fxSelectedColor = c.id;
        renderColorSwatches();
        updateReticleVisual();
      });
      els.fxColorSwatches.appendChild(btn);
    }
  }

  function syncFxPreviewTabState() {
    const clip = getActiveModalClip();
    const hasFx = Boolean(clip && (clip.effects || []).length > 0);
    els.btnFxViewRendered.disabled = !hasFx || state.fxRenderingPreview;
    els.btnFxViewRendered.title = hasFx ? "" : t("fx_view_rendered_empty_title");
    els.btnFxViewRenderedText.textContent = state.fxRenderingPreview
      ? t("fx_view_rendering")
      : t("fx_view_rendered");
  }

  function syncFxPresetDetails(applyDefaults = true) {
    const preset = state.effectPresets.find((p) => p.id === els.fxTypeSelect.value);
    if (!preset) return;
    els.fxTypeDesc.textContent = fxDesc(preset);
    els.fxColorGroup.classList.toggle("hidden", !preset.uses_color);
    els.fxPointHint.classList.toggle("hidden", !preset.uses_point);
    els.fxTargetOverlay.classList.toggle(
      "hidden",
      !state.modalClipId || state.fxViewMode !== "orig" || !preset.uses_point
    );

    if (applyDefaults) {
      if (preset.default_duration) {
        els.fxDurationSlider.value = String(preset.default_duration);
        els.fxDurationVal.textContent = `${preset.default_duration}s`;
      }
      if (preset.default_color) {
        state.fxSelectedColor = preset.default_color;
        renderColorSwatches();
      }
      if (preset.default_sfx) {
        els.fxSfxSelect.value = preset.default_sfx;
      }
    }
    updateReticleVisual();
  }

  function getRenderedVideoBox() {
    const video = els.modalVideo;
    const overlayRect = els.fxTargetOverlay.getBoundingClientRect();
    const vidRect = video.getBoundingClientRect();
    const vw = video.videoWidth || 16;
    const vh = video.videoHeight || 9;
    const vidAr = vw / vh;
    const boxAr = vidRect.width / Math.max(1, vidRect.height);

    let drawW, drawH, offX, offY;
    if (boxAr > vidAr) {
      drawH = vidRect.height;
      drawW = drawH * vidAr;
      offX = (vidRect.width - drawW) / 2;
      offY = 0;
    } else {
      drawW = vidRect.width;
      drawH = drawW / vidAr;
      offX = 0;
      offY = (vidRect.height - drawH) / 2;
    }
    return {
      left: vidRect.left - overlayRect.left + offX,
      top: vidRect.top - overlayRect.top + offY,
      width: drawW,
      height: drawH,
      overlayRect,
    };
  }

  function updateReticleVisual() {
    const hex = colorHex(state.fxSelectedColor);
    els.fxPointCoords.textContent = `X: ${Math.round(state.fxTargetX * 100)}% • Y: ${Math.round(
      state.fxTargetY * 100
    )}%`;
    els.fxReticle.style.borderColor = hex;
    els.fxReticle.style.color = hex;
    els.fxReticle.style.boxShadow = `0 0 14px ${hex}, inset 0 0 8px ${hex}`;

    if (els.fxTargetOverlay.classList.contains("hidden")) return;
    const box = getRenderedVideoBox();
    if (box.width > 10 && box.height > 10) {
      els.fxReticle.style.left = `${box.left + state.fxTargetX * box.width}px`;
      els.fxReticle.style.top = `${box.top + state.fxTargetY * box.height}px`;
    } else {
      els.fxReticle.style.left = `${state.fxTargetX * 100}%`;
      els.fxReticle.style.top = `${state.fxTargetY * 100}%`;
    }
  }

  function updateFxTimeUI() {
    const clip = getActiveModalClip();
    if (!clip) return;
    const cur = Number.isFinite(els.modalVideo.currentTime) ? els.modalVideo.currentTime : 0;
    const dur = (state.fxViewMode === "orig" ? clip.duration : els.modalVideo.duration) || clip.duration || 0.1;
    els.fxCurrentTimeBadge.textContent = `${cur.toFixed(2)}s / ${dur.toFixed(2)}s`;
    const pct = Math.max(0, Math.min(100, (cur / Math.max(0.05, dur)) * 100));
    els.fxTimelinePlayhead.style.left = `${pct}%`;
    els.btnAddEffectText.textContent = t("fx_add_btn", { t: cur.toFixed(2) });
  }

  function renderModalFxList() {
    const clip = getActiveModalClip();
    if (!clip) return;
    const fxList = clip.effects || [];
    els.fxListCount.textContent = String(fxList.length);
    els.fxListItems.innerHTML = "";
    els.fxTimelineMarkers.innerHTML = "";
    syncFxPreviewTabState();

    const dur = Math.max(0.1, clip.duration || 1);

    // Suggested Action DNA golden pin on FX timeline (zero extra controls)
    if (clip.action_peak_sec !== null && clip.action_peak_sec !== undefined) {
      const peakSec = Math.max(0, Math.min(dur, Number(clip.action_peak_sec) || 0));
      const peakPin = document.createElement("button");
      peakPin.type = "button";
      peakPin.className = "fx-peak-pin";
      peakPin.style.left = `${Math.max(0, Math.min(100, (peakSec / dur) * 100))}%`;
      let reasonLabel = "";
      if (clip.action_reason === "audio_motion") reasonLabel = t("fx_peak_pin_reason_both");
      else if (clip.action_reason === "audio") reasonLabel = t("fx_peak_pin_reason_audio");
      else if (clip.action_reason === "motion") reasonLabel = t("fx_peak_pin_reason_motion");
      const baseTitle = t("fx_peak_pin_title", { t: peakSec.toFixed(2) });
      peakPin.title = reasonLabel ? `${baseTitle} • ${reasonLabel}` : baseTitle;
      peakPin.addEventListener("click", (e) => {
        e.stopPropagation();
        if (state.fxViewMode !== "orig") switchFxViewMode("orig");
        els.modalVideo.currentTime = peakSec;
        els.modalVideo.pause();
        updateFxTimeUI();
      });
      els.fxTimelineMarkers.appendChild(peakPin);
    }

    if (!fxList.length) {
      els.fxListItems.innerHTML = `<div class="fx-list-empty">${escapeHtml(t("fx_list_empty"))}</div>`;
      return;
    }

    for (const fx of fxList) {
      const preset = state.effectPresets.find((p) => p.id === fx.type);
      const hex = colorHex(fx.color);

      const pin = document.createElement("button");
      pin.type = "button";
      pin.className = "fx-marker-pin";
      pin.style.left = `${Math.max(0, Math.min(100, (fx.time / dur) * 100))}%`;
      pin.style.background = hex;
      pin.style.color = hex;
      pin.title = `${fxLabel(preset) || fx.type} @ ${fx.time.toFixed(2)}s`;
      pin.addEventListener("click", (e) => {
        e.stopPropagation();
        if (state.fxViewMode !== "orig") switchFxViewMode("orig");
        els.modalVideo.currentTime = fx.time;
        els.modalVideo.pause();
        state.fxTargetX = fx.x ?? 0.5;
        state.fxTargetY = fx.y ?? 0.5;
        updateReticleVisual();
        updateFxTimeUI();
      });
      els.fxTimelineMarkers.appendChild(pin);

      const row = document.createElement("div");
      row.className = "fx-item-row";

      const main = document.createElement("div");
      main.className = "fx-item-main";
      main.title = t("fx_jump_title");
      main.addEventListener("click", () => {
        if (state.fxViewMode !== "orig") switchFxViewMode("orig");
        els.modalVideo.currentTime = fx.time;
        els.modalVideo.pause();
        state.fxTargetX = fx.x ?? 0.5;
        state.fxTargetY = fx.y ?? 0.5;
        updateReticleVisual();
        updateFxTimeUI();
      });

      const dot = document.createElement("span");
      dot.className = "fx-item-dot";
      dot.style.background = hex;
      dot.style.boxShadow = `0 0 8px ${hex}`;

      const txt = document.createElement("div");
      txt.className = "fx-item-text";
      const sfxTxt = fx.sfx && fx.sfx !== "none" ? ` • ${sfxLabel(fx.sfx)}` : "";
      txt.innerHTML = `
        <strong>${escapeHtml(fxLabel(preset) || fx.type)}</strong>
        <span>@${fx.time.toFixed(2)}s • ${fx.duration}s • ${fx.intensity}x${escapeHtml(sfxTxt)}</span>
      `;
      main.append(dot, txt);

      const btnDel = document.createElement("button");
      btnDel.type = "button";
      btnDel.className = "icon-btn danger";
      btnDel.innerHTML = SVG_ICONS.close;
      btnDel.title = t("fx_delete_title");
      btnDel.addEventListener("click", () => removeEffectFromModalClip(fx.id));

      row.append(main, btnDel);
      els.fxListItems.appendChild(row);
    }
  }

  async function persistClipEffects(clip, effectsArray) {
    try {
      const updated = await apiJson(`/api/clips/${clip.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ effects: effectsArray }),
      });
      clip.effects = updated.effects || [];
      // Invalidate cached FX preview signature so clicking "FX Preview" will auto-re-render
      state.fxRenderedSignature = null;
      if (state.fxViewMode === "rendered" && clip.effects.length === 0) {
        switchFxViewMode("orig");
      }
      renderModalFxList();
      // Targeted single-card DOM update (no full list teardown!)
      updateClipCardFx(clip);
    } catch (err) {
      toast(t("toast_fx_save_err", { err: err.message }), "err");
    }
  }

  async function addEffectToModalClip() {
    const clip = getActiveModalClip();
    if (!clip) return;
    if (state.fxViewMode !== "orig") {
      switchFxViewMode("orig");
    }
    const curTime = Math.max(0, Math.min(clip.duration || 0, els.modalVideo.currentTime || 0));
    const newFx = {
      type: els.fxTypeSelect.value || "super_impact",
      time: Number(curTime.toFixed(3)),
      duration: parseFloat(els.fxDurationSlider.value) || 0.55,
      intensity: parseFloat(els.fxIntensitySlider.value) || 1.0,
      x: Number(state.fxTargetX.toFixed(4)),
      y: Number(state.fxTargetY.toFixed(4)),
      color: state.fxSelectedColor || "gold",
      sfx: els.fxSfxSelect.value || "none",
      sfx_volume: 0.9,
    };
    const nextList = [...(clip.effects || []), newFx];
    await persistClipEffects(clip, nextList);
    toast(t("toast_fx_added", { t: curTime.toFixed(2) }), "ok");
  }

  async function removeEffectFromModalClip(fxId) {
    const clip = getActiveModalClip();
    if (!clip) return;
    const nextList = (clip.effects || []).filter((e) => e.id !== fxId);
    await persistClipEffects(clip, nextList);
    toast(t("toast_fx_removed"));
  }

  function switchFxViewMode(mode) {
    const clip = getActiveModalClip();
    if (!clip) return;
    state.fxViewMode = mode;
    const isOrig = mode === "orig";
    els.btnFxViewOrig.classList.toggle("active", isOrig);
    els.btnFxViewRendered.classList.toggle("active", !isOrig);

    const prevTime = els.modalVideo.currentTime || 0;
    els.modalVideo.src = isOrig ? clip.stream_url : state.fxPreviewUrl || clip.stream_url;
    els.modalVideo.load();
    if (isOrig) {
      els.modalVideo.currentTime = Math.min(prevTime, clip.duration || prevTime);
    } else {
      els.modalVideo.play().catch(() => {});
    }
    syncFxPresetDetails(false);
    updateFxTimeUI();
  }

  async function activateFxPreviewTab() {
    const clip = getActiveModalClip();
    if (!clip || state.fxRenderingPreview) return;
    if (!(clip.effects || []).length) {
      toast(t("toast_fx_preview_empty"), "err");
      return;
    }

    const currentSig = computeFxSignature(clip);
    if (state.fxPreviewUrl && state.fxRenderedSignature === currentSig) {
      switchFxViewMode("rendered");
      return;
    }

    state.fxRenderingPreview = true;
    syncFxPreviewTabState();
    try {
      const res = await apiJson(`/api/clips/${clip.id}/preview-fx`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          effects: clip.effects,
          sfx_volume: (parseFloat(els.sfxVolumeSlider.value) || 100) / 100,
        }),
      });
      state.fxPreviewUrl = res.preview_url;
      state.fxRenderedSignature = currentSig;
      if (state.modalClipId === clip.id) {
        switchFxViewMode("rendered");
        toast(t("toast_fx_preview_ready"), "ok");
      }
    } catch (err) {
      toast(t("toast_fx_preview_err", { err: err.message }), "err");
    } finally {
      state.fxRenderingPreview = false;
      syncFxPreviewTabState();
    }
  }

  function openClipFxModal(clipId) {
    const clip = state.clips.find((c) => c.id === clipId);
    if (!clip) return;
    state.modalClipId = clip.id;
    state.fxTargetX = 0.5;
    state.fxTargetY = 0.5;
    state.fxPreviewUrl = null;
    state.fxRenderedSignature = null;
    state.fxRenderingPreview = false;
    state.fxViewMode = "orig";

    els.modalContent.classList.add("modal-fx-wide");
    els.modalBodyGrid.classList.add("with-fx");
    els.fxTransportBar.classList.remove("hidden");
    els.fxTimelineWrap.classList.remove("hidden");
    els.fxPreviewBar.classList.remove("hidden");
    els.fxEditorPanel.classList.remove("hidden");

    els.btnFxViewOrig.classList.add("active");
    els.btnFxViewRendered.classList.remove("active");

    els.modalTitle.textContent = clip.name;
    els.modalSubtitle.textContent = `${clip.width}×${clip.height} • ${formatDuration(
      clip.duration
    )} • ${Math.round(clip.fps || 30)} fps • ${formatSize(clip.size)}`;

    // Pre-aim at suggested action peak when clip has Action DNA and no FX yet
    const hasPeak = clip.action_peak_sec !== null && clip.action_peak_sec !== undefined;
    state.pendingModalSeekTime = hasPeak && !(clip.effects || []).length ? Number(clip.action_peak_sec) : null;

    els.modalVideo.src = clip.stream_url;
    els.previewModal.classList.remove("hidden");

    syncFxPresetDetails(false);
    renderModalFxList();
    updateFxTimeUI();
    if (state.pendingModalSeekTime === null) {
      els.modalVideo.play().catch(() => {});
    }
  }

  function openPreviewModal(title, subtitle, videoUrl) {
    state.modalClipId = null;
    state.fxPreviewUrl = null;
    state.fxRenderedSignature = null;
    state.fxViewMode = "orig";

    els.modalContent.classList.remove("modal-fx-wide");
    els.modalBodyGrid.classList.remove("with-fx");
    els.fxTargetOverlay.classList.add("hidden");
    els.fxTransportBar.classList.add("hidden");
    els.fxTimelineWrap.classList.add("hidden");
    els.fxPreviewBar.classList.add("hidden");
    els.fxEditorPanel.classList.add("hidden");

    els.modalTitle.textContent = title;
    els.modalSubtitle.textContent = subtitle;
    els.modalVideo.src = videoUrl;
    els.previewModal.classList.remove("hidden");
    els.modalVideo.play().catch(() => {});
  }

  function closePreviewModal() {
    state.modalClipId = null;
    state.sfxAudioPlayer.pause();
    els.modalVideo.pause();
    els.modalVideo.removeAttribute("src");
    els.modalVideo.load();
    els.previewModal.classList.add("hidden");
  }

  // ── Language Switching Hook ────────────────────────────────────────────────

  els.langSwitch.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const chosen = btn.dataset.lang;
      if (chosen && chosen !== getLang()) setLang(chosen);
    });
  });

  onLangChange(() => {
    renderFfmpegBadge();
    renderUpdateUI();
    populateTransitionsSelect();
    populateFxControls();
    populateLyricsControls();
    renderClips();
    renderOutputs();
    renderResultMeta();
    syncHandoffButtons();
    syncAutoFxButton();
    updateDurations();
    updateRenderButton();
    if (state.modalClipId) {
      renderModalFxList();
      updateFxTimeUI();
    }
  });

  // ── Event Wiring ───────────────────────────────────────────────────────────

  // Zero-copy pickers & Studio Handoff
  els.btnTopAddFiles.addEventListener("click", triggerPickVideoFiles);
  els.btnHeroAddFiles.addEventListener("click", triggerPickVideoFiles);
  els.btnTopAddFolder.addEventListener("click", triggerPickFolder);
  els.btnHeroAddFolder.addEventListener("click", triggerPickFolder);
  els.btnTopLoadHandoff.addEventListener("click", loadLatestHandoff);
  els.btnHeroLoadHandoff.addEventListener("click", loadLatestHandoff);
  els.btnAutoFxPeaks.addEventListener("click", applyAutoFxPeaks);
  els.btnSaveProject.addEventListener("click", saveProjectDialog);
  els.btnOpenProject.addEventListener("click", openProjectDialog);
  els.btnStartAtDrop.addEventListener("click", jumpToNextMusicDrop);

  // Fallback browser inputs
  els.videoFileInput.addEventListener("change", () => {
    uploadVideoFiles(els.videoFileInput.files);
    els.videoFileInput.value = "";
  });
  els.musicFileInput.addEventListener("change", () => {
    if (els.musicFileInput.files?.length) {
      uploadMusicFile(els.musicFileInput.files[0]);
      els.musicFileInput.value = "";
    }
  });

  // Manual folder path import inside Hero details
  els.btnImportFolder.addEventListener("click", () => importFromFolder());
  els.folderPathInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") importFromFolder();
  });

  // Clip list sort / shuffle / clear (2-click inline confirm)
  els.btnSortName.addEventListener("click", () => {
    if (!state.clips.length) return;
    state.clips.sort((a, b) => a.name.localeCompare(b.name, locale(), { numeric: true }));
    renderClips();
    persistClipOrder();
    toast(t("toast_sorted_name"));
  });

  els.btnSortDuration.addEventListener("click", () => {
    if (!state.clips.length) return;
    state.clips.sort((a, b) => (a.duration || 0) - (b.duration || 0));
    renderClips();
    persistClipOrder();
    toast(t("toast_sorted_duration"));
  });

  els.btnShuffle.addEventListener("click", () => {
    if (state.clips.length < 2) return;
    for (let i = state.clips.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [state.clips[i], state.clips[j]] = [state.clips[j], state.clips[i]];
    }
    renderClips();
    persistClipOrder();
    toast(t("toast_shuffled"));
  });

  els.btnClearClips.addEventListener("click", () => {
    if (!state.clips.length) return;
    armInlineConfirm(
      els.btnClearClips,
      els.btnClearClipsText,
      () => t("btn_clear_clips"),
      () => t("btn_clear_clips_confirm"),
      async () => {
        try {
          await apiJson("/api/clips/clear", { method: "POST" });
          state.clips = [];
          state.loadedHandoffDir = null;
          renderClips();
          syncHandoffButtons();
          toast(t("toast_cleared"));
        } catch (err) {
          toast(err.message, "err");
        }
      }
    );
  });

  // Music picker & dropzone
  els.musicDropzone.addEventListener("click", () => {
    if (!state.music) triggerPickMusicFile();
  });
  els.btnPickMusic.addEventListener("click", (e) => {
    e.stopPropagation();
    triggerPickMusicFile();
  });
  els.btnChangeMusic.addEventListener("click", (e) => {
    e.stopPropagation();
    triggerPickMusicFile();
  });
  els.btnRemoveMusic.addEventListener("click", async (e) => {
    e.stopPropagation();
    try {
      await apiJson("/api/music", { method: "DELETE" });
      state.music = null;
      renderMusic();
      toast(t("toast_music_removed"));
    } catch (err) {
      toast(err.message, "err");
    }
  });

  ["dragenter", "dragover"].forEach((evt) => {
    els.musicDropzone.addEventListener(evt, (e) => {
      if (state.dragSrcIndex !== null) return;
      e.preventDefault();
      e.stopPropagation();
      els.musicDropzone.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    els.musicDropzone.addEventListener(evt, (e) => {
      if (state.dragSrcIndex !== null) return;
      e.preventDefault();
      e.stopPropagation();
      els.musicDropzone.classList.remove("drag-over");
    });
  });
  els.musicDropzone.addEventListener("drop", (e) => {
    if (state.dragSrcIndex !== null) return;
    dragDepth = 0;
    els.dragOverlay.classList.add("hidden");
    if (e.dataTransfer?.files?.length) {
      uploadMusicFile(e.dataTransfer.files[0]);
    }
  });

  // Global Window Drag & Drop (splits video & audio automatically)
  let dragDepth = 0;
  function isFileDrag(e) {
    return state.dragSrcIndex === null && Array.from(e.dataTransfer?.types || []).includes("Files");
  }
  window.addEventListener("dragenter", (e) => {
    if (!isFileDrag(e)) return;
    e.preventDefault();
    dragDepth++;
    els.dragOverlay.classList.remove("hidden");
  });
  window.addEventListener("dragover", (e) => {
    if (!isFileDrag(e)) return;
    e.preventDefault();
  });
  window.addEventListener("dragleave", (e) => {
    if (!isFileDrag(e)) return;
    e.preventDefault();
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) els.dragOverlay.classList.add("hidden");
  });
  window.addEventListener("drop", (e) => {
    if (!isFileDrag(e)) return;
    e.preventDefault();
    dragDepth = 0;
    els.dragOverlay.classList.add("hidden");
    const files = Array.from(e.dataTransfer?.files || []);
    if (!files.length) return;
    const videos = [];
    let audioFile = null;
    for (const f of files) {
      const ext = fileExt(f.name);
      if (AUDIO_EXTS.has(ext) && !audioFile) {
        audioFile = f;
      } else if (VIDEO_EXTS.has(ext) || (f.type || "").startsWith("video/")) {
        videos.push(f);
      } else if ((f.type || "").startsWith("audio/") && !audioFile) {
        audioFile = f;
      } else {
        videos.push(f);
      }
    }
    if (videos.length) uploadVideoFiles(videos);
    if (audioFile) uploadMusicFile(audioFile);
  });

  // Sliders & Controls
  const bindSlider = (slider, labelEl, suffix, onChange) => {
    if (!slider || !labelEl) return;
    labelEl.textContent = `${slider.value}${suffix}`;
    slider.addEventListener("input", () => {
      labelEl.textContent = `${slider.value}${suffix}`;
      if (onChange) onChange();
    });
  };

  bindSlider(els.musicVolumeSlider, els.musicVolumeVal, "%", scheduleProjectAutosave);
  bindSlider(els.origVolumeSlider, els.origVolumeVal, "%", scheduleProjectAutosave);
  bindSlider(els.sfxVolumeSlider, els.sfxVolumeVal, "%", scheduleProjectAutosave);
  bindSlider(els.musicFadeInSlider, els.musicFadeInVal, "s", scheduleProjectAutosave);
  bindSlider(els.musicFadeOutSlider, els.musicFadeOutVal, "s", scheduleProjectAutosave);
  bindSlider(els.transitionDurationSlider, els.transitionDurationVal, "s", () => {
    updateDurations();
    scheduleProjectAutosave();
  });
  bindSlider(els.videoFadeInSlider, els.videoFadeInVal, "s", scheduleProjectAutosave);
  bindSlider(els.videoFadeOutSlider, els.videoFadeOutVal, "s", scheduleProjectAutosave);
  bindSlider(els.fxIntensitySlider, els.fxIntensityVal, "x");
  bindSlider(els.fxDurationSlider, els.fxDurationVal, "s");
  bindSlider(els.lyricsScaleSlider, els.lyricsScaleVal, "x", scheduleProjectAutosave);
  bindSlider(els.lyricsOffsetSlider, els.lyricsOffsetVal, "s", scheduleProjectAutosave);

  els.lyricsEnabledCheck.addEventListener("change", () => {
    els.lyricsOptionsWrap.classList.toggle("hidden", !els.lyricsEnabledCheck.checked);
    scheduleProjectAutosave();
  });
  els.lyricsStyleSelect.addEventListener("change", () => {
    syncLyricsStyleDesc();
    scheduleProjectAutosave();
  });
  els.lyricsPosGroup.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      els.lyricsPosGroup.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.lyricsPosition = btn.dataset.pos || "upper";
      scheduleProjectAutosave();
    });
  });
  els.btnDetectLyrics.addEventListener("click", detectLyricsFromMusic);
  els.btnClearLyricsText.addEventListener("click", () => {
    els.lyricsTextInput.value = "";
    scheduleProjectAutosave();
  });
  els.lyricsTextInput.addEventListener("input", scheduleProjectAutosave);
  els.lyricsLangSelect.addEventListener("change", scheduleProjectAutosave);

  els.transitionSelect.addEventListener("change", () => {
    updateDurations();
    syncTransitionWhooshVisibility();
    scheduleProjectAutosave();
  });

  [
    els.musicStartInput,
    els.loopMusicCheck,
    els.smartDuckingCheck,
    els.normalizeClipAudioCheck,
    els.transitionWhooshCheck,
    els.beatSyncCheck,
    els.resolutionSelect,
    els.fpsSelect,
    els.qualitySelect,
    els.outputNameInput,
  ].forEach((el) => {
    if (!el) return;
    el.addEventListener("change", scheduleProjectAutosave);
    if (el.tagName === "INPUT" && (el.type === "text" || el.type === "number")) {
      el.addEventListener("input", scheduleProjectAutosave);
    }
  });

  els.btnMuteOrig.addEventListener("click", () => {
    els.origVolumeSlider.value = "0";
    els.origVolumeVal.textContent = "0%";
    scheduleProjectAutosave();
  });
  els.btnLowOrig.addEventListener("click", () => {
    els.origVolumeSlider.value = "25";
    els.origVolumeVal.textContent = "25%";
    scheduleProjectAutosave();
  });
  els.btnFullOrig.addEventListener("click", () => {
    els.origVolumeSlider.value = "100";
    els.origVolumeVal.textContent = "100%";
    scheduleProjectAutosave();
  });

  els.fitModeGroup.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      els.fitModeGroup.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.fitMode = btn.dataset.fit || "blur";
      scheduleProjectAutosave();
    });
  });

  // Render, Cancel, Output Folder, History Modal
  els.btnRender.addEventListener("click", startRender);
  els.btnCancelRender.addEventListener("click", async () => {
    if (!state.renderingJobId) return;
    try {
      await apiJson(`/api/render/${state.renderingJobId}/cancel`, { method: "POST" });
      els.renderStageText.textContent = t("render_cancelling");
    } catch (err) {
      toast(err.message, "err");
    }
  });

  const openOutputFolder = async () => {
    try {
      await apiJson("/api/open-output-folder", { method: "POST" });
    } catch (err) {
      toast(err.message, "err");
    }
  };
  els.btnOpenOutput.addEventListener("click", openOutputFolder);
  els.btnOpenResultFolder.addEventListener("click", openOutputFolder);
  els.btnDismissResult.addEventListener("click", () => {
    els.resultVideo.pause();
    els.resultCard.classList.add("hidden");
  });

  els.btnOpenHistory.addEventListener("click", openOutputsModal);
  els.btnCloseOutputs.addEventListener("click", closeOutputsModal);
  els.outputsBackdrop.addEventListener("click", closeOutputsModal);
  els.btnRefreshOutputs.addEventListener("click", refreshOutputs);

  // FX Modal Events
  els.btnCloseModal.addEventListener("click", closePreviewModal);
  els.modalBackdrop.addEventListener("click", closePreviewModal);
  els.modalVideo.addEventListener("timeupdate", updateFxTimeUI);
  els.modalVideo.addEventListener("loadedmetadata", () => {
    if (state.pendingModalSeekTime !== null && state.modalClipId && state.fxViewMode === "orig") {
      const target = Math.max(0, Math.min(els.modalVideo.duration || state.pendingModalSeekTime, state.pendingModalSeekTime));
      state.pendingModalSeekTime = null;
      els.modalVideo.currentTime = target;
      els.modalVideo.pause();
    }
    updateFxTimeUI();
    updateReticleVisual();
  });
  window.addEventListener("resize", () => {
    if (state.modalClipId) updateReticleVisual();
  });

  els.fxTargetOverlay.addEventListener("click", (e) => {
    const box = getRenderedVideoBox();
    const relX = (e.clientX - box.overlayRect.left - box.left) / Math.max(1, box.width);
    const relY = (e.clientY - box.overlayRect.top - box.top) / Math.max(1, box.height);
    state.fxTargetX = Math.max(0.02, Math.min(0.98, relX));
    state.fxTargetY = Math.max(0.02, Math.min(0.98, relY));
    updateReticleVisual();
  });

  els.btnFxCenterPoint.addEventListener("click", () => {
    state.fxTargetX = 0.5;
    state.fxTargetY = 0.5;
    updateReticleVisual();
  });

  const stepVideo = (deltaSec) => {
    els.modalVideo.pause();
    const dur = els.modalVideo.duration || 0;
    els.modalVideo.currentTime = Math.max(0, Math.min(dur, (els.modalVideo.currentTime || 0) + deltaSec));
    updateFxTimeUI();
  };
  els.btnStepBackBig.addEventListener("click", () => stepVideo(-0.5));
  els.btnStepBackFrame.addEventListener("click", () => {
    const clip = getActiveModalClip();
    const fps = clip && clip.fps > 10 ? clip.fps : 30;
    stepVideo(-1 / fps);
  });
  els.btnStepPlayPause.addEventListener("click", () => {
    if (els.modalVideo.paused) els.modalVideo.play().catch(() => {});
    else els.modalVideo.pause();
  });
  els.btnStepFwdFrame.addEventListener("click", () => {
    const clip = getActiveModalClip();
    const fps = clip && clip.fps > 10 ? clip.fps : 30;
    stepVideo(1 / fps);
  });
  els.btnStepFwdBig.addEventListener("click", () => stepVideo(0.5));

  els.fxTimelineTrack.addEventListener("click", (e) => {
    const clip = getActiveModalClip();
    if (!clip) return;
    const rect = els.fxTimelineTrack.getBoundingClientRect();
    const frac = Math.max(0, Math.min(1, (e.clientX - rect.left) / Math.max(1, rect.width)));
    const dur = (state.fxViewMode === "orig" ? clip.duration : els.modalVideo.duration) || clip.duration || 1;
    els.modalVideo.currentTime = frac * dur;
    updateFxTimeUI();
  });

  els.fxTypeSelect.addEventListener("change", () => syncFxPresetDetails(true));
  els.btnAddEffect.addEventListener("click", addEffectToModalClip);
  els.btnFxViewOrig.addEventListener("click", () => switchFxViewMode("orig"));
  els.btnFxViewRendered.addEventListener("click", activateFxPreviewTab);

  els.btnTestSfx.addEventListener("click", () => {
    const sfxId = els.fxSfxSelect.value;
    if (!sfxId || sfxId === "none") return;
    state.sfxAudioPlayer.pause();
    state.sfxAudioPlayer.src = `/api/sfx/${encodeURIComponent(sfxId)}?v=1`;
    state.sfxAudioPlayer.volume = Math.min(1, (parseFloat(els.sfxVolumeSlider.value) || 100) / 100);
    state.sfxAudioPlayer.currentTime = 0;
    state.sfxAudioPlayer.play().catch(() => {});
  });

  // ── App Auto-Update UI (GitHub Releases / Safe Git Mode) ───────────────────

  const updEls = {
    badge: $("appVersionBadge"),
    badgeDot: $("appVersionDot"),
    badgeText: $("appVersionText"),
    modal: $("updateModal"),
    backdrop: $("updateBackdrop"),
    btnClose: $("btnCloseUpdate"),
    modeTag: $("updateModeTag"),
    summaryCard: $("updateSummaryCard"),
    statusTitle: $("updateStatusTitle"),
    versionLine: $("updateVersionLine"),
    metaLine: $("updateMetaLine"),
    noticeBox: $("updateNoticeBox"),
    notesWrap: $("updateNotesWrap"),
    notesBody: $("updateNotesBody"),
    progressBox: $("updateProgressBox"),
    progressStage: $("updateProgressStage"),
    progressPct: $("updateProgressPct"),
    progressBar: $("updateProgressBar"),
    btnInstall: $("btnUpdateInstall"),
    btnInstallText: $("btnUpdateInstallText"),
    btnCheck: $("btnUpdateCheck"),
    btnSkip: $("btnUpdateSkip"),
    linkGithub: $("linkUpdateGithub"),
    chkAutoCheck: $("chkUpdateAutoCheck"),
  };

  const updateState = {
    info: null,
    checking: false,
    installing: false,
    pollTimer: null,
    reconnectTimer: null,
  };

  function formatBytesShort(bytes) {
    const n = Number(bytes || 0);
    if (!n || n <= 0) return "";
    if (n < 1024 * 1024) return `${Math.max(1, Math.round(n / 1024))} KB`;
    return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  }

  function applyUpdateStatus(info) {
    if (!info || typeof info !== "object") return;
    updateState.info = info;
    renderUpdateUI();
  }

  async function refreshUpdateStatusSilent() {
    try {
      const info = await apiJson("/api/update/status");
      applyUpdateStatus(info);
    } catch (_) {}
  }

  function renderUpdateUI() {
    const info = updateState.info;
    if (!updEls.badge || !info) return;

    const curVer = info.current_version || "2.0.2";
    const latest = info.latest || null;
    const latestVer = latest && latest.version ? latest.version : "";
    const avail = Boolean(info.update_available && latestVer);
    const badgeActive = Boolean(info.badge_visible && avail);

    updEls.badge.classList.toggle("has-update", badgeActive);
    updEls.badgeDot.classList.toggle("hidden", !badgeActive);
    updEls.badgeText.textContent = badgeActive ? `v${latestVer} ↑` : `v${curVer}`;
    updEls.badge.title = badgeActive
      ? t("upd_badge_available_title", { ver: latestVer })
      : t("upd_badge_title");

    if (!updEls.modal) return;

    if (info.is_git) {
      updEls.modeTag.classList.remove("hidden");
      updEls.modeTag.textContent = info.git_branch ? `Git · ${info.git_branch}` : "Git / Dev";
    } else {
      updEls.modeTag.classList.add("hidden");
    }

    updEls.summaryCard.classList.toggle("has-update", avail);
    if (updateState.checking) {
      updEls.statusTitle.textContent = t("upd_status_checking");
      updEls.versionLine.textContent = `v${curVer}`;
    } else if (avail) {
      updEls.statusTitle.textContent = t("upd_status_available");
      updEls.versionLine.textContent = `v${curVer} → v${latestVer}`;
    } else if (info.last_checked_at > 0) {
      updEls.statusTitle.textContent = t("upd_status_up_to_date");
      updEls.versionLine.textContent = `v${curVer}`;
    } else {
      updEls.statusTitle.textContent = t("upd_status_not_checked");
      updEls.versionLine.textContent = `v${curVer}`;
    }

    const metaParts = [];
    if (avail && latest) {
      if (latest.published_at) {
        const d = new Date(latest.published_at);
        if (!Number.isNaN(d.getTime())) {
          metaParts.push(t("upd_meta_published", { date: d.toLocaleDateString(locale()) }));
        }
      }
      if (latest.asset_size) {
        metaParts.push(t("upd_meta_size", { size: formatBytesShort(latest.asset_size) }));
      }
    } else if (info.last_checked_at > 0) {
      const d = new Date(info.last_checked_at * 1000);
      metaParts.push(t("upd_meta_last_checked", { time: d.toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" }) }));
    }
    updEls.metaLine.textContent = metaParts.join(" · ");

    updEls.noticeBox.classList.add("hidden");
    updEls.noticeBox.classList.remove("is-error", "is-info");
    if (info.last_error) {
      updEls.noticeBox.textContent = info.last_error;
      updEls.noticeBox.classList.add("is-error");
      updEls.noticeBox.classList.remove("hidden");
    } else if (info.busy_reason === "render") {
      updEls.noticeBox.textContent = t("upd_notice_busy_render");
      updEls.noticeBox.classList.remove("hidden");
    } else if (info.busy_reason === "lyrics") {
      updEls.noticeBox.textContent = t("upd_notice_busy_lyrics");
      updEls.noticeBox.classList.remove("hidden");
    } else if (avail && info.install_mode === "git_dirty") {
      updEls.noticeBox.textContent = t("upd_notice_git_dirty");
      updEls.noticeBox.classList.remove("hidden");
    } else if (avail && info.install_mode === "git_clean") {
      updEls.noticeBox.textContent = t("upd_notice_git_clean", { branch: info.git_branch || "main" });
      updEls.noticeBox.classList.add("is-info");
      updEls.noticeBox.classList.remove("hidden");
    }

    const notes = latest && latest.body ? latest.body.trim() : "";
    if (notes && (avail || info.last_checked_at > 0)) {
      updEls.notesBody.textContent = notes;
      updEls.notesWrap.classList.remove("hidden");
    } else {
      updEls.notesWrap.classList.add("hidden");
    }

    const canInstall = avail && info.can_auto_update && !info.busy && !updateState.installing;
    updEls.btnInstall.classList.toggle("hidden", !avail || !info.can_auto_update);
    updEls.btnInstall.disabled = !canInstall;
    updEls.btnInstallText.textContent =
      info.install_mode === "git_clean" ? t("upd_btn_install_git") : t("upd_btn_install");

    updEls.btnCheck.disabled = updateState.checking || updateState.installing;
    const checkSpan = updEls.btnCheck.querySelector("span");
    if (checkSpan) {
      checkSpan.textContent = updateState.checking ? t("upd_btn_checking") : t("upd_btn_check");
    }

    if (avail && !updateState.installing) {
      updEls.btnSkip.classList.remove("hidden");
      updEls.btnSkip.textContent = info.is_skipped
        ? t("upd_btn_unskip", { ver: latestVer })
        : t("upd_btn_skip");
    } else {
      updEls.btnSkip.classList.add("hidden");
    }

    updEls.linkGithub.href = (latest && latest.html_url) || info.releases_url || "https://github.com/PHPSmoker/Video-Montage/releases";
    updEls.chkAutoCheck.checked = Boolean(info.auto_check);
  }

  function openUpdateModal() {
    if (!updEls.modal) return;
    updEls.modal.classList.remove("hidden");
    renderUpdateUI();
    refreshUpdateStatusSilent();
  }

  function closeUpdateModal() {
    if (!updEls.modal || updateState.installing) return;
    updEls.modal.classList.add("hidden");
  }

  function formatUpdateStageText(stage, fallback) {
    const key = `upd_stage_${stage}`;
    const localized = t(key);
    return localized !== key ? localized : (fallback || stage);
  }

  function stopUpdatePolling() {
    if (updateState.pollTimer) {
      clearInterval(updateState.pollTimer);
      updateState.pollTimer = null;
    }
    if (updateState.reconnectTimer) {
      clearInterval(updateState.reconnectTimer);
      updateState.reconnectTimer = null;
    }
  }

  function startReconnectWait(targetVer) {
    if (updateState.reconnectTimer) return;
    if (updateState.pollTimer) {
      clearInterval(updateState.pollTimer);
      updateState.pollTimer = null;
    }
    updEls.progressBox.classList.remove("hidden");
    updEls.progressStage.textContent = t("upd_stage_waiting");
    updEls.progressPct.textContent = "99%";
    updEls.progressBar.style.width = "99%";

    let sawDown = false;
    let attempts = 0;
    updateState.reconnectTimer = setInterval(async () => {
      attempts += 1;
      try {
        const resp = await fetch(`/api/status?_ts=${Date.now()}`, { cache: "no-store" });
        if (resp.ok) {
          const data = await resp.json();
          const newVer = data.app_version || "";
          if (sawDown || (targetVer && newVer === targetVer) || attempts >= 6) {
            stopUpdatePolling();
            try {
              sessionStorage.setItem("vms_updated_to", newVer || targetVer || "");
            } catch (_) {}
            window.location.reload();
          }
        }
      } catch (_) {
        sawDown = true;
      }
    }, 1200);
  }

  async function runManualUpdateCheck() {
    if (updateState.checking || updateState.installing) return;
    updateState.checking = true;
    renderUpdateUI();
    try {
      const info = await apiJson("/api/update/check", { method: "POST" });
      updateState.checking = false;
      applyUpdateStatus(info);
      if (info.last_error) {
        toast(info.last_error, "err");
      } else if (info.update_available && info.latest) {
        toast(t("upd_toast_available", { ver: info.latest.version }), "ok");
      } else {
        toast(t("upd_toast_up_to_date", { ver: info.current_version }), "ok");
      }
    } catch (err) {
      updateState.checking = false;
      renderUpdateUI();
      toast(err.message, "err");
    }
  }

  async function startAppUpdateInstall() {
    if (updateState.installing) return;
    const targetVer = updateState.info && updateState.info.latest ? updateState.info.latest.version : "";
    updateState.installing = true;
    updEls.progressBox.classList.remove("hidden");
    updEls.progressStage.textContent = t("upd_stage_checking");
    updEls.progressPct.textContent = "5%";
    updEls.progressBar.style.width = "5%";
    renderUpdateUI();

    try {
      await apiJson("/api/update/apply", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reopen_browser: false }),
      });

      updateState.pollTimer = setInterval(async () => {
        try {
          const job = await apiJson("/api/update/progress");
          const pct = Math.max(0, Math.min(100, Number(job.progress || 0)));
          updEls.progressPct.textContent = `${pct}%`;
          updEls.progressBar.style.width = `${pct}%`;
          updEls.progressStage.textContent = formatUpdateStageText(job.stage, job.message);

          if (job.status === "restarting") {
            startReconnectWait(job.target_version || targetVer);
          } else if (job.status === "error") {
            stopUpdatePolling();
            updateState.installing = false;
            updEls.progressBox.classList.add("hidden");
            toast(job.error || "Update failed", "err");
            await refreshUpdateStatusSilent();
          } else if (job.status === "done") {
            stopUpdatePolling();
            updateState.installing = false;
            updEls.progressBox.classList.add("hidden");
            await refreshUpdateStatusSilent();
          }
        } catch (_) {
          startReconnectWait(targetVer);
        }
      }, 500);
    } catch (err) {
      updateState.installing = false;
      updEls.progressBox.classList.add("hidden");
      renderUpdateUI();
      toast(err.message, "err");
    }
  }

  if (updEls.badge) {
    updEls.badge.addEventListener("click", openUpdateModal);
    updEls.btnClose.addEventListener("click", closeUpdateModal);
    updEls.backdrop.addEventListener("click", closeUpdateModal);
    updEls.btnCheck.addEventListener("click", runManualUpdateCheck);
    updEls.btnInstall.addEventListener("click", startAppUpdateInstall);

    updEls.btnSkip.addEventListener("click", async () => {
      if (!updateState.info || !updateState.info.latest) return;
      const latestVer = updateState.info.latest.version || "";
      const nextSkip = updateState.info.is_skipped ? "" : latestVer;
      try {
        const info = await apiJson("/api/update/preferences", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ skipped_version: nextSkip }),
        });
        applyUpdateStatus(info);
        if (nextSkip) toast(t("upd_toast_skipped", { ver: latestVer }));
      } catch (err) {
        toast(err.message, "err");
      }
    });

    updEls.chkAutoCheck.addEventListener("change", async () => {
      try {
        const info = await apiJson("/api/update/preferences", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ auto_check: updEls.chkAutoCheck.checked }),
        });
        applyUpdateStatus(info);
        toast(t("upd_toast_pref_saved"));
      } catch (err) {
        toast(err.message, "err");
      }
    });
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!els.previewModal.classList.contains("hidden")) closePreviewModal();
      if (!els.outputsModal.classList.contains("hidden")) closeOutputsModal();
      if (updEls.modal && !updEls.modal.classList.contains("hidden")) closeUpdateModal();
    }
  });

  init();
})();
