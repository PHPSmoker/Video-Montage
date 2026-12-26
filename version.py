"""Single source of truth for Video Montage Studio version and release metadata.

Shared across the web backend, UI, launcher, and self-updater. Keeping these
constants in a tiny standalone module also allows reusing ``updater.py`` across
other ecosystem apps (e.g. EventCut Studio) by swapping only this file.
"""

from __future__ import annotations

APP_NAME = "Video Montage Studio"
APP_SLUG = "video-montage-studio"
APP_VERSION = "2.0.2"

GITHUB_REPO = "PHPSmoker/Video-Montage"
RELEASE_ASSET_PREFIX = "Video-Montage-Studio-"
RELEASE_ASSET_SUFFIX = "-Windows.zip"

LAUNCHER_SCRIPT_WIN = "START.bat"
LAUNCHER_SCRIPT_UNIX = "start.sh"
ENTRY_REQUIRED_FILES = ("app.py", "run.py", "requirements.txt")
PORT_ENV_VAR = "MONTAGE_PORT"
NO_BROWSER_ENV_VAR = "MONTAGE_NO_BROWSER"
