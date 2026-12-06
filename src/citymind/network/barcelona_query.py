"""Canonical query construction for Barcelona XVPCA data."""

import re

from datetime import date
from urllib.parse import urlencode, urlsplit, parse_qs

from citymind.network.errors import URLPolicyViolation


PROVIDER_ID = "catalonia_xvpca"

BASE_URL = (
    "https://analisi.transparenciacatalunya.cat"
    "/resource/tasf-thgu.json"
)

MUNICIPALITY_CODE = "08019"
MAX_RECORDS = 100

QUERY_ORDER = "codi_eoi ASC,contaminant ASC,magnitud ASC"

WHERE_PATTERN = re.compile(
    r"codi_ine='08019' AND "
    r"data='([0-9]{4}-[0-9]{2}-[0-9]{2})"
    r"T00:00:00\.000'",
    flags=re.ASCII,
)


def build_barcelona_url(observation_date: date) -> str:
    """Build a fixed, date-specific Barcelona query."""

    if type(observation_date) is not date:
        raise URLPolicyViolation()

    where = (
        f"codi_ine='{MUNICIPALITY_CODE}' AND "
        f"data='{observation_date.isoformat()}"
        "T00:00:00.000'"
    )

    query = urlencode([
        ("$where", where),
        ("$order", QUERY_ORDER),
        ("$limit", str(MAX_RECORDS)),
    ])

    return BASE_URL + "?" + query


def validate_barcelona_url(url: str) -> str:
    """Accept only URLs matching the canonical query contract."""

    if (
        type(url) is not str
        or not url.isascii()
        or not 1 <= len(url) <= 2048
    ):
        raise URLPolicyViolation()

    if any(
        ord(character) <= 32
        or ord(character) == 127
        for character in url
    ):
        raise URLPolicyViolation()

    try:

        parsed = urlsplit(url)

        params = parse_qs(
            parsed.query,
            keep_blank_values=True,
            strict_parsing=True,
            max_num_fields=3,
            errors="strict",
        )

        if set(params) != {
            "$where", "$order", "$limit"
        }:
            raise URLPolicyViolation()

        if any(
            len(values) != 1
            for values in params.values()
        ):
            raise URLPolicyViolation()

        match = WHERE_PATTERN.fullmatch(
            params["$where"][0]
        )

        if match is None:
            raise URLPolicyViolation()

        requested_date = date.fromisoformat(
            match.group(1)
        )

    except (ValueError, UnicodeError):
        raise URLPolicyViolation() from None

    expected_url = build_barcelona_url(
        requested_date
    )

    if url != expected_url:
        raise URLPolicyViolation()

    return url
