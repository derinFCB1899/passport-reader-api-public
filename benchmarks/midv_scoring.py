"""Portable MIDV-2020 scoring for paired TD3 row transcriptions, without VIZ or OCR dependencies."""

import re
from datetime import date
from statistics import median


MRZ_FIELDS = ("given_names", "surname", "passport_number", "nationality", "birth_date", "sex", "expiry_date")


def edit_distance(left, right):
    previous = list(range(len(left) + 1))
    for i, char in enumerate(right, 1):
        current = [i]
        for j, ref in enumerate(left, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ref != char)))
        previous = current
    return previous[-1]


def _mrz_check(text, digit):
    if not re.fullmatch(r"[A-Z0-9<]+", text):
        return False
    total = sum((0 if char == "<" else int(char, 36)) * (7, 3, 1)[i % 3]
                for i, char in enumerate(text))
    return digit == str(total % 10)


def _mrz_date(block):
    if not re.fullmatch(r"[0-9]{7}", block) or not _mrz_check(block[:6], block[6]):
        return None
    try:
        # Only test calendar possibility, preserving YY and allowing 00-02-29.
        date(2000 + int(block[:2]), int(block[2:4]), int(block[4:6]))
    except ValueError:
        return None
    return block[:6]


def _mrz_fields(upper, lower):
    """Return verified components even when another component failed its check."""
    fields = dict.fromkeys(MRZ_FIELDS)
    if len(lower) != 44:
        return fields, False
    if re.fullmatch(r"[A-Z0-9]+<*", lower[:9]) and _mrz_check(lower[:9], lower[9]):
        fields["passport_number"] = lower[:9].rstrip("<")
    fields["birth_date"] = _mrz_date(lower[13:20])
    fields["expiry_date"] = _mrz_date(lower[21:28])

    # These three fields have independent check digits. Other fields do not.
    if not (fields["passport_number"] and fields["birth_date"] and fields["expiry_date"]):
        return fields, False
    if not re.fullmatch(r"[A-Z]{1,3}<*", lower[10:13]) or lower[20] not in "MF<":
        return fields, False
    fields["nationality"] = lower[10:13].rstrip("<")
    fields["sex"] = lower[20] if lower[20] in "MF" else None
    names = upper[5:]
    if (len(upper) != 44 or not re.fullmatch(r"P[A-Z<][A-Z]{1,3}<*", upper[:5])
            or not re.fullmatch(r"[A-Z]+(?:<[A-Z]+)*(?:<<[A-Z]+(?:<[A-Z]+)*)?<*", names)):
        return fields, False
    surname, separator, given = names.rstrip("<").partition("<<")
    # At the right edge a name may be truncated. A separator still bounds the surname.
    if separator or names.endswith("<"):
        fields["surname"] = surname.replace("<", " ")
    if given and names.endswith("<"):
        fields["given_names"] = given.replace("<", " ")
    optional = lower[28:42]
    personal = (optional == "<" * 14 and lower[42] == "<") or _mrz_check(optional, lower[42])
    composite = _mrz_check(lower[:10] + lower[13:20] + lower[21:43], lower[43])
    return fields, personal and composite


def _mrz_lines(lines):
    if isinstance(lines, str):
        lines = lines.splitlines()
    return tuple("".join(line.split()) if isinstance(line, str) else "" for line in (lines or ()))


def parse_observation(observed):
    raw = _mrz_lines(observed)
    if len(raw) > 2:
        return dict.fromkeys(MRZ_FIELDS), False
    return _mrz_fields(*(raw + ("", ""))[:2])


def score_mrz(reference, observed):
    """Score all characters, including filler and case errors. Never pad or repair OCR text."""
    ref = _mrz_lines(reference)
    if len(ref) != 2:
        raise ValueError("Expected a two-line TD3 reference")
    expected, reference_valid = _mrz_fields(*ref)
    if not reference_valid:
        raise ValueError("Invalid TD3 reference")
    raw = _mrz_lines(observed)
    pair = (raw + ("", ""))[:2]
    edits = sum(edit_distance(a, b) for a, b in zip(ref, pair)) + sum(map(len, raw[2:]))
    actual, valid = parse_observation(raw)
    return {"edits": edits, "exact": ref == raw, "valid": valid, "expected": expected, "actual": actual}


def summarize_mrz(rows):
    """Pool scores for a single reader and split. Exclude reference fields with unknown extent."""
    rows = list(rows)
    if not rows:
        raise ValueError("No scored MRZ rows")
    n = len(rows)
    correct = wrong = missed = 0
    for row in rows:
        for key in MRZ_FIELDS:
            expected, actual = row["expected"][key], row["actual"][key]
            if expected is None:
                continue
            if actual is None:
                missed += 1
            elif actual == expected:
                correct += 1
            else:
                wrong += 1
    readable = correct + wrong + missed

    def percentage(count, total):
        return round(100 * count / total, 2) if total else None

    return {
        "n": n,
        "cer_pct": percentage(sum(row["edits"] for row in rows), 88 * n),
        "exact_pct": percentage(sum(row["exact"] for row in rows), n),
        "valid_pct": percentage(sum(row["valid"] for row in rows), n),
        "correct": correct, "wrong": wrong, "missed": missed, "readable": readable,
        "precision_pct": percentage(correct, correct + wrong),
        "recall_pct": percentage(correct, readable),
        "median_ms": round(median(row["seconds"] for row in rows) * 1000, 2),
    }
