"""Score observable values and abstentions independently."""

import unicodedata
from collections import Counter, defaultdict


FIELDS = ("document_type", "given_names", "surname", "passport_number", "nationality",
          "date_of_birth", "sex", "date_of_issue", "date_of_expiry", "issuing_country",
          "place_of_birth", "mrz")
IDENTITY_FIELDS = ("given_names", "surname", "passport_number", "nationality",
                   "date_of_birth", "sex", "date_of_expiry")
OUTCOMES = ("exact", "normalized_only", "wrong", "missed", "correct_null", "unsupported_fill")


def normalize(field, value):
    if field == "mrz":
        # Neither check digits nor filler characters can be removed for credit.
        return tuple(value)
    if field in {"surname", "given_names", "place_of_birth", "document_type"}:
        return " ".join(unicodedata.normalize("NFC", value).casefold().split())
    return value  # Codes, numbers and ISO dates retain their exact semantics.


def classify(field, expected, actual):
    if expected is None:
        return "correct_null" if actual is None else "unsupported_fill"
    if actual is None:
        return "missed"
    if actual == expected:
        return "exact"
    return "normalized_only" if normalize(field, actual) == normalize(field, expected) else "wrong"


def ratio(n, d):
    return round(n / d, 6) if d else None


def summarize(counts):
    n = Counter(counts)
    correct = n["exact"] + n["normalized_only"]
    visible = correct + n["wrong"] + n["missed"]
    unavailable = n["correct_null"] + n["unsupported_fill"]
    returned = correct + n["wrong"] + n["unsupported_fill"]
    decisions = visible + unavailable
    return {**{k: n[k] for k in OUTCOMES}, "decisions": decisions, "eligible": visible,
            "unavailable": unavailable, "returned": returned,
            "exact_match": ratio(n["exact"], visible), "normalized_exact_match": ratio(correct, visible),
            "precision": ratio(correct, returned), "recall": ratio(correct, visible),
            "f1": ratio(2 * correct, returned + visible), "coverage": ratio(correct + n["wrong"], visible),
            "abstention_rate": ratio(decisions - returned, decisions),
            "false_acceptance_rate": ratio(n["wrong"] + n["unsupported_fill"], decisions),
            "hallucination_proxy_rate": ratio(n["unsupported_fill"], unavailable)}


def score(cases, cross_zone=False, *, keys=FIELDS):
    total = Counter()
    fields = defaultdict(Counter)
    conditions = defaultdict(Counter)
    unavailable = defaultdict(Counter)
    full = 0
    for case in cases:
        counts = Counter()
        for key in keys:
            actual = case["actual"][key]
            if cross_zone and set(case["sources"][key]) != {"visual", "mrz"}:
                actual = None
            outcome = classify(key, case["expected"][key], actual)
            counts[outcome] += 1
            fields[key][outcome] += 1
            if key in case["unavailable"]:
                unavailable[case["unavailable"][key]][outcome] += 1
        total.update(counts)
        conditions[case["condition"]].update(counts)
        full += counts["exact"] + counts["normalized_only"] + counts["correct_null"] == len(keys)
    return {"overall": summarize(total), "full_documents": full, "document_accuracy": ratio(full, len(cases)),
            "by_field": {k: summarize(v) for k, v in fields.items()},
            "by_condition": {k: summarize(v) for k, v in conditions.items()},
            "by_unavailable_reason": {k: summarize(v) for k, v in unavailable.items()}}
