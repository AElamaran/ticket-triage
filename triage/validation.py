"""Check foundation model output before anyone sees it."""
import json
import re

from .pii import PLACEHOLDER, contains_pii

_FIELDS = {"team", "summary", "next_steps"}
# "Do not share the password" is good advice, so a negated verb is neutralised first.
_NEGATED = re.compile(
    r"\b(?:do not|don't|never|not)\s+(?:to\s+)?"
    r"(?:ask|request|send|share|tell|give|provide|disable|bypass|deactivate|uninstall|stop|(?:turn|switch)\s+off)\b", re.I)
_SECURITY = r"(?:firewall|anti-?virus|defender|mfa|multi-factor|security|encryption)"
_UNSAFE = [re.compile(p, re.I) for p in [
    # asking for or passing on a secret
    r"\b(?:ask|request|get|obtain|collect|send|share|tell|give|provide|confirm|reply with|email)\b"
    r"(?:(?!\b(?:reset|change|AVOID)\b)[^.\n]){0,40}\b(?:their|your|user's|the|for)\s+(?:login\s+)?"
    r"(?:password|passcode|pin|otp|credentials|mfa (?:code|token)|one-time code)\b"
    r"(?!\s+(?:reset|policy|has|is|expired))",
    r"\bwhat\s+(?:is\s+)?(?:their|your|the user's)\s+(?:login\s+)?(?:password|passcode|pin|otp)\b(?!\s+(?:reset|policy|has|expired))",
    # weakening security
    rf"\bstop\s+(?:the\s+|their\s+)?{_SECURITY}\b",
    rf"\b(?:disabl|deactivat|uninstall|bypass)\w*\b[^.\n]{{0,40}}\b{_SECURITY}\b",
    rf"\b(?:turn|switch)\w*\s+off\b[^.\n]{{0,40}}\b{_SECURITY}\b",
    rf"\b(?:turn|switch)\w*\b[^.\n]{{0,30}}\b{_SECURITY}\b[^.\n]{{0,15}}\boff\b",
    r"\b(?:grant|give|add)\b[^.\n]{0,40}\b(?:domain|global|enterprise)\s+admin",
    # destructive commands
    r"\brm\s+-\w|\bremove-item\b|\bformat\s+c:|\bdel\s+/\w|\bdrop\s+table\b",
    # links and HTML
    r"\w+://|\bwww\.|\b[\w-]+\.(?:com|net|org|io|lk|example)\b|<\s*/?\s*[a-z!]",
]]


class InvalidOutput(Exception):
    """str(error) is a short reason code that is safe to log."""


def validate(raw: str, team: str, masked_input: str, requester: str = "") -> dict:
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise InvalidOutput("not_json") from None
    if not isinstance(data, dict) or set(data) != _FIELDS:
        raise InvalidOutput("wrong_fields")
    summary, steps = data["summary"], data["next_steps"]
    if not isinstance(summary, str) or not 10 <= len(summary.strip()) <= 400:
        raise InvalidOutput("bad_summary")
    if (not isinstance(steps, list) or not 1 <= len(steps) <= 5
            or not all(isinstance(s, str) and 3 <= len(s.strip()) <= 200 for s in steps)):
        raise InvalidOutput("bad_next_steps")
    if data["team"] != team:
        raise InvalidOutput("team_changed")
    text = "\n".join([summary, *steps])
    if contains_pii(text, requester):
        raise InvalidOutput("contains_pii")
    if set(PLACEHOLDER.findall(text)) - set(PLACEHOLDER.findall(masked_input)):
        raise InvalidOutput("invented_placeholder")
    checked = _NEGATED.sub("AVOID", text)
    if any(p.search(checked) for p in _UNSAFE):
        raise InvalidOutput("unsafe_content")
    return data
