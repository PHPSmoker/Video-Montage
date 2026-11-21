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
    outputs: [],
    fitMode: "blur",
    renderingJobId: null,
    pollTimer: null,
    dragSrcIndex: null,
    ffmpegInfo: null,
    lastResult: null,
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
    btnMuteOrig: $("btnMuteOrig"),
    btnLowOrig: $("btnLowOrig"),
    btnFullOrig: $("btnFullOrig"),
    musicStartInput: $("musicStartInput"),
    loopMusicCheck: $("loopMusicCheck"),
    musicFadeInSlider: $("musicFadeInSlider"),
    musicFadeInVal: $("musicFadeInVal"),
    musicFadeOutSlider: $("musicFadeOutSlider"),
    musicFadeOutVal: $("musicFadeOutVal"),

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
    modalTitle: $("modalTitle"),
    modalSubtitle: $("modalSubtitle"),
    modalVideo: $("modalVideo"),
    btnCloseModal: $("btnCloseModal"),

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
    renderClips();
    renderOutputs();
    renderResultMeta();
    updateRenderButton();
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
      populateTransitionsSelect();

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

  // ── Kalkulacja czasu trwania kompilacji ───────────────────────

  function updateDurations() {
    const clips = state.clips;
    els.clipCountBadge.textContent = String(clips.length);
    if (!clips.length) {
      els.rawDurationText.textContent = "0:00";
      els.estDurationText.textContent = "0:00";
      return;
    }

    const rawTotal = clips.reduce((acc, c) => acc + (c.duration || 0), 0);
    const globalTrans = els.transitionSelect.value;
    const reqDur = parseFloat(els.transitionDurationSlider.value) || 0;

    let estTotal = clips[0].duration || 0;
    for (let i = 1; i < clips.length; i++) {
      const tName = clips[i].transition || globalTrans;
      let tDur = 0;
      if (tName !== "none" && reqDur > 0.05) {
        const maxAllowed = Math.min((clips[i - 1].duration || 0) * 0.42, (clips[i].duration || 0) * 0.42);
        if (maxAllowed >= 0.12) {
          tDur = Math.min(reqDur, maxAllowed);
        }
      }
      estTotal += (clips[i].duration || 0) - tDur;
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
      thumbBtn.addEventListener("click", () => {
        openPreviewModal(
          clip.name,
          `${clip.width}×${clip.height} • ${formatDuration(clip.duration)} • ${formatSize(clip.size)}`,
          clip.stream_url
        );
      });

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
      music_volume: (parseFloat(els.musicVolumeSlider.value) || 0) / 100,
      music_start: Math.max(0, parseFloat(els.musicStartInput.value) || 0),
      loop_music: els.loopMusicCheck.checked,
      music_fade_in: parseFloat(els.musicFadeInSlider.value) || 0,
      music_fade_out: parseFloat(els.musicFadeOutSlider.value) || 0,
      output_name: els.outputNameInput.value.trim() || null,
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

  // ── Modal podglądu ────────────────────────────────────────────

  function openPreviewModal(title, subtitle, videoUrl) {
    els.modalTitle.textContent = title;
    els.modalSubtitle.textContent = subtitle;
    els.modalVideo.src = videoUrl;
    els.previewModal.classList.remove("hidden");
    els.modalVideo.play().catch(() => {});
  }

  function closePreviewModal() {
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
  bindSlider(els.musicFadeInSlider, els.musicFadeInVal, "s");
  bindSlider(els.musicFadeOutSlider, els.musicFadeOutVal, "s");
  bindSlider(els.transitionDurationSlider, els.transitionDurationVal, "s", updateDurations);
  bindSlider(els.videoFadeInSlider, els.videoFadeInVal, "s");
  bindSlider(els.videoFadeOutSlider, els.videoFadeOutVal, "s");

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

  // Modal podglądu
  els.btnCloseModal.addEventListener("click", closePreviewModal);
  els.modalBackdrop.addEventListener("click", closePreviewModal);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !els.previewModal.classList.contains("hidden")) {
      closePreviewModal();
    }
  });

  init();
})();
