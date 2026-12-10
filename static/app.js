(() => {
  "use strict";

  const {
    t,
    clipWord,
    transitionLabel,
    transitionGroup,
    translateStage,
    applyStaticTranslations,
    setLang,
    getLang,
    locale,
  } = window.I18N;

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
    dragSrcIndex: null,
    ffmpegInfo: null,
    lastResult: null,
    // Stan edytora efektów w modalu
    modalClipId: null,
    fxTargetX: 0.5,
    fxTargetY: 0.5,
    fxSelectedColor: "gold",
    fxPreviewUrl: null,
    fxViewMode: "orig", // "orig" | "rendered"
    sfxAudioPlayer: new Audio(),
  };

  // ── Elementy DOM ──────────────────────────────────────────────
  const $ = (id) => document.getElementById(id);

  const els = {
    langSwitch: $("langSwitch"),
    ffmpegBadge: $("ffmpegBadge"),
    ffmpegBadgeText: $("ffmpegBadgeText"),
    btnOpenOutput: $("btnOpenOutput"),
    videoDropzone: $("videoDropzone"),
    videoFileInput: $("videoFileInput"),
    btnPickVideos: $("btnPickVideos"),
    uploadProgressWrap: $("uploadProgressWrap"),
    uploadProgressLabel: $("uploadProgressLabel"),
    uploadProgressPct: $("uploadProgressPct"),
    uploadProgressBar: $("uploadProgressBar"),
    folderPathInput: $("folderPathInput"),
    btnBrowseFolder: $("btnBrowseFolder"),
    folderRecursive: $("folderRecursive"),
    btnImportFolder: $("btnImportFolder"),

    clipCountBadge: $("clipCountBadge"),
    rawDurationText: $("rawDurationText"),
    estDurationText: $("estDurationText"),
    btnSortName: $("btnSortName"),
    btnSortDuration: $("btnSortDuration"),
    btnShuffle: $("btnShuffle"),
    btnClearClips: $("btnClearClips"),
    dragHint: $("dragHint"),
    clipsEmptyState: $("clipsEmptyState"),
    clipsList: $("clipsList"),

    musicDropzone: $("musicDropzone"),
    musicFileInput: $("musicFileInput"),
    musicEmptyView: $("musicEmptyView"),
    musicLoadedView: $("musicLoadedView"),
    musicFileName: $("musicFileName"),
    musicFileMeta: $("musicFileMeta"),
    musicAudioPreview: $("musicAudioPreview"),
    btnChangeMusic: $("btnChangeMusic"),
    btnRemoveMusic: $("btnRemoveMusic"),

    musicVolumeSlider: $("musicVolumeSlider"),
    musicVolumeVal: $("musicVolumeVal"),
    origVolumeSlider: $("origVolumeSlider"),
    origVolumeVal: $("origVolumeVal"),
    sfxVolumeSlider: $("sfxVolumeSlider"),
    sfxVolumeVal: $("sfxVolumeVal"),
    btnMuteOrig: $("btnMuteOrig"),
    btnLowOrig: $("btnLowOrig"),
    btnFullOrig: $("btnFullOrig"),
    musicStartInput: $("musicStartInput"),
    loopMusicCheck: $("loopMusicCheck"),
    musicFadeInSlider: $("musicFadeInSlider"),
    musicFadeInVal: $("musicFadeInVal"),
    musicFadeOutSlider: $("musicFadeOutSlider"),
    musicFadeOutVal: $("musicFadeOutVal"),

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
    btnClearLyricsText: $("btnClearLyricsText"),
    lyricsTextInput: $("lyricsTextInput"),

    transitionSelect: $("transitionSelect"),
    transitionDurationSlider: $("transitionDurationSlider"),
    transitionDurationVal: $("transitionDurationVal"),
    videoFadeInSlider: $("videoFadeInSlider"),
    videoFadeInVal: $("videoFadeInVal"),
    videoFadeOutSlider: $("videoFadeOutSlider"),
    videoFadeOutVal: $("videoFadeOutVal"),

    resolutionSelect: $("resolutionSelect"),
    fitModeGroup: $("fitModeGroup"),
    fpsSelect: $("fpsSelect"),
    qualitySelect: $("qualitySelect"),
    outputNameInput: $("outputNameInput"),

    btnRender: $("btnRender"),
    renderProgressBox: $("renderProgressBox"),
    renderStageText: $("renderStageText"),
    renderPctText: $("renderPctText"),
    renderProgressBar: $("renderProgressBar"),
    renderTimeText: $("renderTimeText"),
    btnCancelRender: $("btnCancelRender"),
    renderErrorBox: $("renderErrorBox"),

    resultCard: $("resultCard"),
    resultMetaText: $("resultMetaText"),
    resultVideo: $("resultVideo"),
    btnDownloadResult: $("btnDownloadResult"),
    btnOpenResultFolder: $("btnOpenResultFolder"),

    outputsCountBadge: $("outputsCountBadge"),
    outputsList: $("outputsList"),
    btnRefreshOutputs: $("btnRefreshOutputs"),

    previewModal: $("previewModal"),
    modalBackdrop: $("modalBackdrop"),
    modalContent: $("modalContent"),
    modalBodyGrid: $("modalBodyGrid"),
    modalTitle: $("modalTitle"),
    modalSubtitle: $("modalSubtitle"),
    modalVideoWrap: $("modalVideoWrap"),
    modalVideo: $("modalVideo"),
    btnCloseModal: $("btnCloseModal"),

    // Elementy Impact FX Studio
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
    btnRenderFxPreview: $("btnRenderFxPreview"),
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
    fxListCount: $("fxListCount"),
    fxListItems: $("fxListItems"),

    toastContainer: $("toastContainer"),
  };

  // ── Pomocnicze funkcje ────────────────────────────────────────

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

  function toast(msg, type = "info") {
    const el = document.createElement("div");
    el.className = `toast ${type === "ok" ? "toast-ok" : type === "err" ? "toast-err" : ""}`;
    el.textContent = msg;
    els.toastContainer.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(8px)";
      el.style.transition = "all 0.2s";
      setTimeout(() => el.remove(), 220);
    }, 3800);
  }

  async function apiJson(url, options = {}) {
    const resp = await fetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || t("err_server", { code: resp.status }));
    }
    return data;
  }

  // ── Przełącznik języka PL / EN ────────────────────────────────

  function syncLangButtons() {
    const activeLang = getLang();
    els.langSwitch.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.lang === activeLang);
    });
  }

  function renderFfmpegBadge() {
    if (!state.ffmpegInfo) return;
    if (state.ffmpegInfo.ok) {
      els.ffmpegBadge.className = "status-pill status-ok";
      els.ffmpegBadgeText.textContent = t("ffmpeg_ready");
      els.ffmpegBadge.title = `${state.ffmpegInfo.version}\n${t("ffmpeg_path_label")}: ${state.ffmpegInfo.path}`;
    } else {
      els.ffmpegBadge.className = "status-pill status-err";
      els.ffmpegBadgeText.textContent = t("ffmpeg_missing");
      els.ffmpegBadge.title = state.ffmpegInfo.version;
    }
  }

  function renderResultMeta() {
    const r = state.lastResult;
    if (!r) return;
    els.resultMetaText.textContent = `${r.filename} • ${r.width}×${r.height} • ${formatDuration(
      r.duration
    )} • ${formatSize(r.size)} • ${r.clips_count} ${clipWord(r.clips_count)}`;
  }

  function applyLanguage(lang) {
    setLang(lang);
    syncLangButtons();
    renderFfmpegBadge();
    populateTransitionsSelect();
    populateFxControls();
    populateLyricsControls();
    renderClips();
    renderOutputs();
    renderResultMeta();
    updateRenderButton();
    if (state.modalClipId) {
      renderModalFxList();
      updateFxTimeUI();
    }
  }

  // ── Ładowanie początkowe ──────────────────────────────────────

  async function init() {
    applyStaticTranslations();
    syncLangButtons();
    updateRenderButton();

    try {
      const data = await apiJson("/api/status");
      state.ffmpegInfo = {
        ok: Boolean(data.ffmpeg_ok),
        path: data.ffmpeg_path || "",
        version: data.ffmpeg_version || "",
      };
      renderFfmpegBadge();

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

      renderClips();
      renderMusic();
      renderOutputs();
      updateRenderButton();
    } catch (err) {
      toast(t("toast_connect_err", { err: err.message }), "err");
    }
  }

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

  function getEstimatedMontageSeconds() {
    if (!state.clips.length) return 25;
    const effDurs = state.clips.map(estimateClipDuration);
    const globalTrans = els.transitionSelect.value;
    const reqDur = parseFloat(els.transitionDurationSlider.value) || 0;
    let estTotal = effDurs[0] || 0;
    for (let i = 1; i < state.clips.length; i++) {
      const tName = state.clips[i].transition || globalTrans;
      let tDur = 0;
      if (tName !== "none" && reqDur > 0.05) {
        const maxAllowed = Math.min(effDurs[i - 1] * 0.42, effDurs[i] * 0.42);
        if (maxAllowed >= 0.12) tDur = Math.min(reqDur, maxAllowed);
      }
      estTotal += effDurs[i] - tDur;
    }
    return Math.max(5, Math.round(estTotal * 10) / 10);
  }

  async function detectLyricsFromMusic() {
    if (!state.music) {
      toast(t("toast_lyrics_need_music"), "err");
      return;
    }
    const btn = els.btnDetectLyrics;
    btn.disabled = true;
    btn.textContent = t("lyrics_btn_detecting");
    try {
      const duration = getEstimatedMontageSeconds();
      const res = await apiJson("/api/music/transcribe-lyrics", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          music_start: Math.max(0, parseFloat(els.musicStartInput.value) || 0),
          duration,
          loop_music: els.loopMusicCheck.checked,
          language: els.lyricsLangSelect.value || null,
          model_size: "small",
        }),
      });
      const count = (res.words || []).length;
      if (count > 0) {
        els.lyricsTextInput.value = res.formatted_text || "";
        toast(t("toast_lyrics_detected", { n: count, lang: (res.language || "auto").toUpperCase() }), "ok");
      } else {
        toast(t("toast_lyrics_empty"), "err");
      }
    } catch (err) {
      toast(t("toast_lyrics_err", { err: err.message }), "err");
    } finally {
      btn.disabled = false;
      btn.textContent = t("lyrics_btn_detect");
    }
  }

  // ── Kalkulacja czasu trwania kompilacji ───────────────────────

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

  function updateDurations() {
    const clips = state.clips;
    els.clipCountBadge.textContent = String(clips.length);
    if (!clips.length) {
      els.rawDurationText.textContent = "0:00";
      els.estDurationText.textContent = "0:00";
      return;
    }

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

    els.rawDurationText.textContent = formatDuration(rawTotal);
    els.estDurationText.textContent = formatDuration(Math.max(0, estTotal));
  }

  function updateRenderButton() {
    const busy = Boolean(state.renderingJobId);
    els.btnRender.disabled = busy || state.clips.length === 0;
    els.btnRender.textContent = busy
      ? t("btn_render_busy")
      : state.clips.length === 0
      ? t("btn_render_empty")
      : t("btn_render_ready", { n: state.clips.length, word: clipWord(state.clips.length) });
  }

  // ── Renderowanie listy klipów i Drag & Drop kolejności ────────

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

  function renderClips() {
    const hasClips = state.clips.length > 0;
    els.clipsEmptyState.classList.toggle("hidden", hasClips);
    els.dragHint.classList.toggle("hidden", !hasClips);
    els.clipsList.innerHTML = "";

    state.clips.forEach((clip, idx) => {
      const row = document.createElement("div");
      row.className = "clip-item";
      row.draggable = true;
      row.dataset.index = String(idx);
      row.dataset.id = clip.id;

      // Drag handle
      const handle = document.createElement("div");
      handle.className = "drag-handle";
      handle.textContent = "⋮⋮";
      handle.title = t("clip_drag_title");

      // Index
      const indexBadge = document.createElement("div");
      indexBadge.className = "clip-index";
      indexBadge.textContent = `#${idx + 1}`;

      // Thumbnail + play preview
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
      playOverlay.textContent = "▶";
      const durBadge = document.createElement("span");
      durBadge.className = "clip-duration-badge";
      durBadge.textContent = formatDuration(clip.duration);
      thumbBtn.appendChild(playOverlay);
      thumbBtn.appendChild(durBadge);
      thumbBtn.addEventListener("click", () => openClipFxModal(clip.id));

      // Info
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
        <span class="badge">${clip.has_audio ? t("clip_has_audio") : t("clip_no_audio")}</span>
        <span class="badge">${formatSize(clip.size)}</span>
      `;
      const fxCount = (clip.effects || []).length;
      const btnFx = document.createElement("button");
      btnFx.type = "button";
      btnFx.className = `clip-fx-btn ${fxCount > 0 ? "has-fx" : ""}`;
      btnFx.textContent = fxCount > 0 ? t("clip_fx_btn_count", { n: fxCount }) : t("clip_fx_btn");
      btnFx.title = t("clip_fx_btn_title");
      btnFx.addEventListener("click", () => openClipFxModal(clip.id));
      metaRow.appendChild(btnFx);

      if (idx > 0) {
        metaRow.appendChild(buildClipTransitionSelect(clip));
      }

      info.appendChild(nameEl);
      info.appendChild(metaRow);

      // Controls (up/down/delete)
      const controls = document.createElement("div");
      controls.className = "clip-controls";

      const btnUp = document.createElement("button");
      btnUp.type = "button";
      btnUp.className = "icon-btn";
      btnUp.textContent = "↑";
      btnUp.title = t("clip_move_up");
      btnUp.disabled = idx === 0;
      btnUp.addEventListener("click", () => moveClip(idx, idx - 1));

      const btnDown = document.createElement("button");
      btnDown.type = "button";
      btnDown.className = "icon-btn";
      btnDown.textContent = "↓";
      btnDown.title = t("clip_move_down");
      btnDown.disabled = idx === state.clips.length - 1;
      btnDown.addEventListener("click", () => moveClip(idx, idx + 1));

      const btnDel = document.createElement("button");
      btnDel.type = "button";
      btnDel.className = "icon-btn icon-btn-del";
      btnDel.textContent = "✕";
      btnDel.title = t("clip_remove");
      btnDel.addEventListener("click", () => deleteClip(clip.id));

      controls.append(btnUp, btnDown, btnDel);
      row.append(handle, indexBadge, thumbBtn, info, controls);

      // Drag & drop reorder events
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
        if (fromIdx !== toIdx) {
          moveClip(fromIdx, toIdx);
        }
      });

      els.clipsList.appendChild(row);
    });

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

  // ── Upload klipów wideo (XHR z paskiem postępu) ───────────────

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
          toast(t("toast_added_clips", { n: res.added.length }), "ok");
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

  // ── Import z lokalnego folderu ────────────────────────────────

  async function importFromFolder() {
    const path = els.folderPathInput.value.trim();
    if (!path) {
      toast(t("toast_enter_folder"), "err");
      return;
    }
    els.btnImportFolder.disabled = true;
    els.btnImportFolder.textContent = t("btn_importing_folder");
    try {
      const res = await apiJson("/api/clips/import-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          folder_path: path,
          recursive: els.folderRecursive.checked,
        }),
      });
      if (res.added && res.added.length) {
        state.clips.push(...res.added);
        renderClips();
        toast(t("toast_loaded_folder", { n: res.added.length }), "ok");
      }
      if (res.errors && res.errors.length) {
        toast(t("toast_skipped_files", { n: res.errors.length, err: res.errors[0] }), "err");
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      els.btnImportFolder.disabled = false;
      els.btnImportFolder.textContent = t("btn_import_folder");
    }
  }

  // ── Podkład muzyczny ──────────────────────────────────────────

  function renderMusic() {
    const m = state.music;
    if (!m) {
      els.musicEmptyView.classList.remove("hidden");
      els.musicLoadedView.classList.add("hidden");
      els.musicDropzone.classList.add("clickable");
      els.musicAudioPreview.removeAttribute("src");
      return;
    }
    els.musicEmptyView.classList.add("hidden");
    els.musicLoadedView.classList.remove("hidden");
    els.musicDropzone.classList.remove("clickable");
    els.musicFileName.textContent = m.name;
    els.musicFileMeta.textContent = `${formatDuration(m.duration)} • ${formatSize(m.size)} • ${(m.codec || "").toUpperCase()}`;
    els.musicAudioPreview.src = m.stream_url;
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
      state.music = res.music;
      renderMusic();
      toast(t("toast_music_ready", { dur: formatDuration(state.music.duration) }), "ok");
    } catch (err) {
      toast(t("toast_music_err", { err: err.message }), "err");
    }
  }

  // ── Lista wygenerowanych kompilacji ───────────────────────────

  function renderOutputs() {
    els.outputsCountBadge.textContent = String(state.outputs.length);
    els.outputsList.innerHTML = "";
    if (!state.outputs.length) {
      els.outputsList.innerHTML = `<div class="outputs-empty">${t("outputs_empty_html")}</div>`;
      return;
    }

    for (const out of state.outputs) {
      const row = document.createElement("div");
      row.className = "output-row";

      const info = document.createElement("div");
      info.className = "output-row-info";
      info.innerHTML = `
        <strong title="${out.filename}">${out.filename}</strong>
        <span>${formatSize(out.size)} • ${formatDate(out.modified)}</span>
      `;

      const actions = document.createElement("div");
      actions.className = "output-row-actions";

      const btnPlay = document.createElement("button");
      btnPlay.className = "btn btn-sm btn-secondary";
      btnPlay.textContent = t("btn_preview");
      btnPlay.addEventListener("click", () => {
        openPreviewModal(out.filename, `${formatSize(out.size)} • ${formatDate(out.modified)}`, out.url);
      });

      const btnDl = document.createElement("a");
      btnDl.className = "btn btn-sm btn-ghost";
      btnDl.textContent = "⬇";
      btnDl.title = t("btn_download_title");
      btnDl.href = out.download_url;
      btnDl.setAttribute("download", out.filename);

      const btnDel = document.createElement("button");
      btnDel.className = "btn btn-sm btn-danger-ghost";
      btnDel.textContent = "✕";
      btnDel.title = t("btn_delete_output_title");
      btnDel.addEventListener("click", async () => {
        if (!confirm(t("confirm_delete_output", { name: out.filename }))) return;
        try {
          await apiJson(`/api/outputs/${encodeURIComponent(out.filename)}`, { method: "DELETE" });
          await refreshOutputs();
          toast(t("toast_output_deleted"), "ok");
        } catch (err) {
          toast(err.message, "err");
        }
      });

      actions.append(btnPlay, btnDl, btnDel);
      row.append(info, actions);
      els.outputsList.appendChild(row);
    }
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

  // ── Renderowanie kompilacji ───────────────────────────────────

  async function startRender() {
    if (!state.clips.length || state.renderingJobId) return;
    els.renderErrorBox.classList.add("hidden");
    els.renderProgressBox.classList.remove("hidden");
    els.renderProgressBar.style.width = "1%";
    els.renderPctText.textContent = "0%";
    els.renderStageText.textContent = t("render_starting");
    els.renderTimeText.textContent = t("render_elapsed", { s: 0 });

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
      lyrics_enabled: Boolean(els.lyricsEnabledCheck?.checked),
      lyrics_mode: (els.lyricsTextInput?.value || "").trim() ? "manual" : "auto",
      lyrics_style: els.lyricsStyleSelect?.value || "kinetic_bold",
      lyrics_position: state.lyricsPosition || "upper",
      lyrics_accent_color: state.lyricsAccentColor || "cyan",
      lyrics_scale: parseFloat(els.lyricsScaleSlider?.value) || 1.0,
      lyrics_offset: parseFloat(els.lyricsOffsetSlider?.value) || 0.0,
      lyrics_language: els.lyricsLangSelect?.value || null,
      lyrics_text: (els.lyricsTextInput?.value || "").trim() || null,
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
        els.renderStageText.textContent = translateStage(job.stage) || t("render_processing");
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
          setTimeout(() => els.renderProgressBox.classList.add("hidden"), 1200);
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

  // ── Modal podglądu i Edytor Efektów Impact FX ─────────────────

  function getActiveModalClip() {
    if (!state.modalClipId) return null;
    return state.clips.find((c) => c.id === state.modalClipId) || null;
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
      opt.textContent = `${p.icon || "⚡"} ${fxLabel(p)}`;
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

  function syncFxPresetDetails(applyDefaults = true) {
    const preset = state.effectPresets.find((p) => p.id === els.fxTypeSelect.value);
    if (!preset) return;
    els.fxTypeDesc.textContent = fxDesc(preset);
    els.fxColorGroup.classList.toggle("hidden", !preset.uses_color);
    els.fxPointHint.classList.toggle("hidden", !preset.uses_point);
    els.fxTargetOverlay.classList.toggle("hidden", !state.modalClipId || state.fxViewMode !== "orig" || !preset.uses_point);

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
    els.fxPointCoords.textContent = `X: ${Math.round(state.fxTargetX * 100)}% • Y: ${Math.round(state.fxTargetY * 100)}%`;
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
    els.btnAddEffect.textContent = t("fx_add_btn", { t: cur.toFixed(2) });
  }

  function renderModalFxList() {
    const clip = getActiveModalClip();
    if (!clip) return;
    const fxList = clip.effects || [];
    els.fxListCount.textContent = String(fxList.length);
    els.fxListItems.innerHTML = "";
    els.fxTimelineMarkers.innerHTML = "";

    const dur = Math.max(0.1, clip.duration || 1);

    if (!fxList.length) {
      els.fxListItems.innerHTML = `<div class="fx-list-empty">${t("fx_list_empty")}</div>`;
      return;
    }

    for (const fx of fxList) {
      const preset = state.effectPresets.find((p) => p.id === fx.type);
      const hex = colorHex(fx.color);

      // Pin na osi czasu
      const pin = document.createElement("button");
      pin.type = "button";
      pin.className = "fx-marker-pin";
      pin.style.left = `${Math.max(0, Math.min(100, (fx.time / dur) * 100))}%`;
      pin.style.background = hex;
      pin.style.color = hex;
      pin.title = `${preset ? preset.icon : "⚡"} ${fxLabel(preset) || fx.type} @ ${fx.time.toFixed(2)}s`;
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

      // Wiersz na liście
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
      const sfxTxt = fx.sfx && fx.sfx !== "none" ? ` • 🔊 ${sfxLabel(fx.sfx)}` : "";
      txt.innerHTML = `
        <strong>${preset ? preset.icon : "⚡"} ${fxLabel(preset) || fx.type}</strong>
        <span>@${fx.time.toFixed(2)}s • ${fx.duration}s • ${fx.intensity}x${sfxTxt}</span>
      `;

      main.append(dot, txt);

      const btnDel = document.createElement("button");
      btnDel.type = "button";
      btnDel.className = "icon-btn icon-btn-del";
      btnDel.textContent = "✕";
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
      renderModalFxList();
      renderClips();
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
    els.modalVideo.src = isOrig ? clip.stream_url : (state.fxPreviewUrl || clip.stream_url);
    els.modalVideo.load();
    if (isOrig) {
      els.modalVideo.currentTime = Math.min(prevTime, clip.duration || prevTime);
    } else {
      els.modalVideo.play().catch(() => {});
    }
    syncFxPresetDetails(false);
    updateFxTimeUI();
  }

  async function renderSingleClipFxPreview() {
    const clip = getActiveModalClip();
    if (!clip) return;
    if (!(clip.effects || []).length) {
      toast(t("toast_fx_preview_empty"), "err");
      return;
    }
    els.btnRenderFxPreview.disabled = true;
    els.btnRenderFxPreview.textContent = t("fx_btn_rendering_preview");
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
      els.btnFxViewRendered.disabled = false;
      switchFxViewMode("rendered");
      toast(t("toast_fx_preview_ready"), "ok");
    } catch (err) {
      toast(t("toast_fx_preview_err", { err: err.message }), "err");
    } finally {
      els.btnRenderFxPreview.disabled = false;
      els.btnRenderFxPreview.textContent = t("fx_btn_render_preview");
    }
  }

  function openClipFxModal(clipId) {
    const clip = state.clips.find((c) => c.id === clipId);
    if (!clip) return;
    state.modalClipId = clip.id;
    state.fxTargetX = 0.5;
    state.fxTargetY = 0.5;
    state.fxPreviewUrl = null;
    state.fxViewMode = "orig";

    els.modalContent.classList.add("modal-fx-wide");
    els.modalBodyGrid.classList.add("with-fx");
    els.fxTransportBar.classList.remove("hidden");
    els.fxTimelineWrap.classList.remove("hidden");
    els.fxPreviewBar.classList.remove("hidden");
    els.fxEditorPanel.classList.remove("hidden");

    els.btnFxViewOrig.classList.add("active");
    els.btnFxViewRendered.classList.remove("active");
    els.btnFxViewRendered.disabled = true;

    els.modalTitle.textContent = clip.name;
    els.modalSubtitle.textContent = `${clip.width}×${clip.height} • ${formatDuration(clip.duration)} • ${Math.round(clip.fps || 30)} fps • ${formatSize(clip.size)}`;
    els.modalVideo.src = clip.stream_url;
    els.previewModal.classList.remove("hidden");

    syncFxPresetDetails(false);
    renderModalFxList();
    updateFxTimeUI();
    els.modalVideo.play().catch(() => {});
  }

  function openPreviewModal(title, subtitle, videoUrl) {
    state.modalClipId = null;
    state.fxPreviewUrl = null;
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

  // ── Podpięcie zdarzeń UI ──────────────────────────────────────

  // Przełącznik języka PL / EN
  els.langSwitch.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const chosen = btn.dataset.lang;
      if (chosen && chosen !== getLang()) {
        applyLanguage(chosen);
      }
    });
  });

  // Dropzone wideo
  els.videoDropzone.addEventListener("click", (e) => {
    if (e.target === els.btnPickVideos) return;
    els.videoFileInput.click();
  });
  els.btnPickVideos.addEventListener("click", () => els.videoFileInput.click());
  els.videoFileInput.addEventListener("change", () => {
    uploadVideoFiles(els.videoFileInput.files);
    els.videoFileInput.value = "";
  });

  ["dragenter", "dragover"].forEach((evt) => {
    els.videoDropzone.addEventListener(evt, (e) => {
      if (state.dragSrcIndex !== null) return;
      e.preventDefault();
      els.videoDropzone.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    els.videoDropzone.addEventListener(evt, (e) => {
      if (state.dragSrcIndex !== null) return;
      e.preventDefault();
      els.videoDropzone.classList.remove("drag-over");
    });
  });
  els.videoDropzone.addEventListener("drop", (e) => {
    if (state.dragSrcIndex !== null) return;
    if (e.dataTransfer?.files?.length) {
      uploadVideoFiles(e.dataTransfer.files);
    }
  });

  // Import folderu
  els.btnImportFolder.addEventListener("click", importFromFolder);
  els.folderPathInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") importFromFolder();
  });
  els.btnBrowseFolder.addEventListener("click", async () => {
    els.btnBrowseFolder.disabled = true;
    try {
      const res = await apiJson("/api/browse-folder", { method: "POST" });
      if (res.path) {
        els.folderPathInput.value = res.path;
        await importFromFolder();
      } else if (res.supported === false) {
        toast(t("toast_browse_unsupported"), "err");
      }
    } catch (err) {
      toast(err.message, "err");
    } finally {
      els.btnBrowseFolder.disabled = false;
    }
  });

  // Sortowanie / tasowanie / czyszczenie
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

  els.btnClearClips.addEventListener("click", async () => {
    if (!state.clips.length) return;
    if (!confirm(t("confirm_clear_clips", { n: state.clips.length }))) return;
    try {
      await apiJson("/api/clips/clear", { method: "POST" });
      state.clips = [];
      renderClips();
      toast(t("toast_cleared"));
    } catch (err) {
      toast(err.message, "err");
    }
  });

  // Podkład muzyczny
  els.musicDropzone.addEventListener("click", () => {
    if (!state.music) els.musicFileInput.click();
  });
  els.btnChangeMusic.addEventListener("click", (e) => {
    e.stopPropagation();
    els.musicFileInput.click();
  });
  els.musicFileInput.addEventListener("change", () => {
    if (els.musicFileInput.files?.length) {
      uploadMusicFile(els.musicFileInput.files[0]);
      els.musicFileInput.value = "";
    }
  });

  ["dragenter", "dragover"].forEach((evt) => {
    els.musicDropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      els.musicDropzone.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    els.musicDropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      els.musicDropzone.classList.remove("drag-over");
    });
  });
  els.musicDropzone.addEventListener("drop", (e) => {
    if (e.dataTransfer?.files?.length) {
      uploadMusicFile(e.dataTransfer.files[0]);
    }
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

  // Suwaki i przełączniki
  const bindSlider = (slider, labelEl, suffix, onChange) => {
    const sync = () => {
      labelEl.textContent = `${slider.value}${suffix}`;
      if (onChange) onChange();
    };
    slider.addEventListener("input", sync);
    sync();
  };

  bindSlider(els.musicVolumeSlider, els.musicVolumeVal, "%");
  bindSlider(els.origVolumeSlider, els.origVolumeVal, "%");
  bindSlider(els.sfxVolumeSlider, els.sfxVolumeVal, "%");
  bindSlider(els.musicFadeInSlider, els.musicFadeInVal, "s");
  bindSlider(els.musicFadeOutSlider, els.musicFadeOutVal, "s");
  bindSlider(els.transitionDurationSlider, els.transitionDurationVal, "s", updateDurations);
  bindSlider(els.videoFadeInSlider, els.videoFadeInVal, "s");
  bindSlider(els.videoFadeOutSlider, els.videoFadeOutVal, "s");
  bindSlider(els.fxIntensitySlider, els.fxIntensityVal, "x");
  bindSlider(els.fxDurationSlider, els.fxDurationVal, "s");
  if (els.lyricsScaleSlider) bindSlider(els.lyricsScaleSlider, els.lyricsScaleVal, "x");
  if (els.lyricsOffsetSlider) bindSlider(els.lyricsOffsetSlider, els.lyricsOffsetVal, "s");

  if (els.lyricsEnabledCheck) {
    els.lyricsEnabledCheck.addEventListener("change", () => {
      els.lyricsOptionsWrap.classList.toggle("hidden", !els.lyricsEnabledCheck.checked);
    });
  }
  if (els.lyricsStyleSelect) {
    els.lyricsStyleSelect.addEventListener("change", syncLyricsStyleDesc);
  }
  if (els.lyricsPosGroup) {
    els.lyricsPosGroup.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        els.lyricsPosGroup.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.lyricsPosition = btn.dataset.pos || "upper";
      });
    });
  }
  if (els.btnDetectLyrics) {
    els.btnDetectLyrics.addEventListener("click", detectLyricsFromMusic);
  }
  if (els.btnClearLyricsText) {
    els.btnClearLyricsText.addEventListener("click", () => {
      els.lyricsTextInput.value = "";
    });
  }

  els.transitionSelect.addEventListener("change", updateDurations);

  els.btnMuteOrig.addEventListener("click", () => {
    els.origVolumeSlider.value = "0";
    els.origVolumeVal.textContent = "0%";
  });
  els.btnLowOrig.addEventListener("click", () => {
    els.origVolumeSlider.value = "25";
    els.origVolumeVal.textContent = "25%";
  });
  els.btnFullOrig.addEventListener("click", () => {
    els.origVolumeSlider.value = "100";
    els.origVolumeVal.textContent = "100%";
  });

  els.fitModeGroup.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      els.fitModeGroup.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.fitMode = btn.dataset.fit || "blur";
    });
  });

  // Render / Anuluj / Folder output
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
  els.btnRefreshOutputs.addEventListener("click", refreshOutputs);

  // Modal podglądu & Edytor Efektów Impact FX
  els.btnCloseModal.addEventListener("click", closePreviewModal);
  els.modalBackdrop.addEventListener("click", closePreviewModal);

  els.modalVideo.addEventListener("timeupdate", updateFxTimeUI);
  els.modalVideo.addEventListener("loadedmetadata", () => {
    updateFxTimeUI();
    updateReticleVisual();
  });
  window.addEventListener("resize", () => {
    if (state.modalClipId) updateReticleVisual();
  });

  // Kliknięcie w kadr wideo ustawia punkt uderzenia (X, Y)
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

  // Precyzyjne przesuwanie klatek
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

  // Kliknięcie w pasek osi czasu efektów przewija wideo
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
  els.btnRenderFxPreview.addEventListener("click", renderSingleClipFxPreview);
  els.btnFxViewOrig.addEventListener("click", () => switchFxViewMode("orig"));
  els.btnFxViewRendered.addEventListener("click", () => {
    if (state.fxPreviewUrl) switchFxViewMode("rendered");
  });

  // Odsłuch dźwięku SFX
  els.btnTestSfx.addEventListener("click", () => {
    const sfxId = els.fxSfxSelect.value;
    if (!sfxId || sfxId === "none") return;
    state.sfxAudioPlayer.pause();
    state.sfxAudioPlayer.src = `/api/sfx/${encodeURIComponent(sfxId)}?v=1`;
    state.sfxAudioPlayer.volume = Math.min(1, (parseFloat(els.sfxVolumeSlider.value) || 100) / 100);
    state.sfxAudioPlayer.currentTime = 0;
    state.sfxAudioPlayer.play().catch(() => {});
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !els.previewModal.classList.contains("hidden")) {
      closePreviewModal();
    }
  });

  init();
})();
