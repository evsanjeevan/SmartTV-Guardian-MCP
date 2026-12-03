
"""
SmartTV-Guardian-MCP
Safety Guard Engine

Responsibilities:
- Protect critical system packages
- Identify approved safe packages
- Handle conditional packages
- Reject unknown packages by default
- Protect stock launchers
"""

import json
import re

from pathlib import Path
from typing import Any


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = PROJECT_DIR / "database"

PACKAGE_PATTERN = re.compile(
    r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$"
)


class SafetyGuardError(Exception):
    """Raised when the safety database is invalid."""


class SafetyGuard:

    def __init__(self):

        self.protected_file = (
            DATABASE_DIR / "critical_protected.json"
        )

        self.safe_file = (
            DATABASE_DIR / "safe_bloatware.json"
        )

        self.protected_rules = self._load_json(
            self.protected_file
        )

        self.safe_rules = self._load_json(
            self.safe_file
        )

    # -----------------------------------------
    # Database Loader
    # -----------------------------------------

    def _load_json(self, file_path: Path) -> dict:

        if not file_path.exists():
            raise SafetyGuardError(
                f"Database file not found: {file_path.name}"
            )

        try:
            with file_path.open(
                "r",
                encoding="utf-8"
            ) as file:

                data = json.load(file)

        except (json.JSONDecodeError, OSError) as error:
            raise SafetyGuardError(
                f"Could not load {file_path.name}: {error}"
            )

        if not isinstance(data, dict):
            raise SafetyGuardError(
                f"{file_path.name} must contain a JSON object."
            )

        return data

    # -----------------------------------------
    # Extract package names from database
    # -----------------------------------------

    def _extract_packages(self, data: Any) -> set[str]:

        packages = set()

        if isinstance(data, dict):

            for key, value in data.items():

                # Do not treat metadata keys as packages.
                if key.startswith("_"):
                    continue

                if isinstance(value, str):
                    if PACKAGE_PATTERN.fullmatch(key):
                        packages.add(key)

                elif isinstance(value, dict):
                    if "package" in value:
                        package = value["package"]

                        if (
                            isinstance(package, str)
                            and PACKAGE_PATTERN.fullmatch(package)
                        ):
                            packages.add(package)

                    packages.update(
                        self._extract_packages(value)
                    )

                elif isinstance(value, list):
                    packages.update(
                        self._extract_packages(value)
                    )

        elif isinstance(data, list):

            for item in data:
                packages.update(
                    self._extract_packages(item)
                )

        return packages

    # -----------------------------------------
    # Package classification
    # -----------------------------------------

    def classify_package(
        self,
        package_name: str,
        installed_packages: list[str]
    ) -> tuple[str, str]:

        if not isinstance(package_name, str):
            return "BLOCKED", "Invalid package name."

        if not PACKAGE_PATTERN.fullmatch(package_name):
            return "BLOCKED", "Invalid package format."

        if package_name not in installed_packages:
            return "BLOCKED", "Package is not installed."

        never_disable = set(
            self.protected_rules.get(
                "never_disable", []
            )
        )

        if package_name in never_disable:
            return (
                "PROTECTED",
                "Critical system package. Disabling is prohibited."
            )

        launcher_packages = set(
            self.protected_rules.get(
                "launchers_require_replacement", []
            )
        )

        if package_name in launcher_packages:
            return (
                "CONDITIONAL",
                "Stock launcher. Requires verified replacement "
                "and recovery plan."
            )

        approved_packages = self._extract_packages(
            self.safe_rules
        )

        if package_name in approved_packages:
            return (
                "REVIEW_REQUIRED",
                "Listed in the bloatware database, but this package "
                "still requires device-specific verification."
            )

        return (
            "UNKNOWN",
            "Package is not verified. Disabling is blocked."
        )

    # -----------------------------------------
    # Final validation
    # -----------------------------------------

    def validate_package(
        self,
        package_name: str,
        installed_packages: list[str]
    ) -> tuple[bool, str]:

        classification, reason = self.classify_package(
            package_name,
            installed_packages
        )

        if classification == "PROTECTED":
            return False, reason

        if classification == "CONDITIONAL":
            return False, reason

        if classification == "REVIEW_REQUIRED":
            return False, reason

        if classification == "UNKNOWN":
            return False, reason

        if classification == "BLOCKED":
            return False, reason

        return False, "Package is not approved for disabling."

