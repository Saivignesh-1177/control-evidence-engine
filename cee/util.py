"""Small helpers shared by every module: time parsing, hashing, canonical JSON."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Optional

_FRACTION = re.compile(r"\.(\d+)")
# Values the AWS credential report uses for "no date".
_NO_DATE = {"", "n/a", "no_information", "not_supported", "none", "null"}


def parse_time(value: Any) -> Optional[datetime]:
    """Parse the timestamp formats the cloud APIs return. Returns None for "no date".

    Handles 'Z' suffixes and 7-digit fractions (Graph) on Python 3.9, whose
    fromisoformat accepts neither.
    """
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in _NO_DATE:
        return None
    text = text.replace("Z", "+00:00").replace("z", "+00:00")
    text = _FRACTION.sub(lambda m: "." + m.group(1)[:6].ljust(6, "0"), text, count=1)
    if len(text) == 10:  # plain date
        text += "T00:00:00+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def days_between(earlier: Optional[datetime], later: datetime) -> Optional[int]:
    return None if earlier is None else (later - earlier).days


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical(obj: Any) -> bytes:
    """Deterministic JSON bytes: the thing we hash."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def same_person(a: Any, b: Any) -> bool:
    """True when two free-text identities name the same account.

    Drops anything in parentheses, uses the whole email address if there is one, otherwise the whole
    name, case-insensitive, with '.', '_', '-' and spaces treated as equal. A bare name also matches
    an email whose local part is that name, so "Priya Raman" matches priya.raman@contoso.example.
    """
    def who(v: Any) -> str:
        text = re.sub(r"\([^)]*\)", " ", str(v or "")).casefold()
        email = re.search(r"[^\s<>,;]+@[^\s<>,;]+", text)
        return " ".join(re.split(r"[\s._-]+", email.group(0) if email else text)).strip()
    x, y = who(a), who(b)
    if not x or not y:
        return False
    if ("@" in x) != ("@" in y):  # one name, one email: compare the name with the email's local part
        x, y = (x.split("@")[0].strip(), y) if "@" in x else (x, y.split("@")[0].strip())
    return x == y
