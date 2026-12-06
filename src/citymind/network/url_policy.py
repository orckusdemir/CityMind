"""Strict outbound URL policy for trusted API providers."""

import re
from datetime import date
from types import MappingProxyType
from urllib.parse import urlsplit

from citymind.network.errors import URLPolicyViolation
from citymind.network.barcelona_query import validate_barcelona_url


ALLOWED_HOSTS = MappingProxyType({
    "catalonia_xvpca": "analisi.transparenciacatalunya.cat",
    "vienna_municipality": "www.wien.gv.at",
    "izmir_municipality": "openapi.izmir.bel.tr",
    "openaq": "api.openaq.org",
    "open_meteo": "api.open-meteo.com",
    "groq": "api.groq.com",
})


ALLOWED_PATH_PREFIXES = MappingProxyType({
    "catalonia_xvpca": ("/resource/tasf-thgu.json",),
    "vienna_municipality": ("/ma22-lgb/umweltgut/lumesakt-v2.csv",),
    "izmir_municipality": ("/api/ibb/cevre/havadegerleri/",),
    "openaq": ("/v3/",),
    "open_meteo": ("/v1/forecast",),
    "groq": ("/openai/v1/",),
})


MAX_URL_LENGTH = 8192


def validate_outbound_url(
    provider: str,
    url: str,
) -> str:
    """Reject destinations outside the provider allowlist."""

    if (
        type(provider) is not str
        or provider not in ALLOWED_HOSTS
    ):
        raise URLPolicyViolation()

    if (
        type(url) is not str
        or not url
        or len(url) > MAX_URL_LENGTH
    ):
        raise URLPolicyViolation()

    if not url.isascii():
        raise URLPolicyViolation()

    if any(
        ord(character) <= 32
        or ord(character) == 127
        for character in url
    ):
        raise URLPolicyViolation()

    if "\\" in url or "#" in url:
        raise URLPolicyViolation()

    try:
        parsed = urlsplit(url)

        hostname = parsed.hostname
        port = parsed.port

    except (ValueError, UnicodeError):
        raise URLPolicyViolation() from None

    if parsed.scheme != "https":
        raise URLPolicyViolation()

    if (
        parsed.username is not None
        or parsed.password is not None
    ):
        raise URLPolicyViolation()

    expected_host = ALLOWED_HOSTS[provider]

    if hostname != expected_host:
        raise URLPolicyViolation()

    if port not in (None, 443):
        raise URLPolicyViolation()

    if parsed.netloc.lower() not in (
        expected_host,
        f"{expected_host}:443",
    ):
        raise URLPolicyViolation()

    path = parsed.path

    if not path.startswith("/"):
        raise URLPolicyViolation()

    if (
        "%" in path
        or "//" in path
        or any(
            segment in (".", "..")
            for segment in path.split("/")
        )
    ):
        raise URLPolicyViolation()

    if provider == "catalonia_xvpca":
        return validate_barcelona_url(url)

    if provider == "vienna_municipality":
        if url != (
            "https://www.wien.gv.at"
            "/ma22-lgb/umweltgut/lumesakt-v2.csv"
        ):
            raise URLPolicyViolation()
        return url

    if provider == "izmir_municipality":
        if "?" in url:
            raise URLPolicyViolation()

        match = re.fullmatch(
            r"/api/ibb/cevre/havadegerleri/"
            r"([0-9]{4}-[0-9]{2}-[0-9]{2})",
            path,
        )

        if match is None:
            raise URLPolicyViolation()

        try:
            date.fromisoformat(match.group(1))
        except ValueError:
            raise URLPolicyViolation() from None

        return url

    allowed_prefixes = ALLOWED_PATH_PREFIXES[provider]

    if not any(
        path.startswith(prefix)
        if prefix.endswith("/")
        else path == prefix
        for prefix in allowed_prefixes
    ):
        raise URLPolicyViolation()

    return url


def validate_public_ip(address: str) -> str:
    """Reject non-public and special-purpose IP addresses."""

    import ipaddress

    try:
        ip = ipaddress.ip_address(address)

    except (ValueError, TypeError):
        raise URLPolicyViolation() from None

    if (
        ip.version == 6
        and ip.ipv4_mapped is not None
    ):
        ip = ip.ipv4_mapped

    if (
        not ip.is_global
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        raise URLPolicyViolation()

    return str(ip)


def validate_resolved_addresses(
    addresses: list[str],
) -> tuple[str, ...]:
    """Validate every resolved destination address."""

    if (
        type(addresses) is not list
        or not 1 <= len(addresses) <= 64
    ):
        raise URLPolicyViolation()

    validated = tuple(
        validate_public_ip(address)
        for address in addresses
    )

    return tuple(dict.fromkeys(validated))

def resolve_public_addresses(
    provider: str,
    url: str,
) -> tuple[str, ...]:
    """Resolve an allowlisted host and reject non-public IPs."""

    import socket

    validate_outbound_url(provider, url)

    hostname = ALLOWED_HOSTS[provider]

    try:
        results = socket.getaddrinfo(
            hostname,
            443,
            type=socket.SOCK_STREAM,
            proto=socket.IPPROTO_TCP,
        )

    except OSError:
        raise URLPolicyViolation() from None

    addresses = list(dict.fromkeys(
        result[4][0]
        for result in results
    ))

    return validate_resolved_addresses(addresses)
