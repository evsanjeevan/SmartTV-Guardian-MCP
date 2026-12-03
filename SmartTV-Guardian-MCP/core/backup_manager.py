
"""
SmartTV-Guardian-MCP
Backup Manager

Stores device-state snapshots.
Does not claim to back up app data or firmware.
Does not execute restore commands.
"""

import json
import hashlib

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_DIR = Path(__file__).resolve().parent.parent
SNAPSHOT_DIR = PROJECT_DIR / "snapshots"


class BackupManager:

    SCHEMA_VERSION = 1

    def __init__(self, backup_dir: Path = SNAPSHOT_DIR):

        self.backup_dir = Path(backup_dir).resolve()
        self.backup_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    def _calculate_hash(self, data: dict) -> str:
        """Calculate SHA-256 for snapshot integrity checking."""

        content = json.dumps(
            data,
            sort_keys=True,
            separators=(",", ":")
        ).encode("utf-8")

        return hashlib.sha256(content).hexdigest()

    def create_snapshot(
        self,
        device_info: dict,
        packages: list[str],
        disabled_packages: list[str]
    ) -> str:
        """Create a device-state snapshot."""

        if not isinstance(device_info, dict):
            raise ValueError("device_info must be a dictionary.")

        if not isinstance(packages, list):
            raise ValueError("packages must be a list.")

        if not isinstance(disabled_packages, list):
            raise ValueError(
                "disabled_packages must be a list."
            )

        all_packages = sorted(set(packages))
        disabled = sorted(set(disabled_packages))

        if not set(disabled).issubset(set(all_packages)):
            raise ValueError(
                "Disabled packages must exist in installed packages."
            )

        device_id = str(
            device_info.get("device_id", "")
        ).strip()

        if not device_id:
            raise ValueError("Device ID is required.")

        timestamp = datetime.now(
            timezone.utc
        ).strftime("%Y%m%d_%H%M%S_%f")

        snapshot_data = {
            "schema_version": self.SCHEMA_VERSION,
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "backup_type": "device_state_only",
            "device": device_info,
            "packages": all_packages,
            "disabled_packages": disabled
        }

        snapshot = {
            "data": snapshot_data,
            "sha256": self._calculate_hash(snapshot_data)
        }

        filename = f"snapshot_{timestamp}.json"
        path = self.backup_dir / filename

        with path.open(
            "x",
            encoding="utf-8"
        ) as file:

            json.dump(
                snapshot,
                file,
                indent=2,
                ensure_ascii=False
            )

        return str(path)

    def load_snapshot(self, snapshot_path: str) -> dict:
        """Load and verify a snapshot."""

        path = Path(snapshot_path).resolve()

        if path.parent != self.backup_dir:
            raise ValueError(
                "Snapshot must be inside the configured backup directory."
            )

        if not path.is_file():
            raise FileNotFoundError("Snapshot not found.")

        with path.open(
            "r",
            encoding="utf-8"
        ) as file:

            snapshot = json.load(file)

        if not isinstance(snapshot, dict):
            raise ValueError("Invalid snapshot structure.")

        data = snapshot.get("data")
        saved_hash = snapshot.get("sha256")

        if not isinstance(data, dict):
            raise ValueError("Snapshot data is missing.")

        if data.get("schema_version") != self.SCHEMA_VERSION:
            raise ValueError("Unsupported snapshot version.")

        calculated_hash = self._calculate_hash(data)

        if calculated_hash != saved_hash:
            raise ValueError(
                "Snapshot integrity check failed."
            )

        return data

    def list_snapshots(self) -> list[dict]:
        """List available snapshots."""

        results = []

        for path in sorted(self.backup_dir.glob("snapshot_*.json")):

            try:
                data = self.load_snapshot(str(path))

                results.append({
                    "filename": path.name,
                    "created_at": data.get("created_at"),
                    "device": data.get("device", {}),
                    "package_count": len(
                        data.get("packages", [])
                    )
                })

            except (OSError, ValueError, json.JSONDecodeError):
                results.append({
                    "filename": path.name,
                    "status": "INVALID_OR_CORRUPTED"
                })

        return results

    def preview_restore(
        self,
        snapshot_path: str,
        current_device_info: dict,
        current_packages: list[str],
        current_disabled_packages: list[str]
    ) -> dict:
        """
        Preview package-state differences.
        This method does not modify the TV.
        """

        snapshot = self.load_snapshot(snapshot_path)

        saved_device = snapshot["device"]

        saved_model = saved_device.get("model")
        current_model = current_device_info.get("model")

        saved_fingerprint = saved_device.get("fingerprint")
        current_fingerprint = current_device_info.get("fingerprint")

        if (
            saved_model != current_model
            or saved_fingerprint != current_fingerprint
        ):
            return {
                "success": False,
                "status": "DEVICE_MISMATCH",
                "message": (
                    "Backup does not match the current TV. "
                    "Automatic restore is blocked."
                )
            }

        saved_disabled = set(
            snapshot.get("disabled_packages", [])
        )

        current_disabled = set(current_disabled_packages)
        installed = set(current_packages)

        to_enable = sorted(
            (current_disabled - saved_disabled) & installed
        )

        to_disable = sorted(
            (saved_disabled - current_disabled) & installed
        )

        return {
            "success": True,
            "status": "PREVIEW_ONLY",
            "to_enable": to_enable,
            "to_disable": to_disable,
            "not_found": sorted(
                saved_disabled - installed
            ),
            "message": (
                "No changes were made. Review every package "
                "before considering restoration."
            )
                 }
      
