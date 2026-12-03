import json
from pathlib import Path

DB_DIR = Path(__file__).parent.parent / "database"

class SafetyGuard:
    def __init__(self):
        with open(DB_DIR / "critical_protected.json", "r") as f:
            self.rules = json.load(f)

    def validate_package(self, package_name: str, installed_packages: list[str]) -> tuple[bool, str]:
        if package_name in self.rules["never_disable"]:
            return False, f"BLOCKED: '{package_name}' is critical for OS stability. Disabling causes a black screen."

        if package_name in self.rules["launchers_require_replacement"]:
            has_alt = any(alt in installed_packages for alt in self.rules["approved_safe_launchers"])
            if not has_alt:
                return False, (
                    f"BLOCKED: Cannot disable '{package_name}' because no safe replacement launcher "
                    f"(like Projectivy or FLauncher) is installed. Install one first to prevent a black screen."
                )

        return True, "SAFE_TO_PROCEED"
