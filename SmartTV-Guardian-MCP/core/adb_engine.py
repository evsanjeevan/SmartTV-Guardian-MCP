
"""
SmartTV-Guardian-MCP
ADB Engine

Purpose:
- Connect to Android / Google TV
- Support wireless ADB pairing
- Inspect installed packages
- Create device-state snapshots
- Disable approved packages only
- Restore previously disabled packages

Safety:
- No shell=True
- No automatic package removal
- Unknown packages are rejected
- Destructive actions require explicit approval
"""

import json
import shutil
import subprocess
import ipaddress
import re

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


PROJECT_DIR = Path(__file__).resolve().parent.parent
SNAPSHOT_DIR = PROJECT_DIR / "snapshots"

PACKAGE_PATTERN = re.compile(
    r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$"
)


class ADBError(Exception):
    """ADB operation failed."""


class ADBEngine:

    def __init__(
        self,
        tv_ip: str,
        port: int = 5555,
        timeout: int = 20
    ):
        self.timeout = timeout
        self.target = self._validate_target(tv_ip, port)

        if shutil.which("adb") is None:
            raise ADBError(
                "ADB not found. Install Android Platform Tools "
                "and add adb to PATH."
            )

        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------
    # Target validation
    # --------------------------------------------------

    def _validate_target(self, tv_ip: str, port: int) -> str:

        if not isinstance(tv_ip, str) or not tv_ip.strip():
            raise ValueError("TV IP address is required.")

        if not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("Invalid ADB port.")

        address = tv_ip.strip()

        if address.count(":") == 1:
            host, supplied_port = address.rsplit(":", 1)

            if not supplied_port.isdigit():
                raise ValueError("Invalid port.")

            port = int(supplied_port)
            if not 1 <= port <= 65535:
                raise ValueError("Invalid port.")

            address = host

        elif ":" in address:
            raise ValueError(
                "IPv6 targets must use the explicit IPv6 format "
                "supported by your ADB installation."
            )

        try:
            ipaddress.ip_address(address)
        except ValueError:
            raise ValueError("Enter a valid TV IP address.")

        return f"{address}:{port}"

    # --------------------------------------------------
    # ADB command runner
    # --------------------------------------------------

    def _run(
        self,
        args: list[str],
        device_required: bool = True
    ) -> str:

        command = ["adb"]

        if device_required:
            command.extend(["-s", self.target])

        command.extend(args)

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False
            )

        except subprocess.TimeoutExpired:
            raise ADBError("ADB command timed out.")

        except OSError as error:
            raise ADBError(f"Could not execute ADB: {error}")

        if result.returncode != 0:
            raise ADBError(
                result.stderr.strip() or "ADB command failed."
            )

        return result.stdout.strip()

    # --------------------------------------------------
    # Pairing and connection
    # --------------------------------------------------

    def pair_tv(
        self,
        pairing_ip_port: str,
        pairing_code: str
    ) -> str:

        if not re.fullmatch(r"[0-9]{6}", pairing_code):
            raise ValueError("Invalid pairing code format.")

        match = re.fullmatch(
            r"(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})",
            pairing_ip_port.strip()
        )

        if not match:
            raise ValueError("Invalid pairing IP and port.")

        ipaddress.ip_address(match.group(1))

        pairing_port = int(match.group(2))

        if not 1 <= pairing_port <= 65535:
            raise ValueError("Invalid pairing port.")

        output = self._run(
            ["pair", pairing_ip_port.strip(), pairing_code],
            device_required=False
        )

        if "success" not in output.lower():
            raise ADBError(output or "ADB pairing was not confirmed.")

        return output

    def connect(self) -> str:

        output = self._run(
            ["connect", self.target],
            device_required=False
        )

        if "connected" not in output.lower():
            raise ADBError(output or "Connection was not confirmed.")

        return output

    def disconnect(self) -> str:

        return self._run(
            ["disconnect", self.target],
            device_required=False
        )

    def is_connected(self) -> bool:

        output = self._run(
            ["devices"],
            device_required=False
        )

        for line in output.splitlines()[1:]:
            parts = line.split()

            if len(parts) >= 2:
                if parts[0] == self.target and parts[1] == "device":
                    return True

        return False

    def _require_connection(self):

        if not self.is_connected():
            raise ADBError(
                "TV is not authorized or connected. "
                "Check Wireless Debugging and approve the pairing request."
            )

    # --------------------------------------------------
    # Device information
    # --------------------------------------------------

    def get_device_info(self) -> dict:

        self._require_connection()

        properties = {
            "manufacturer": "ro.product.manufacturer",
            "brand": "ro.product.brand",
            "model": "ro.product.model",
            "android_version": "ro.build.version.release",
            "sdk_version": "ro.build.version.sdk",
            "fingerprint": "ro.build.fingerprint"
        }

        info = {"device_id": self.target}

        for key, prop in properties.items():

            value = self._run(
                ["shell", "getprop", prop]
            )

            info[key] = value or "Unknown"

        return info

    # --------------------------------------------------
    # Package inspection
    # --------------------------------------------------

    def list_packages(self) -> list[str]:

        self._require_connection()

        raw = self._run(
            ["shell", "pm", "list", "packages"]
        )

        packages = []

        for line in raw.splitlines():

            if line.startswith("package:"):

                package = line.replace(
                    "package:", "", 1
                ).strip()

                if PACKAGE_PATTERN.fullmatch(package):
                    packages.append(package)

        return sorted(set(packages))

    def list_disabled_packages(self) -> list[str]:

        self._require_connection()

        raw = self._run(
            ["shell", "pm", "list", "packages", "-d"]
        )

        return sorted({
            line.replace("package:", "", 1).strip()
            for line in raw.splitlines()
            if line.startswith("package:")
        })

    # --------------------------------------------------
    # Snapshot management
    # --------------------------------------------------

    def create_snapshot(self) -> str:

        self._require_connection()

        packages = self.list_packages()
        disabled = self.list_disabled_packages()
        device_info = self.get_device_info()

        timestamp = datetime.now(
            timezone.utc
        ).strftime("%Y%m%d_%H%M%S_%f")

        snapshot = {
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "device": device_info,
            "packages": packages,
            "disabled_packages": disabled
        }

        filename = (
            f"snapshot_{timestamp}.json"
        )

        snapshot_path = SNAPSHOT_DIR / filename

        with snapshot_path.open(
            "x",
            encoding="utf-8"
        ) as file:

            json.dump(
                snapshot,
                file,
                indent=2
            )

        return str(snapshot_path)

    # --------------------------------------------------
    # Safe package disabling
    # --------------------------------------------------

    def safe_disable_package(
        self,
        package_name: str,
        approved: bool = False
    ) -> str:

        self._require_connection()

        if not approved:
            return (
                "BLOCKED: Explicit user approval is required "
                "before disabling a package."
            )

        if not PACKAGE_PATTERN.fullmatch(package_name):
            raise ValueError("Invalid package name.")

        installed = self.list_packages()

        if package_name not in installed:
            raise ADBError("Package is not installed on this TV.")

        from core.safety_guard import SafetyGuard

        guard = SafetyGuard()

        is_safe, reason = guard.validate_package(
            package_name,
            installed
        )

        if not is_safe:
            return f"BLOCKED: {reason}"

        snapshot = self.create_snapshot()

        output = self._run([
            "shell",
            "pm",
            "disable-user",
            "--user",
            "0",
            package_name
        ])

        return (
            f"DISABLED: {package_name}\n"
            f"Snapshot: {snapshot}\n"
            f"Result: {output}"
        )

    # --------------------------------------------------
    # Restore package
    # --------------------------------------------------

    def restore_package(
        self,
        package_name: str,
        approved: bool = False
    ) -> str:

        self._require_connection()

        if not approved:
            return (
                "BLOCKED: Explicit user approval is required "
                "before restoring a package."
            )

        if not PACKAGE_PATTERN.fullmatch(package_name):
            raise ValueError("Invalid package name.")

        disabled = self.list_disabled_packages()

        if package_name not in disabled:
            return "Package is not currently disabled."

        output = self._run([
            "shell",
            "pm",
            "enable",
            "--user",
            "0",
            package_name
        ])

        return f"RESTORED: {package_name}\n{output}"

    # --------------------------------------------------
    # Storage inspection
    # --------------------------------------------------

    def get_storage_info(self) -> str:

        self._require_connection()

        return self._run([
            "shell",
            "df",
            "-h",
            "/data"
        ])

    # --------------------------------------------------
    # Cache cleanup
    # --------------------------------------------------

    def reclaim_storage(
        self,
        approved: bool = False
    ) -> str:

        self._require_connection()

        if not approved:
            return (
                "BLOCKED: User approval required "
                "before cache cleanup."
            )

        output = self._run([
            "shell",
            "pm",
            "trim-caches",
            "100M"
        ])

        return (
            "CACHE_TRIM_COMMAND_COMPLETED.\n"
            f"ADB Result: {output or 'No additional output.'}"
        )
