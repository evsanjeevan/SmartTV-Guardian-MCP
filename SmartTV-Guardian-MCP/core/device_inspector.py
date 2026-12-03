
"""
SmartTV-Guardian-MCP
Device Inspector

Features:
- Read Android TV system information
- List installed applications
- Separate system and user applications
- Detect disabled applications
- Inspect available storage
- Generate read-only audit reports

Safety:
- No package disabling
- No package uninstalling
- No firmware modification
"""

import re
import shutil
import subprocess

from datetime import datetime, timezone
from typing import Optional


PACKAGE_PATTERN = re.compile(
    r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$"
)


class DeviceInspector:

    def __init__(
        self,
        device_id: str,
        timeout: int = 15
    ):
        self.device_id = device_id.strip()
        self.timeout = timeout

        if not self.device_id:
            raise ValueError("Device ID is required.")

        if not shutil.which("adb"):
            raise EnvironmentError(
                "ADB is not installed or not available in PATH."
            )

    # -----------------------------------------
    # ADB Command Runner
    # -----------------------------------------

    def _run_adb(self, args: list[str]) -> str:

        command = [
            "adb",
            "-s",
            self.device_id
        ] + args

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False
            )

        except subprocess.TimeoutExpired:
            raise RuntimeError("ADB command timed out.")

        except OSError as error:
            raise RuntimeError(
                f"ADB execution failed: {error}"
            )

        if result.returncode != 0:
            raise RuntimeError(
                result.stderr.strip() or "ADB command failed."
            )

        return result.stdout.strip()

    # -----------------------------------------
    # Connection Verification
    # -----------------------------------------

    def check_connection(self) -> bool:

        output = self._run_adb(["get-state"])

        return output.strip() == "device"

    def _require_connection(self):

        if not self.check_connection():
            raise RuntimeError(
                "TV is not connected or authorized."
            )

    # -----------------------------------------
    # Device Information
    # -----------------------------------------

    def get_device_info(self) -> dict:

        self._require_connection()

        properties = {
            "manufacturer": "ro.product.manufacturer",
            "brand": "ro.product.brand",
            "model": "ro.product.model",
            "device": "ro.product.device",
            "android_version": "ro.build.version.release",
            "sdk_version": "ro.build.version.sdk",
            "build_id": "ro.build.id",
            "fingerprint": "ro.build.fingerprint"
        }

        info = {}

        for key, property_name in properties.items():

            value = self._run_adb([
                "shell",
                "getprop",
                property_name
            ])

            info[key] = value or "Unknown"

        info["device_id"] = self.device_id

        return info

    # -----------------------------------------
    # Installed Applications
    # -----------------------------------------

    def _parse_packages(self, output: str) -> list[str]:

        packages = []

        for line in output.splitlines():

            if not line.startswith("package:"):
                continue

            package_name = line.replace(
                "package:",
                "",
                1
            ).strip()

            if PACKAGE_PATTERN.fullmatch(package_name):
                packages.append(package_name)

        return sorted(set(packages))

    def get_all_packages(self) -> list[str]:

        self._require_connection()

        output = self._run_adb([
            "shell",
            "pm",
            "list",
            "packages"
        ])

        return self._parse_packages(output)

    def get_system_packages(self) -> list[str]:

        self._require_connection()

        output = self._run_adb([
            "shell",
            "pm",
            "list",
            "packages",
            "-s"
        ])

        return self._parse_packages(output)

    def get_user_packages(self) -> list[str]:

        self._require_connection()

        output = self._run_adb([
            "shell",
            "pm",
            "list",
            "packages",
            "-3"
        ])

        return self._parse_packages(output)

    def get_disabled_packages(self) -> list[str]:

        self._require_connection()

        output = self._run_adb([
            "shell",
            "pm",
            "list",
            "packages",
            "-d"
        ])

        return self._parse_packages(output)

    # -----------------------------------------
    # Storage Information
    # -----------------------------------------

    def get_storage_info(self) -> dict:

        self._require_connection()

        output = self._run_adb([
            "shell",
            "df",
            "-k",
            "/data"
        ])

        lines = output.splitlines()

        if len(lines) < 2:
            return {
                "success": False,
                "message": "Storage information unavailable."
            }

        columns = lines[-1].split()

        if len(columns) < 4:
            return {
                "success": False,
                "message": "Unexpected storage output."
            }

        try:
            total_kb = int(columns[1])
            used_kb = int(columns[2])
            free_kb = int(columns[3])

        except ValueError:
            return {
                "success": False,
                "message": "Could not parse storage values."
            }

        return {
            "success": True,
            "path": "/data",
            "total_gb": round(total_kb / 1024 / 1024, 2),
            "used_gb": round(used_kb / 1024 / 1024, 2),
            "free_gb": round(free_kb / 1024 / 1024, 2)
        }

    # -----------------------------------------
    # Memory Information
    # -----------------------------------------

    def get_memory_info(self) -> dict:

        self._require_connection()

        output = self._run_adb([
            "shell",
            "cat",
            "/proc/meminfo"
        ])

        memory = {}

        for line in output.splitlines():

            match = re.match(
                r"^(MemTotal|MemAvailable|MemFree):\s+(\d+)",
                line
            )

            if match:

                key = match.group(1)
                value_kb = int(match.group(2))

                memory[key] = round(
                    value_kb / 1024,
                    2
                )

        return {
            "unit": "MB",
            "values": memory
        }

    # -----------------------------------------
    # Complete Audit
    # -----------------------------------------

    def run_audit(self) -> dict:

        self._require_connection()

        device_info = self.get_device_info()

        all_packages = self.get_all_packages()
        system_packages = self.get_system_packages()
        user_packages = self.get_user_packages()
        disabled_packages = self.get_disabled_packages()

        storage = self.get_storage_info()
        memory = self.get_memory_info()

        return {
            "success": True,
            "audit_type": "READ_ONLY",
            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "device": device_info,

            "applications": {
                "total": len(all_packages),
                "system_count": len(system_packages),
                "user_count": len(user_packages),
                "disabled_count": len(disabled_packages),

                "system_packages": system_packages,
                "user_packages": user_packages,
                "disabled_packages": disabled_packages
            },

            "storage": storage,
            "memory": memory,

            "safety": {
                "packages_modified": False,
                "apps_disabled": False,
                "apps_uninstalled": False,
                "firmware_modified": False
            }
      }
  
