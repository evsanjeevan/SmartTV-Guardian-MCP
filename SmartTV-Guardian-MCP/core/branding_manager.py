
"""
SmartTV-Guardian-MCP
Branding Manager

Inspects available TV branding information.
Does not modify boot logos or firmware.
"""

import shutil
import subprocess
import re


class BrandingManager:

    def __init__(self, timeout: int = 10):
        self.timeout = timeout

    def _get_property(
        self,
        device_id: str,
        property_name: str
    ) -> str:

        if not shutil.which("adb"):
            return ""

        result = subprocess.run(
            [
                "adb",
                "-s",
                device_id,
                "shell",
                "getprop",
                property_name
            ],
            capture_output=True,
            text=True,
            timeout=self.timeout,
            check=False
        )

        if result.returncode != 0:
            return ""

        return result.stdout.strip()

    def inspect_branding(self, device_id: str) -> dict:
        """Inspect branding-related system properties."""

        if not isinstance(device_id, str) or not device_id.strip():
            raise ValueError("Device ID is required.")

        if not shutil.which("adb"):
            return {
                "success": False,
                "status": "ADB_NOT_AVAILABLE",
                "message": (
                    "Branding inspection requires an authorized "
                    "ADB connection."
                )
            }

        try:
            manufacturer = self._get_property(
                device_id, "ro.product.manufacturer"
            )

            brand = self._get_property(
                device_id, "ro.product.brand"
            )

            model = self._get_property(
                device_id, "ro.product.model"
            )

            device = self._get_property(
                device_id, "ro.product.device"
            )

            fingerprint = self._get_property(
                device_id, "ro.build.fingerprint"
            )

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "status": "TIMEOUT",
                "message": "TV inspection timed out."
            }

        except OSError as error:
            return {
                "success": False,
                "status": "ADB_ERROR",
                "message": str(error)
            }

        values = [
            manufacturer,
            brand,
            model,
            device,
            fingerprint
        ]

        if not any(values):
            return {
                "success": False,
                "status": "NO_INFORMATION",
                "message": "No branding information was returned."
            }

        return {
            "success": True,
            "status": "INSPECTED",
            "device_id": device_id,
            "reported_branding": {
                "manufacturer": manufacturer or "Unknown",
                "brand": brand or "Unknown",
                "model": model or "Unknown",
                "device": device or "Unknown",
                "fingerprint": fingerprint or "Unknown"
            },
            "verification": (
                "These values are reported by the TV firmware. "
                "They do not independently prove the real manufacturer."
            )
        }

    def assess_logo_change(
        self,
        adb_available: bool,
        firmware_access: bool = False
    ) -> dict:
        """Explain what level of branding change may be possible."""

        return {
            "launcher_branding": {
                "status": (
                    "REQUIRES_COMPATIBILITY_CHECK"
                    if adb_available
                    else "MANUAL_INSPECTION_REQUIRED"
                ),
                "message": (
                    "A compatible alternative launcher may change "
                    "the Home Screen appearance."
                )
            },
            "boot_logo": {
                "status": (
                    "SPECIALIST_REVIEW_REQUIRED"
                    if firmware_access
                    else "NOT_SUPPORTED"
                ),
                "message": (
                    "Boot logo changes may require verified OEM "
                    "firmware and device-specific recovery support."
                )
            },
            "firmware_modification": {
                "allowed": False,
                "message": (
                    "This version does not flash, replace or modify "
                    "firmware or boot images."
                )
            }
        }

    def get_manual_branding_guide(self) -> str:

        return """
SMART TV BRANDING INSPECTION

1. Record the brand and model printed on the TV label.
2. Open Settings -> About / Device Preferences.
3. Record the reported manufacturer and model.
4. Compare these details with the product label.
5. Check whether the Home Screen uses a replaceable launcher.

IMPORTANT:
- A displayed logo does not prove the manufacturer.
- A reported Android brand can be modified by firmware.
- Launcher appearance and boot logo are different.
- Do not flash firmware from another TV model.
- Keep the original launcher and recovery method available.
"""
      
