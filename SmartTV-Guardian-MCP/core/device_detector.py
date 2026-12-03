
"""
SmartTV-Guardian-MCP
Device Detection Engine

Detects TV platform using available ADB information.
Does not modify the TV.
"""

import subprocess
import shutil
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class DeviceInfo:
    device_id: str
    manufacturer: str
    brand: str
    model: str
    android_version: str
    sdk_version: str
    fingerprint: str
    platform: str
    adb_available: bool
    debugging_authorized: bool
    detection_method: str


class DeviceDetector:

    def __init__(self, timeout: int = 10):
        self.timeout = timeout

    def check_adb_installed(self) -> bool:
        """Check whether ADB exists on the computer."""
        return shutil.which("adb") is not None

    def get_connected_devices(self) -> list[str]:
        """Return devices visible to ADB."""
        if not self.check_adb_installed():
            return []

        try:
            result = subprocess.run(
                ["adb", "devices"],
                capture_output=True,
                text=True,
                timeout=self.timeout
            )

            devices = []

            for line in result.stdout.splitlines()[1:]:
                parts = line.strip().split()

                if len(parts) >= 2 and parts[1] == "device":
                    devices.append(parts[0])

            return devices

        except (subprocess.TimeoutExpired, OSError):
            return []

    def get_property(
        self,
        device_id: str,
        property_name: str
    ) -> str:
        """Read an Android system property through ADB."""

        try:
            result = subprocess.run(
                [
                    "adb", "-s", device_id,
                    "shell", "getprop", property_name
                ],
                capture_output=True,
                text=True,
                timeout=self.timeout
            )

            if result.returncode == 0:
                return result.stdout.strip()

        except (subprocess.TimeoutExpired, OSError):
            pass

        return ""

    def identify_platform(
        self,
        manufacturer: str,
        brand: str,
        model: str,
        fingerprint: str
    ) -> str:
        """Identify platform using available system properties."""

        identity = " ".join([
            manufacturer, brand, model, fingerprint
        ]).lower()

        # Non-Android platforms cannot be confirmed through ADB
        # Android properties alone.

        if "tizen" in identity:
            return "samsung_tizen"

        if "webos" in identity:
            return "lg_webos"

        if "google" in identity and "tv" in identity:
            return "google_tv"

        if "android" in identity or "aosp" in identity:
            return "android_aosp"

        if manufacturer or brand or model:
            return "unknown_android_device"

        return "unknown"

    def inspect_device(self, device_id: str) -> DeviceInfo:
        """Inspect an authorized Android TV."""

        manufacturer = self.get_property(
            device_id, "ro.product.manufacturer"
        )

        brand = self.get_property(
            device_id, "ro.product.brand"
        )

        model = self.get_property(
            device_id, "ro.product.model"
        )

        android_version = self.get_property(
            device_id, "ro.build.version.release"
        )

        sdk_version = self.get_property(
            device_id, "ro.build.version.sdk"
        )

        fingerprint = self.get_property(
            device_id, "ro.build.fingerprint"
        )

        platform = self.identify_platform(
            manufacturer,
            brand,
            model,
            fingerprint
        )

        return DeviceInfo(
            device_id=device_id,
            manufacturer=manufacturer or "Unknown",
            brand=brand or "Unknown",
            model=model or "Unknown",
            android_version=android_version or "Unknown",
            sdk_version=sdk_version or "Unknown",
            fingerprint=fingerprint or "Unknown",
            platform=platform,
            adb_available=True,
            debugging_authorized=True,
            detection_method="ADB system properties"
        )

    def detect(self) -> dict:
        """Detect available ADB devices."""

        if not self.check_adb_installed():
            return {
                "success": False,
                "status": "ADB_NOT_INSTALLED",
                "message": "Android Platform Tools are not installed."
            }

        devices = self.get_connected_devices()

        if not devices:
            return {
                "success": False,
                "status": "NO_AUTHORIZED_DEVICE",
                "message": (
                    "No authorized ADB device found. "
                    "TV may be offline, debugging may be disabled, "
                    "or authorization may be pending."
                ),
                "devices": []
            }

        results = []

        for device_id in devices:
            info = self.inspect_device(device_id)
            results.append(asdict(info))

        return {
            "success": True,
            "status": "DEVICE_DETECTED",
            "count": len(results),
            "devices": results
        }
