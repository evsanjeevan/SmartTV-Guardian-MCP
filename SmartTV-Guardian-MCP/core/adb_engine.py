import subprocess
import shutil
import json
from datetime import datetime
from pathlib import Path

try:
    from .safety_guard import SafetyGuard
except ImportError:
    from safety_guard import SafetyGuard

SNAPSHOT_DIR = Path(__file__).parent.parent / "snapshots"
SNAPSHOT_DIR.mkdir(exist_ok=True)

class ADBEngine:
    def __init__(self, tv_ip: str, port: int = 5555):
        if ":" in tv_ip:
            self.target = tv_ip.strip()
        else:
            self.target = f"{tv_ip.strip()}:{port}"
            
        self.guard = SafetyGuard()
        self._check_adb_installed()

    def _check_adb_installed(self):
        if shutil.which("adb") is None:
            raise EnvironmentError(
                "ADB not found on your system! Please install Android Platform Tools "
                "and add 'adb' to your system PATH."
            )

    def _run_adb(self, args: list[str]) -> str:
        cmd = ["adb", "-s", self.target] + args
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "ADB command failed")
        return result.stdout.strip()

    def pair_tv(self, pairing_ip_port: str, pairing_code: str) -> str:
        res = subprocess.run(
            ["adb", "pair", pairing_ip_port, pairing_code],
            capture_output=True, text=True, timeout=15
        )
        return res.stdout.strip() or res.stderr.strip()

    def connect(self) -> str:
        res = subprocess.run(["adb", "connect", self.target], capture_output=True, text=True, timeout=15)
        return res.stdout.strip()

    def list_packages(self) -> list[str]:
        raw = self._run_adb(["shell", "pm", "list", "packages"])
        return [line.replace("package:", "").strip() for line in raw.splitlines() if line.strip()]

    def create_snapshot(self) -> str:
        packages = self.list_packages()
        disabled = self._run_adb(["shell", "pm", "list", "packages", "-d"]).splitlines()
        snapshot_file = SNAPSHOT_DIR / f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(snapshot_file, "w") as f:
            json.dump({"all": packages, "disabled": disabled}, f, indent=2)
        return str(snapshot_file)

    def safe_disable_package(self, package_name: str) -> str:
        installed = self.list_packages()
        is_safe, reason = self.guard.validate_package(package_name, installed)
        if not is_safe:
            return reason
        self.create_snapshot()
        output = self._run_adb(["shell", "pm", "disable-user", "--user", "0", package_name])
        return f"SUCCESS: {output}"

    def reclaim_storage(self) -> str:
        output = self._run_adb(["shell", "pm", "trim-caches", "999G"])
        return f"STORAGE_CLEANED: {output or 'System caches trimmed safely.'}"

    def restore_package(self, package_name: str) -> str:
        output = self._run_adb(["shell", "pm", "enable", package_name])
        return f"RESTORED: {output}"
