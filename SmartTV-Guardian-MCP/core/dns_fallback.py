
"""
SmartTV-Guardian-MCP
DNS Fallback Manager

Supports:
- Domain validation
- Pi-hole / AdGuard custom blocklist
- Hosts-file format
- Manual DNS protection guidance

Unverified domains are never added automatically.
"""

import ipaddress
import re
from typing import Iterable


DOMAIN_PATTERN = re.compile(
    r"^(?=.{1,253}$)"
    r"(?:[a-zA-Z0-9]"
    r"(?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"[a-zA-Z]{2,63}\.?$"
)


class DNSFallbackManager:

    DNS_PROVIDERS = {
        "adguard": {
            "primary": "94.140.14.14",
            "secondary": "94.140.15.15",
            "description": "AdGuard DNS with ad and tracker filtering"
        },
        "cloudflare": {
            "primary": "1.1.1.1",
            "secondary": "1.0.0.1",
            "description": "Cloudflare public DNS; not an ad blocker"
        }
    }

    def validate_domain(self, domain: str) -> bool:
        """Validate a plain domain name."""

        if not isinstance(domain, str):
            return False

        domain = domain.strip().lower()

        if not domain or "://" in domain:
            return False

        if "/" in domain or ":" in domain:
            return False

        return bool(DOMAIN_PATTERN.fullmatch(domain))

    def clean_domains(
        self,
        domains: Iterable[str]
    ) -> list[str]:
        """Return unique, validated domain names."""

        if isinstance(domains, (str, bytes)):
            raise ValueError("Pass a list of domains, not a string.")

        cleaned = set()

        for domain in domains:
            if not self.validate_domain(domain):
                raise ValueError(
                    f"Invalid domain in blocklist: {domain!r}"
                )

            cleaned.add(domain.strip().lower().rstrip("."))

        return sorted(cleaned)

    def generate_blocklist(
        self,
        domains: Iterable[str],
        format_type: str = "domain"
    ) -> str:
        """
        Generate a blocklist.

        domain: One domain per line, suitable for custom
                domain lists in supported DNS products.
        hosts:  Hosts-file format, not a universal import format.
        """

        cleaned = self.clean_domains(domains)

        if not cleaned:
            return (
                "# No verified domains available.\n"
                "# No domains have been blocked."
            )

        if format_type == "domain":
            return "\n".join(cleaned)

        if format_type == "hosts":
            return "\n".join(
                f"0.0.0.0 {domain}"
                for domain in cleaned
            )

        raise ValueError(
            "format_type must be 'domain' or 'hosts'."
        )

    def get_dns_settings(
        self,
        provider: str = "adguard"
    ) -> dict:
        """Return public DNS configuration."""

        provider = provider.lower().strip()

        if provider not in self.DNS_PROVIDERS:
            raise ValueError("Unsupported DNS provider.")

        return self.DNS_PROVIDERS[provider].copy()

    def get_no_adb_dns_instructions(self) -> str:

        return """
SMART TV - NO ADB DNS PROTECTION

1. Open TV Settings.
2. Go to Network / Wi-Fi settings.
3. Find DNS settings, if available.
4. Choose Manual DNS.
5. Enter:

   Primary DNS:   94.140.14.14
   Secondary DNS: 94.140.15.15

6. Save and test streaming, login and network access.

IMPORTANT:
- Prefer router-level DNS configuration when possible.
- Do not change DHCP to Static unless necessary.
- If Static IP is required, record the original IP,
  gateway, subnet mask and DNS settings first.
- DNS filtering does not block every advertisement
  or every ACR tracking method.
- Some TVs ignore custom DNS or use encrypted DNS.
- Restore the original DNS settings if connectivity breaks.
"""

    def get_protection_report(self) -> dict:

        return {
            "method": "DNS filtering",
            "adb_required": False,
            "device_changes": False,
            "limitations": [
                "Cannot uninstall TV applications.",
                "Cannot guarantee complete ACR blocking.",
                "Some apps use hardcoded or encrypted DNS.",
                "Some advertisements share domains with content."
            ]
        }
