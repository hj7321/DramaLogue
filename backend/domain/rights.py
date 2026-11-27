"""Act-specific rights checks. No public-access or short-quote exceptions."""

from datetime import datetime, timezone
from ipaddress import ip_address
from urllib.parse import urlsplit

from backend.models import Rights


def permitted(rights: Rights | dict, action: str, *, now: datetime | None = None) -> bool:
    policy = rights if isinstance(rights, Rights) else Rights.model_validate(rights)
    if not hasattr(policy, action) or getattr(policy, action) is not True:
        return False
    if policy.expires_at:
        try:
            expiry = datetime.fromisoformat(policy.expires_at.replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                return False
            if expiry <= (now or datetime.now(timezone.utc)):
                return False
        except ValueError:
            return False
    return True


def approved_url(url: str, allowed_domains: set[str]) -> bool:
    """No arbitrary URLs, credentials, HTTP, custom ports or implicit subdomains."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower().rstrip(".")
        try:
            ip_address(host)
            return False
        except ValueError:
            pass
        return (
            parts.scheme == "https"
            and parts.username is None
            and parts.password is None
            and parts.port in (None, 443)
            and bool(host)
            and host in {domain.lower().rstrip(".") for domain in allowed_domains}
            and host not in {"localhost", "127.0.0.1", "::1"}
            and not host.endswith((".localhost", ".local"))
        )
    except ValueError:
        return False


def ro_particle(label: str) -> str:
    """Korean instrumental particle, using the last Hangul syllable of a label."""
    for character in reversed(label.strip()):
        if "가" <= character <= "힣":
            final = (ord(character) - ord("가")) % 28
            return "로" if final in (0, 8) else "으로"
    return "로"


def supplement_notice(types: list[str]) -> str | None:
    unique = list(dict.fromkeys(types))
    if not unique:
        return None
    label = "·".join(unique)
    return f"선택한 작품에서 이 의미로 쓰인 대사를 찾지 못해 {label}{ro_particle(label)} 예문으로 보완합니다."
