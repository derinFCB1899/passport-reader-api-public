"""TD3 position boundaries, abstentions, and the shared public response."""

from unittest import TestCase

from pydantic import ValidationError

from passport_reader.ocr import TextLine, _labeled_values
from passport_reader.reliability import Observations, resolve
from passport_reader.schema import ModelInfo, PassportData
from passport_reader.td3 import read_td3


UPPER = "P<UTOERIKSSON<<ANNA<MARIA".ljust(44, "<")
LOWER = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"
MODEL = ModelInfo(id="test", revision="fixture")


def make_response(visual=None, confirmation=None, *, upper=UPPER, lower=LOWER):
    visual = visual or {}
    pair = (upper, lower) if upper is not None else None
    obs = Observations(mrz=pair, visual=visual,
                       visual_confirmed=visual if confirmation is None else confirmation)
    return resolve(obs, MODEL, 1.0)


class ReliabilityTests(TestCase):
    def test_td3_reference_including_optional_and_composite(self):
        reading = read_td3(UPPER, LOWER)
        self.assertTrue(reading.complete)
        self.assertTrue(all(reading.checks.model_dump().values()))
        self.assertEqual(reading.fields["given_names"], "ANNA MARIA")
        self.assertEqual(reading.fields["passport_number"], "L898902C3")
        self.assertEqual(reading.fields["date_of_birth"], "740812")

    def test_individual_and_composite_failure(self):
        for i, check in ((9, "passport_number"), (19, "date_of_birth"),
                         (27, "date_of_expiry"), (42, "optional_data"), (43, "composite")):
            with self.subTest(pos=i):
                d = str((int(LOWER[i]) + 1) % 10)
                value = LOWER[:i] + d + LOWER[i + 1:]
                parsed = read_td3(UPPER, value)
                self.assertFalse(getattr(parsed.checks, check))
                self.assertFalse(parsed.complete)
                response = make_response(lower=value)
                self.assertIsNone(response.data.mrz)
                self.assertIsNone(response.data.passport_number)
                self.assertEqual(response.data.surname, "ERIKSSON")

    def test_unused_optional_field_accepts_printed_filler_or_zero(self):
        lower = "XK48367290UTO9306152F3208313<<<<<<<<<<<<<<02"
        for char in ("<", "0"):
            self.assertTrue(read_td3(UPPER, lower[:42] + char + lower[43]).complete)

    def test_missing_mandatory_content_prevents_complete_zone_despite_valid_digits(self):
        empty_number = "<<<<<<<<<0UTO7408122F1204159ZE184226B<<<<<12"
        for upper, lower in ((UPPER, empty_number), (UPPER[:2] + "<<<" + UPPER[5:], LOWER),
                             (UPPER, LOWER[:10] + "<<<" + LOWER[13:]),
                             (UPPER[:5] + "<" * 39, LOWER),
                             (UPPER[:5] + "<<ANNA".ljust(39, "<"), LOWER)):
            with self.subTest(upper=upper, lower=lower):
                parsed = read_td3(upper, lower)
                self.assertTrue(all(parsed.checks.model_dump().values()))
                self.assertTrue(parsed.passport)
                self.assertFalse(parsed.complete)
                response = make_response(upper=upper, lower=lower)
                self.assertIsNone(response.data.mrz)
                self.assertEqual(response.data.sex, "F")

    def test_observed_primary_identifier_can_be_a_mononym_or_printed_truncation(self):
        for name in ("ERIKSSON".ljust(39, "<"), "A" * 39):
            self.assertTrue(read_td3(UPPER[:5] + name, LOWER).complete)

    def test_extended_or_unknown_numbers_do_not_return_a_prefix(self):
        self.assertNotIn("passport_number", read_td3(UPPER, LOWER[:9] + "<" + LOWER[10:]).fields)
        parsed = read_td3(UPPER, "?" + LOWER[1:])
        self.assertIsNone(parsed.checks.passport_number)
        self.assertIsNone(parsed.checks.composite)
        self.assertFalse(parsed.complete)

    def test_truncated_name_and_unchecked_codes(self):
        reading = read_td3(UPPER[:-1] + "A", LOWER[:10] + "CAN" + LOWER[13:])
        self.assertNotIn("surname", reading.fields)
        self.assertEqual(reading.fields["nationality"], "CAN")
        self.assertTrue(reading.checks.composite)

    def test_unobserved_century_and_missing_visual_fields(self):
        r = make_response()
        self.assertEqual(r.document_type, "passport")
        self.assertIsNone(r.data.date_of_birth)
        self.assertEqual(r.validation.fields["date_of_birth"].state, "ambiguous")
        self.assertEqual(r.validation.fields["place_of_birth"].state, "unsupported")
        self.assertEqual(r.data.mrz, (UPPER, LOWER))

    def test_labeled_viz_confirms_date_and_preserves_spelling(self):
        r = make_response({"date_of_birth": "12 AUG 1974", "surname": "Ériksson"})
        self.assertEqual(r.data.date_of_birth, "1974-08-12")
        self.assertEqual(r.data.surname, "Ériksson")
        self.assertEqual(r.validation.fields["surname"].sources, ["mrz", "visual"])
        r = make_response({"date_of_birth": "1974-08-12"}, {})
        self.assertIsNone(r.data.date_of_birth)

    def test_contradiction_between_zones_suppresses_disputed_value_and_raw_mrz(self):
        r = make_response({"passport_number": "DIFFERENT"})
        self.assertIsNone(r.data.passport_number)
        self.assertIsNone(r.data.mrz)
        self.assertEqual(r.validation.fields["passport_number"].state, "conflicting")
        self.assertEqual(r.data.given_names, "ANNA MARIA")

    def test_visual_order_locale_and_future_dates(self):
        r = make_response({"date_of_issue": "01/02/2011"})
        self.assertIsNone(r.data.date_of_issue)
        r = make_response({"date_of_issue": "2013-01-01", "date_of_expiry": "2012-04-15"})
        self.assertIsNone(r.data.date_of_expiry)
        self.assertIsNone(r.data.date_of_issue)
        r = make_response({"date_of_birth": "2174-08-12"})
        self.assertIsNone(r.data.date_of_birth)
        self.assertEqual(r.validation.fields["date_of_birth"].reason, "birth_date_in_future")

    def test_negative_unconfirmed_heading_and_viz_only_identity(self):
        r = make_response({"document_type": "passport", "surname": "SMITH"}, upper=None)
        self.assertEqual(r.status, "unreadable")
        r = make_response({"given_names": "ALICE", "surname": "SMITH"}, upper=None)
        self.assertIsNone(r.document_type)
        r = make_response({"given_names": "ALICE", "surname": "SMITH", "document_type": "passport"},
                          upper=None)
        self.assertEqual(r.document_type, "passport")
        self.assertFalse(r.validation.mrz_detected)
        self.assertEqual(r.data.surname, "SMITH")

    def test_wrong_mrz_type_or_wrong_length(self):
        for upper in ("V" + UPPER[1:], UPPER[:-1], UPPER + "<"):
            self.assertFalse(read_td3(upper, LOWER).passport)
            self.assertEqual(make_response(upper=upper).status, "unreadable")

    def test_layout_read_maps_values_within_the_right_column(self):
        lines = [TextLine("Surname", 10, 20, 12), TextLine("Nationality", 150, 20, 12),
                 TextLine("ERIKSSON", 10, 40, 20), TextLine("UTO", 150, 40, 20),
                 TextLine("Place of birth: TOWN", 10, 100, 12)]
        self.assertEqual(_labeled_values(lines), {"surname": "ERIKSSON", "nationality": "UTO",
                                                 "place_of_birth": "TOWN"})

    def test_schema_rejects_wrong_scalar_type_and_extra_fields(self):
        data = dict.fromkeys(PassportData.model_fields)
        for bad in ({"surname": 1}, {"date_of_issue": "210731"}, {"nickname": "ABC"}):
            with self.assertRaises(ValidationError):
                PassportData(**(data | bad))
