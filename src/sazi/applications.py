"""Saved applications: one JSON file per application, `<application_id>.json`, in a folder.

The content is the application as docs/diseno/campos-solicitud.md defines it, nothing else.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def save_application(directory: Path, application: dict[str, Any]) -> Path:
    """Writes the application to the folder, creating the folder if needed; returns the file."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{application['application_id']}.json"
    path.write_text(json.dumps(application, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def list_applications(directory: Path) -> list[dict[str, Any]]:
    """Every saved application, the most recent first by `created_at`. A file that can't be read
    as an application is skipped."""
    applications = []
    for path in directory.glob("*.json"):
        try:
            application = json.loads(path.read_text(encoding="utf-8"))
            created_at = datetime.fromisoformat(application["created_at"])
        except (OSError, ValueError, TypeError, KeyError) as e:
            logger.warning("Skipping %s: %s", path, e)
            continue
        applications.append((created_at, application))
    applications.sort(key=lambda pair: pair[0], reverse=True)
    return [application for _, application in applications]
