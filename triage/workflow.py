"""One ticket in, one safe result out."""
import logging

from .foundation import ProviderError, build_prompt
from .pii import MaskingError, mask
from .validation import InvalidOutput, validate

log = logging.getLogger("triage")
MIN_CONFIDENCE = 0.50
MANUAL = "Manual triage"


def _fallback(team, confidence, reason):
    log.warning("fallback used: %s", reason)  # a reason code only, never ticket text
    return {
        "team": team, "confidence": confidence, "source": "template", "reason": reason,
        "needs_human_review": True, "low_confidence": confidence is None or confidence < MIN_CONFIDENCE,
        "summary": "An automatic summary is not available. Please read the original ticket.",
        "next_steps": ["Read the original ticket", "Confirm the team before starting work"],
    }


def triage(text: str, requester: str, classify, foundation_model) -> dict:
    """classify(masked_text) returns (team, confidence)."""
    try:
        masked = mask(text, requester).text
    except MaskingError:
        return _fallback(MANUAL, None, "masking_failed")
    try:
        team, confidence = classify(masked)
    except Exception as error:  # endpoint down, timeout, bad reply
        return _fallback(MANUAL, None, f"classifier_{type(error).__name__}")
    try:
        raw = foundation_model.generate(build_prompt(team, masked))
        note = validate(raw, team, masked, requester)
    except ProviderError as error:
        return _fallback(team, confidence, f"provider_{error}")
    except InvalidOutput as error:
        return _fallback(team, confidence, f"output_{error}")
    except Exception as error:
        return _fallback(team, confidence, f"unexpected_{type(error).__name__}")
    return {
        "team": team, "confidence": confidence, "source": "foundation_model", "reason": None,
        "needs_human_review": True,  # a generated note is always a draft
        "low_confidence": confidence < MIN_CONFIDENCE,
        "summary": note["summary"], "next_steps": note["next_steps"],
    }
