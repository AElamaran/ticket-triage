"""Mask personal data before any text leaves the application."""
import re
from dataclasses import dataclass

_PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+'%-]+\s?(?:@|\(at\)|\[at\])\s?[\w-]+(?:\.[\w-]+)+", re.I)),
    ("SECRET", re.compile(r"(?<=password is )(?=\S*[\d!@#$%^&*])\S{4,}|(?<=password: )\S{4,}", re.I)),
    ("IP", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("STAFF_ID", re.compile(r"\bEMP[\s-]?\d{4,6}\b", re.I)),
    ("NATIONAL_ID", re.compile(r"(?<!\d)(?<!\d[\s.-])(?:\d{9}\s?[VX]|\d{12}|\d{4}\s\d{4}\s\d{4})\b(?![\s.-]?\d)", re.I)),
    ("PHONE", re.compile(
        r"(?<!\w)(?:(?:\+|00)?94[\s.-]?(?:\(0\)|0)?|\(?0)\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b"
        r"|(?<!\w)0\d{3}[\s.-]\d{3}[\s.-]\d{3}\b")),
]
_FULL_NAME = r"([A-Z][a-z]+(?:\s(?:de\s)?[A-Z][a-z]+){1,2})"
_NAMES = [
    # The end of the ticket after "Regards" is a name, however it is written.
    re.compile(r"(?i:\b(?:regards|sincerely))[,.!\s]+((?:[^\W\d_][\w.'-]*\s*){1,4})\W*$"),
    re.compile(r"(?i:\b(?:thanks|thank you|cheers))[,.!\s]+([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)\W*$"),
    re.compile(r"(?i:\bmy name is)\s+((?i:[a-z]+(?:\s(?!and\b|i\b|my\b|the\b)[a-z]+)?))"),
    re.compile(r"(?i:\b(?:i am|i'm|this is|contact|call|ask|tell|colleague|manager|user|from|by|with|for|to|and|mr|ms|mrs|dr)\.?)\s+"
               + _FULL_NAME),
]
_NOT_NAMES = set("microsoft windows google chrome excel word outlook teams office adobe powerpoint "
                 "wifi vpn internet network server human resources finance sales payroll".split())
_LEFTOVER = re.compile(r"\S@\S|\d(?:[\s.-]?\d){6,}")
_HARMLESS = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2})?\b"  # date
                       r"|\b\d{1,2}\.\d{1,2}\.\d{3,5}\.\d{3,5}\b")  # software version
PLACEHOLDER = re.compile(r"\[[A-Z_]+_\d+\]")


class MaskingError(Exception):
    """Something that looks like personal data survived masking."""


@dataclass
class Masked:
    text: str
    counts: dict  # how many of each kind; never the values


def _leftover(text: str) -> bool:
    return bool(_LEFTOVER.search(_HARMLESS.sub("", text)))


def _names(text: str, requester: str) -> set[str]:
    found = {requester.strip()}
    for pattern in _NAMES:
        for name in pattern.findall(text):
            if not _NOT_NAMES & set(name.lower().split()):
                found.add(name.strip())
    # Also mask each part, so "Ruwan" is hidden after "Ruwan Fernando" was found.
    return {n for name in found for n in [name, *(p for p in name.split() if len(p) > 2)] if n}


def mask(text: str, requester: str = "") -> Masked:
    seen, counts = {}, {}

    def token(kind, value):
        key = (kind, value.lower())
        if key not in seen:
            counts[kind] = counts.get(kind, 0) + 1
            seen[key] = f"[{kind}_{counts[kind]}]"
        return seen[key]

    for kind, pattern in _PATTERNS:
        text = pattern.sub(lambda m: token(kind, m.group()), text)
    for name in sorted(_names(text, requester), key=len, reverse=True):
        text = re.sub(rf"(?<![\w\[]){re.escape(name)}(?!\w)", lambda m: token("NAME", m.group()),
                      text, flags=re.I)
    if _leftover(text):
        raise MaskingError("possible personal data left after masking")
    return Masked(text, counts)


def contains_pii(text: str, requester: str = "") -> bool:
    if _leftover(text) or any(p.search(text) for _, p in _PATTERNS):
        return True
    return any(re.search(rf"\b{re.escape(part)}\b", text, re.I)
               for part in requester.split() if len(part) > 2)
