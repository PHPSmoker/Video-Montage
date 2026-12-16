"""Native Windows file & folder dialogs for Video Montage Studio (isolated subprocess, DPI-aware, PowerShell fallback)."""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

DIALOG_TEXTS = {
    "pl": {
        "video_files_title": "Wybierz klipy wideo do montażu (możesz zaznaczyć wiele)",
        "video_files": "Pliki wideo",
        "audio_file_title": "Wybierz podkład muzyczny",
        "audio_files": "Pliki audio",
        "ecmix_files": "Projekty Video Montage (.ecmix)",
        "save_ecmix_title": "Zapisz projekt montażu (.ecmix)",
        "open_ecmix_title": "Otwórz projekt montażu (.ecmix)",
        "default_ecmix_name": "projekt.ecmix",
        "all_files": "Wszystkie pliki",
        "folder_title": "Wybierz folder z filmami do montażu",
    },
    "en": {
        "video_files_title": "Select video clips for montage (multiple selection supported)",
        "video_files": "Video files",
        "audio_file_title": "Select background music track",
        "audio_files": "Audio files",
        "ecmix_files": "Video Montage Projects (.ecmix)",
        "save_ecmix_title": "Save montage project (.ecmix)",
        "open_ecmix_title": "Open montage project (.ecmix)",
        "default_ecmix_name": "project.ecmix",
        "all_files": "All files",
        "folder_title": "Select folder with video clips",
    },
}

VIDEO_PATTERNS_TK = "*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.ts *.mts *.m2ts *.wmv *.flv"
VIDEO_PATTERNS_PS = "*.mp4;*.mov;*.mkv;*.avi;*.webm;*.m4v;*.ts;*.mts;*.m2ts;*.wmv;*.flv"
AUDIO_PATTERNS_TK = "*.mp3 *.wav *.m4a *.aac *.flac *.ogg *.opus *.wma"
AUDIO_PATTERNS_PS = "*.mp3;*.wav;*.m4a;*.aac;*.flac;*.ogg;*.opus;*.wma"

SUBPROCESS_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _normalize_mode(mode: str) -> str:
    if mode == "files":
        return "video_files"
    if mode in ("folder", "video_files", "audio_file", "save_ecmix", "open_ecmix"):
        return mode
    return "folder"


def _pick_via_tkinter(
    mode: str,
    txt: dict[str, str],
    initial_dir: str | None,
    custom_title: str | None = None,
    default_name: str | None = None,
) -> Any:
    import tkinter as tk
    from tkinter import filedialog

    _enable_dpi_awareness()
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    root.update()
    try:
        if mode == "video_files":
            paths = filedialog.askopenfilenames(
                parent=root,
                title=custom_title or txt["video_files_title"],
                initialdir=initial_dir,
                filetypes=[
                    (txt["video_files"], VIDEO_PATTERNS_TK),
                    (txt["all_files"], "*.*"),
                ],
            )
            return list(paths) if paths else []
        if mode == "audio_file":
            path = filedialog.askopenfilename(
                parent=root,
                title=custom_title or txt["audio_file_title"],
                initialdir=initial_dir,
                filetypes=[
                    (txt["audio_files"], AUDIO_PATTERNS_TK),
                    (txt["all_files"], "*.*"),
                ],
            )
            return path or ""
        if mode == "open_ecmix":
            path = filedialog.askopenfilename(
                parent=root,
                title=custom_title or txt["open_ecmix_title"],
                initialdir=initial_dir,
                filetypes=[
                    (txt["ecmix_files"], "*.ecmix"),
                    (txt["all_files"], "*.*"),
                ],
            )
            return path or ""
        if mode == "save_ecmix":
            path = filedialog.asksaveasfilename(
                parent=root,
                title=custom_title or txt["save_ecmix_title"],
                initialdir=initial_dir,
                initialfile=default_name or txt.get("default_ecmix_name", "projekt.ecmix"),
                defaultextension=".ecmix",
                filetypes=[
                    (txt["ecmix_files"], "*.ecmix"),
                    (txt["all_files"], "*.*"),
                ],
            )
            return path or ""
        if mode == "folder":
            folder = filedialog.askdirectory(
                parent=root,
                title=custom_title or txt["folder_title"],
                initialdir=initial_dir,
                mustexist=True,
            )
            return folder or ""
        return None
    finally:
        root.destroy()


def _pick_via_powershell(
    mode: str,
    txt: dict[str, str],
    initial_dir: str | None,
    custom_title: str | None = None,
    default_name: str | None = None,
) -> Any:
    """Fallback native Windows picker using .NET System.Windows.Forms if tkinter is unavailable."""
    env = os.environ.copy()
    env["MS_INIT_DIR"] = initial_dir or ""

    utf8_prefix = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$owner = New-Object System.Windows.Forms.Form; "
        "$owner.TopMost = $true; $owner.StartPosition = 'CenterScreen'; "
    )

    if mode == "video_files":
        env["MS_TITLE"] = custom_title or txt["video_files_title"]
        env["MS_FILTER"] = f"{txt['video_files']}|{VIDEO_PATTERNS_PS}|{txt['all_files']}|*.*"
        ps = (
            utf8_prefix
            + "$d = New-Object System.Windows.Forms.OpenFileDialog; "
            + "$d.Title = $env:MS_TITLE; $d.Filter = $env:MS_FILTER; $d.Multiselect = $true; "
            + "if ($env:MS_INIT_DIR -and (Test-Path $env:MS_INIT_DIR)) { $d.InitialDirectory = $env:MS_INIT_DIR }; "
            + "$r = $d.ShowDialog($owner); $owner.Dispose(); "
            + "if ($r -eq [System.Windows.Forms.DialogResult]::OK) { ConvertTo-Json -InputObject @($d.FileNames) -Compress } else { '[]' }"
        )
    elif mode == "audio_file":
        env["MS_TITLE"] = custom_title or txt["audio_file_title"]
        env["MS_FILTER"] = f"{txt['audio_files']}|{AUDIO_PATTERNS_PS}|{txt['all_files']}|*.*"
        ps = (
            utf8_prefix
            + "$d = New-Object System.Windows.Forms.OpenFileDialog; "
            + "$d.Title = $env:MS_TITLE; $d.Filter = $env:MS_FILTER; $d.Multiselect = $false; "
            + "if ($env:MS_INIT_DIR -and (Test-Path $env:MS_INIT_DIR)) { $d.InitialDirectory = $env:MS_INIT_DIR }; "
            + "$r = $d.ShowDialog($owner); $owner.Dispose(); "
            + "if ($r -eq [System.Windows.Forms.DialogResult]::OK) { ConvertTo-Json -InputObject $d.FileName -Compress } else { '\"\"' }"
        )
    elif mode == "open_ecmix":
        env["MS_TITLE"] = custom_title or txt["open_ecmix_title"]
        env["MS_FILTER"] = f"{txt['ecmix_files']}|*.ecmix|{txt['all_files']}|*.*"
        ps = (
            utf8_prefix
            + "$d = New-Object System.Windows.Forms.OpenFileDialog; "
            + "$d.Title = $env:MS_TITLE; $d.Filter = $env:MS_FILTER; $d.Multiselect = $false; "
            + "if ($env:MS_INIT_DIR -and (Test-Path $env:MS_INIT_DIR)) { $d.InitialDirectory = $env:MS_INIT_DIR }; "
            + "$r = $d.ShowDialog($owner); $owner.Dispose(); "
            + "if ($r -eq [System.Windows.Forms.DialogResult]::OK) { ConvertTo-Json -InputObject $d.FileName -Compress } else { '\"\"' }"
        )
    elif mode == "save_ecmix":
        env["MS_TITLE"] = custom_title or txt["save_ecmix_title"]
        env["MS_FILTER"] = f"{txt['ecmix_files']}|*.ecmix|{txt['all_files']}|*.*"
        env["MS_DEFAULT_NAME"] = default_name or txt.get("default_ecmix_name", "projekt.ecmix")
        ps = (
            utf8_prefix
            + "$d = New-Object System.Windows.Forms.SaveFileDialog; "
            + "$d.Title = $env:MS_TITLE; $d.Filter = $env:MS_FILTER; $d.DefaultExt = 'ecmix'; "
            + "$d.AddExtension = $true; $d.FileName = $env:MS_DEFAULT_NAME; "
            + "if ($env:MS_INIT_DIR -and (Test-Path $env:MS_INIT_DIR)) { $d.InitialDirectory = $env:MS_INIT_DIR }; "
            + "$r = $d.ShowDialog($owner); $owner.Dispose(); "
            + "if ($r -eq [System.Windows.Forms.DialogResult]::OK) { ConvertTo-Json -InputObject $d.FileName -Compress } else { '\"\"' }"
        )
    else:
        env["MS_TITLE"] = custom_title or txt["folder_title"]
        ps = (
            utf8_prefix
            + "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
            + "$d.Description = $env:MS_TITLE; $d.ShowNewFolderButton = $false; "
            + "if ($env:MS_INIT_DIR -and (Test-Path $env:MS_INIT_DIR)) { $d.SelectedPath = $env:MS_INIT_DIR }; "
            + "$r = $d.ShowDialog($owner); $owner.Dispose(); "
            + "if ($r -eq [System.Windows.Forms.DialogResult]::OK) { ConvertTo-Json -InputObject $d.SelectedPath -Compress } else { '\"\"' }"
        )

    res = subprocess.run(
        ["powershell", "-NoProfile", "-STA", "-Command", ps],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        creationflags=SUBPROCESS_FLAGS,
        timeout=300,
    )
    out = res.stdout.strip()
    return json.loads(out) if out else ([] if mode == "video_files" else "")


def run_dialog_subprocess(
    mode: str,
    title: str | None = None,
    initial_dir: str | None = None,
    lang: str = "pl",
    timeout: int = 300,
    default_name: str | None = None,
) -> Any:
    """Runs the native picker in an isolated child process (safe from FastAPI worker threads)."""
    safe_mode = _normalize_mode(mode)
    safe_lang = "en" if lang == "en" else "pl"
    cmd = [sys.executable, str(Path(__file__).resolve()), safe_mode, safe_lang]
    init_arg = initial_dir if (initial_dir and Path(initial_dir).exists()) else ""
    if init_arg or title:
        cmd.append(init_arg)
    if title:
        cmd.append(title)

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    if default_name:
        env["MS_DIALOG_DEFAULT_NAME"] = default_name

    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        creationflags=SUBPROCESS_FLAGS,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or "Failed to open native Windows dialog.")
    out = res.stdout.strip()
    return json.loads(out) if out else ([] if safe_mode == "video_files" else "")


def pick_folder(
    title: str | None = None,
    initial_dir: str | None = None,
    lang: str = "pl",
) -> str:
    res = run_dialog_subprocess("folder", title=title, initial_dir=initial_dir, lang=lang)
    return str(res) if res else ""


def pick_video_files(
    title: str | None = None,
    initial_dir: str | None = None,
    lang: str = "pl",
) -> list[str]:
    res = run_dialog_subprocess("video_files", title=title, initial_dir=initial_dir, lang=lang)
    return [str(p) for p in res] if isinstance(res, list) else []


def pick_audio_file(
    title: str | None = None,
    initial_dir: str | None = None,
    lang: str = "pl",
) -> str:
    res = run_dialog_subprocess("audio_file", title=title, initial_dir=initial_dir, lang=lang)
    return str(res) if res else ""


def pick_save_ecmix_file(
    title: str | None = None,
    initial_dir: str | None = None,
    default_name: str | None = None,
    lang: str = "pl",
) -> str | None:
    resolved_default = default_name or ("project.ecmix" if lang == "en" else "projekt.ecmix")
    res = run_dialog_subprocess(
        "save_ecmix",
        title=title,
        initial_dir=initial_dir,
        lang=lang,
        default_name=resolved_default,
    )
    return str(res) if res else None


def pick_open_ecmix_file(
    title: str | None = None,
    initial_dir: str | None = None,
    lang: str = "pl",
) -> str | None:
    res = run_dialog_subprocess("open_ecmix", title=title, initial_dir=initial_dir, lang=lang)
    return str(res) if res else None


def main() -> None:
    mode = _normalize_mode(sys.argv[1] if len(sys.argv) > 1 else "folder")
    lang = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] in DIALOG_TEXTS else "pl"
    initial_dir = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else None
    custom_title = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else None
    default_name = os.environ.get("MS_DIALOG_DEFAULT_NAME") or None
    txt = DIALOG_TEXTS[lang]

    try:
        result = _pick_via_tkinter(mode, txt, initial_dir, custom_title, default_name)
    except Exception as exc:
        if os.name == "nt":
            result = _pick_via_powershell(mode, txt, initial_dir, custom_title, default_name)
        else:
            print(f"Native file dialog unavailable on {sys.platform} (tkinter missing): {exc}", file=sys.stderr)
            sys.exit(1)

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
