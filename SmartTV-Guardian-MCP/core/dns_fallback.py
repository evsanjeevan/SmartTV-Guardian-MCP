from pathlib import Path

ACR_AND_AD_DOMAINS = {
    "google_android_tv": [
        "://googleapis.com",
        "app-measurement.com",
        "://crashlytics.com",
        "googleads.g.doubleclick.net",
        "pubads.g.doubleclick.net"
    ],
    "xiaomi_mitv": [
        "://miui.com",
        "://xiaomi.com",
        "://xiaomi.com",
        "://xiaomi.com",
        "://xiaomi.com"
    ],
    "samsung_tizen": [
        "://samsungads.com",
        "://samsungads.com",
        "://samsungqbe.com",
        "://samsungacr.com",
        "://samsungcloudsolution.com"
    ],
    "lg_webos": [
        "://lgsmartad.com",
        "://lgsmartad.com",
        "://lgappstv.com",
        "://lgsmartad.com",
        "://lge.com"
    ],
    "tcl_hisense": [
        "://tcladm.com",
        "://tcl.com",
        "://hisense.com",
        "://hismarttv.com"
    ]
}

class DNSFallbackManager:
    def get_blocklist_for_brand(self, brand: str = "all") -> str:
        """Pi-hole / AdGuard Home-ல் பேஸ்ட் செய்யக்கூடிய Blocklist-ஐ உருவாக்கும்."""
        brand_key = brand.lower().strip()
        domains = []
        if brand_key == "all":
            for items in ACR_AND_AD_DOMAINS.values():
                domains.extend(items)
        elif brand_key in ACR_AND_AD_DOMAINS:
            domains = ACR_AND_AD_DOMAINS[brand_key]
        else:
            available = ", ".join(ACR_AND_AD_DOMAINS.keys())
            return f"Unknown brand '{brand}'. Available options: all, {available}"

        formatted = "\n".join(f"0.0.0.0 {d}" for d in sorted(set(domains)))
        return (
            f"# SmartTV-Guardian ACR & Ad Blocklist ({brand_key.upper()})\n"
            f"# Add these domains to your Router, Pi-hole, AdGuard Home, or NextDNS:\n\n"
            f"{formatted}"
        )

    def get_no_adb_dns_instructions(self) -> str:
        """ADB இல்லாத Local Smart TVs மற்றும் Samsung/LG டிவிகளுக்கான நேரடி DNS செட்டிங்ஸ்."""
        return (
            "NO-ADB / LOCKED TV PROTECTION STEPS:\n"
            "1. Open TV Settings -> Network / Wi-Fi -> Select your connected Wi-Fi.\n"
            "2. Choose 'Modify Network' or 'Advanced Options'.\n"
            "3. Change 'IP Settings' from DHCP to 'Static' (keep the same IP & Gateway).\n"
            "4. Set DNS 1 to: 94.140.14.14 (AdGuard Ad-Blocking DNS)\n"
            "5. Set DNS 2 to: 94.140.15.15\n"
            "6. Save & Restart TV. This blocks ads and ACR tracking without needing ADB!"
        )
