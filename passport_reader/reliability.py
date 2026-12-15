"""Field-level abstention shared by OCR and vision-language adapters."""

from datetime import date, datetime
import re
import unicodedata
from typing import Literal, Protocol

from PIL import Image
from pydantic import Field

from .schema import (CaptureQuality, Checks, ExtractionResponse, FieldEvidence, ModelInfo,
                     PassportData, StrictModel, Validation)
from .td3 import read_td3


class Observations(StrictModel):
    """Adapters supply an MRZ only after *both* views transcribe both lines alike.

    Partial agreed_mrz_fields come from character crops checked on two views.
    Visual evidence must be transcribed per labeled field on separate views.
    """

    mrz: tuple[str, str] | None = None
    agreed_mrz_fields: dict[str, str] = Field(default_factory=dict)
    agreed_mrz_checks: Checks = Field(default_factory=Checks)
    quality: CaptureQuality | None = None
    visual: dict[str, str] = Field(default_factory=dict)
    visual_confirmed: dict[str, str] = Field(default_factory=dict)


class Adapter(Protocol):
    info: ModelInfo

    def observe(self, image: Image.Image) -> Observations: ...


DATE_FIELDS = ("date_of_birth", "date_of_issue", "date_of_expiry")
DateFormat = Literal["mrz", "tr"]
TEXT_FIELDS = ("given_names", "surname", "place_of_birth")


def _full_date(value):
    """Only four-digit years. Day/month ambiguity stays unresolved."""
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return None
    match = re.fullmatch(r"([0-9]{1,2})([./-])([0-9]{1,2})\2([0-9]{4})", value)
    if match:
        a, b, y = int(match[1]), int(match[3]), int(match[4])
        if a != b and max(a, b) <= 12:
            return None
        try:
            return date(y, min(a, b), max(a, b)).isoformat()
        except ValueError:
            return None
    # Limited to explicit English month names with a known grammar.
    match = re.fullmatch(r"([0-9]{1,2})[ -]([A-Za-z]{3,9})[ -]([0-9]{4})", value)
    if match:
        for fmt in ("%d %b %Y", "%d %B %Y"):
            try:
                return datetime.strptime(" ".join(match.groups()), fmt).date().isoformat()
            except ValueError:
                continue
    return None


def _normalized(key, text):
    if not text or len(text) > 128:
        return None
    value = " ".join(text.split())
    if key in DATE_FIELDS:
        return _full_date(value)
    if key in TEXT_FIELDS:
        return value if value and any(c.isalpha() for c in value) and all(
            c.isalpha() or c in " -.'’" or unicodedata.category(c) == "Mn" for c in value) else None
    if key == "document_type":
        return "passport" if value.casefold() == "passport" else None
    value = value.upper()
    if key in ("nationality", "issuing_country"):
        return value if re.fullmatch(r"[A-Z]{1,3}", value) else None
    if key == "sex":
        return value if value in ("F", "M", "X") else None
    if key == "passport_number":
        return value if re.fullmatch(r"[A-Z0-9]{1,20}", value) else None
    return None


def _name_forms(value):
    """Compare a limited set of explicit MRZ transliterations; keep the VIZ spelling."""
    value = value.upper()
    extended = value.translate(str.maketrans({"Ä": "AE", "Ö": "OE", "Ü": "UE", "Å": "AA",
                                             "Æ": "AE", "Ø": "OE", "Œ": "OE", "Ð": "D", "Þ": "TH"}))
    return {"".join(c for c in unicodedata.normalize("NFKD", s) if c.isalpha())
            for s in (value, extended)}


def _same_mrz(key, visual, mrz):
    if key in DATE_FIELDS:
        return visual.replace("-", "")[-6:] == mrz
    if key in TEXT_FIELDS:
        return bool(_name_forms(visual) & _name_forms(mrz))
    return visual == mrz


def _decision(key, obs, mrz_values, checks):
    raw_values = [m.get(key) for m in (obs.visual, obs.visual_confirmed)]
    a, b = (_normalized(key, s) for s in raw_values)
    mrz = mrz_values.get(key)
    sources = (["mrz"] if mrz else []) + (["visual"] if any(raw_values) else [])
    def result(value, state, reason, from_sources=None):
        return value, FieldEvidence(state=state, sources=sources if from_sources is None else from_sources,
                                    reason=reason)

    if key in ("passport_number", "date_of_birth", "date_of_expiry"):
        if getattr(checks, key) is False or checks.composite is False:
            return result(None, "invalid", "mrz_check_failed", ["mrz"])
    if (a and b and a.casefold() != b.casefold()) or (mrz and any(
        not _same_mrz(key, v, mrz) for v in (a, b) if v)):
        return result(None, "conflicting", "readings_disagree")
    if mrz and key in DATE_FIELDS and any(
            re.fullmatch(r"[0-9]{6}", v or "") and v != mrz for v in raw_values):
        return result(None, "conflicting", "printed_date_disagrees")
    if a and b and a.casefold() == b.casefold():
        return result(a, "accepted", "zones_agree" if mrz else "visual_views_agree")
    if mrz and key in DATE_FIELDS:
        return result(None, "ambiguous", "four_digit_year_unconfirmed")
    if mrz and (value := _normalized(key, mrz)):
        return result(value, "accepted", "mrz_views_agree", ["mrz"])
    if any(raw_values):
        return result(None, "ambiguous", "visual_value_unconfirmed")
    if key in ("date_of_issue", "place_of_birth"):
        return result(None, "unsupported", "requires_labeled_visual_value")
    return result(None, "unreadable", "insufficient_readable_evidence")


def withhold_conflicts(fields: dict[str, str | None], visual, confirmation, *, date_format: DateFormat = "mrz"):
    """Require MRZ evidence. Only two matching visual readings can extend the year."""
    aliases = {"birth_date": "date_of_birth", "expiry_date": "date_of_expiry"}
    observed = Observations(visual=visual, visual_confirmed=confirmation)
    result = fields.copy()
    full_dates = {}
    for field, value in fields.items():
        if value is None:
            continue
        key = aliases.get(field, field)
        confirmed, evidence = _decision(key, observed, {key: value}, observed.agreed_mrz_checks)
        if evidence.state == "conflicting":
            result[field] = None
        elif date_format == "tr" and field in aliases:
            if confirmed:
                full_dates[field] = confirmed
            year = confirmed[:4] if confirmed else value[:2]
            result[field] = f"{value[4:6]}.{value[2:4]}.{year}"
    birth, expiry = full_dates.get("birth_date"), full_dates.get("expiry_date")
    if birth and expiry and birth > expiry:
        result["birth_date"] = result["expiry_date"] = None
    elif birth and birth > date.today().isoformat():
        result["birth_date"] = None
    return result


def resolve(obs: Observations, model: ModelInfo, processing_time_ms: float) -> ExtractionResponse:
    parsed = read_td3(*obs.mrz) if obs.mrz else None
    checks = parsed.checks if parsed else obs.agreed_mrz_checks
    mrz_values = dict(obs.agreed_mrz_fields)
    if parsed and parsed.passport:
        mrz_values.update(parsed.fields)
    has_mrz = mrz_values.get("document_type") == "passport"
    visual_count = sum(bool((a := _normalized(k, obs.visual.get(k))) and
                            (b := _normalized(k, obs.visual_confirmed.get(k))) and a.casefold() == b.casefold())
                       for k in PassportData.model_fields if k != "mrz")
    has_heading = all(_normalized("document_type", v.get("document_type"))
                      for v in (obs.visual, obs.visual_confirmed))
    identified = has_mrz or (has_heading and visual_count >= 2)
    data, evidence = {}, {}
    for key in ("document_type", *PassportData.model_fields):
        if not identified:
            value, info = None, FieldEvidence(state="unreadable", sources=[], reason="passport_unconfirmed")
        elif key == "mrz":
            valid = bool(parsed and parsed.complete)
            value = obs.mrz if valid else None
            info = FieldEvidence(state="accepted" if valid else "unreadable",
                                 sources=["mrz"] if has_mrz else [],
                                 reason="two_lines_and_all_checks" if valid else "complete_zone_unconfirmed")
        else:
            value, info = _decision(key, obs, mrz_values, checks)
        data[key], evidence[key] = value, info
    date_conflicts = set()
    for earlier, later in (("date_of_birth", "date_of_issue"), ("date_of_birth", "date_of_expiry"),
                           ("date_of_issue", "date_of_expiry")):
        if data[earlier] and data[later] and data[earlier] > data[later]:
            date_conflicts.update((earlier, later))
    for key in date_conflicts:
        data[key] = None
        evidence[key] = FieldEvidence(state="conflicting", sources=evidence[key].sources,
                                      reason="date_order_conflict")
    if data["date_of_birth"] and data["date_of_birth"] > date.today().isoformat():
        data["date_of_birth"] = None
        evidence["date_of_birth"] = FieldEvidence(state="invalid", sources=evidence["date_of_birth"].sources,
                                                  reason="birth_date_in_future")
    if data["mrz"] and any(evidence[k].state in ("invalid", "conflicting") for k in mrz_values if k in evidence):
        data["mrz"] = None
        evidence["mrz"] = FieldEvidence(state="conflicting", sources=["mrz", "visual"],
                                        reason="unresolved_field_disagreement")
    missing = [key for key in data if data[key] is None]
    status = "unreadable" if not identified else "partial" if missing else "complete"
    document_type = data.pop("document_type")
    return ExtractionResponse(document_type=document_type, status=status, data=PassportData(**data),
                              validation=Validation(mrz_detected=has_mrz, checks=checks,
                                                    uncertain_fields=missing, fields=evidence, quality=obs.quality),
                              model=model, processing_time_ms=processing_time_ms)
