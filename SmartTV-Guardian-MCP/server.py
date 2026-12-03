import json
from pathlib import Path
from mcp.server.mcpserver import MCPServer
from core.adb_engine import ADBEngine
from core.dns_fallback import DNSFallbackManager

mcp = MCPServer("SmartTV-Guardian")
dns_manager = DNSFallbackManager()
DB_DIR = Path(__file__).parent / "database"

@mcp.tool()
def connect_tv(tv_ip: str) -> str:
    """Connect to an Android/Google TV over Wi-Fi ADB."""
    tv = ADBEngine(tv_ip)
    return tv.connect()

@mcp.tool()
def audit_tv_apps(tv_ip: str) -> list[str]:
    """List all installed packages on the TV to identify bloatware and ACR trackers."""
    tv = ADBEngine(tv_ip)
    return tv.list_packages()

@mcp.tool()
def get_known_bloatware_list() -> dict:
    """Return the curated database of safe-to-remove bloatware and ACR packages by TV brand."""
    with open(DB_DIR / "safe_bloatware.json", "r") as f:
        return json.load(f)

@mcp.tool()
def safe_remove_bloatware(tv_ip: str, package_name: str) -> str:
    """Safely disable an ad/ACR/bloatware package with automatic backup and black-screen protection."""
    tv = ADBEngine(tv_ip)
    return tv.safe_disable_package(package_name)

@mcp.tool()
def clean_tv_storage(tv_ip: str) -> str:
    """Reclaim low storage by trimming orphaned app & ad caches without logging out of apps."""
    tv = ADBEngine(tv_ip)
    return tv.reclaim_storage()

@mcp.tool()
def undo_disable(tv_ip: str, package_name: str) -> str:
    """Re-enable a previously disabled package."""
    tv = ADBEngine(tv_ip)
    return tv.restore_package(package_name)

@mcp.tool()
def get_no_adb_or_tizen_protection(brand: str = "all") -> str:
    """Get DNS & ACR blocklist instructions for Local AOSP TVs without debugging, Samsung Tizen, or LG webOS."""
    instructions = dns_manager.get_no_adb_dns_instructions()
    blocklist = dns_manager.get_blocklist_for_brand(brand)
    return f"{instructions}\n\n{blocklist}"

if __name__ == "__main__":
    mcp.run(transport="stdio")
