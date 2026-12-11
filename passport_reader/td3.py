"""ICAO 9303 Part 4, section 4.2.2. Positions below are zero-based."""

from dataclasses import dataclass
import re

from .engine import _checked, _date
from .schema import Checks


@dataclass
class Reading:
    fields: dict[str, str]
    checks: Checks
    passport: bool
    complete: bool


def read_td3(upper: str, lower: str) -> Reading:
    """Parse 44-cell observations. A '?' is an unobserved cell, never a filler."""
    fields = {}
    checks = Checks()
    if any(not re.fullmatch(r"[A-Z0-9<?]{44}", line) for line in (upper, lower)):
        return Reading(fields, checks, False, False)
    if not re.fullmatch(r"P[A-Z<?]", upper[:2]):
        return Reading(fields, checks, False, False)

    def checked(text, digit):
        if "?" in text + digit:
            return None
        return _checked(text, digit)

    # An extended number shifts its check digit into optional data. This reader
    # leaves it unresolved and does not return its first nine characters.
    if lower[9] != "<":
        checks.passport_number = checked(lower[:9], lower[9])
    if checks.passport_number and re.fullmatch(r"[A-Z0-9]+<*", lower[:9]):
        fields["passport_number"] = lower[:9].rstrip("<")
    for name, block in (("date_of_birth", lower[13:20]), ("date_of_expiry", lower[21:28])):
        check = checked(block[:6], block[6])
        setattr(checks, name, check)
        if check and _date(block):
            fields[name] = block[:6]
    optional = lower[28:42]
    if lower[9] != "<":
        checks.optional_data = (True if optional == "<" * 14 and lower[42] == "<"
                                else checked(optional, lower[42]))
    checks.composite = checked(lower[:10] + lower[13:20] + lower[21:43], lower[43])
    for key, code in (("nationality", lower[10:13]), ("issuing_country", upper[2:5])):
        if re.fullmatch(r"[A-Z]{1,3}<*", code):
            fields[key] = code.rstrip("<")
    if lower[20] in ("F", "M"):
        fields["sex"] = lower[20]
    names = upper[5:]
    if names.endswith("<") and re.fullmatch(r"[A-Z<]+", names):
        primary, sep, secondary = names.rstrip("<").partition("<<")
        for key, raw in (("surname", primary), ("given_names", secondary)):
            if raw and (sep or key == "surname"):
                fields[key] = " ".join(raw.replace("<", " ").split())
    # Require an upper-line document marker and independently checked numeric
    # fields before exposing any unchecked name, country, or sex character.
    passport = sum(bool(fields.get(k)) for k in ("passport_number", "date_of_birth", "date_of_expiry")) >= 2
    if passport:
        fields["document_type"] = "passport"
    # A raw zone contains unchecked positions. Its release also requires two
    # agreeing image reads in the adapter and valid characters in each zone.
    grammar = (re.fullmatch(r"P[A-Z<][A-Z<]{3}[A-Z<]{39}", upper)
               and re.fullmatch(r"[A-Z0-9<]{9}[0-9][A-Z<]{3}[0-9]{7}[MF<][0-9]{7}[A-Z0-9<]{14}[0-9<][0-9]", lower))
    # A numerical check can pass for an all-filler field. The raw MRZ also
    # needs the mandatory identifiers. A truncated printed name can be
    # transcribed literally even when it cannot establish the full surname.
    name_layout = re.fullmatch(r"[A-Z]+(?:<[A-Z]+)*(?:<<[A-Z]+(?:<[A-Z]+)*)?<*", names)
    mandatory = ("passport_number", "issuing_country", "nationality", "date_of_birth", "date_of_expiry")
    complete = bool(grammar and name_layout and all(fields.get(k) for k in mandatory)
                    and all(checks.model_dump().values()))
    return Reading(fields, checks, passport, complete)
