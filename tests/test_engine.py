import unittest
from unittest.mock import patch

from PIL import Image

from passport_reader import engine


class FieldValidationTests(unittest.TestCase):
    def setUp(self):
        self.reading = {
            "marker": "P", "given_names": "ANNA MARIA", "surname": "ERIKSSON",
            "number_checked": "L898902C36", "nationality": "UTO",
            "birth_date": "7408122", "sex": "F", "expiry_date": "1204159",
        }

    def test_local_checksum_failure_does_not_erase_other_fields(self):
        self.reading["number_checked"] = "L898902C37"
        fields = engine._validated(self.reading, 2)
        self.assertIsNone(fields["passport_number"])
        self.assertEqual(fields["birth_date"], "740812")
        self.assertEqual(fields["surname"], "ERIKSSON")

    def test_dates_require_check_digit_and_calendar_validity(self):
        self.assertIsNone(engine._date("7408123"))
        self.assertIsNone(engine._date("9902314"))  # February 31 with a matching digit
        self.assertIsNone(engine._date("7408<<2"))
        self.assertEqual(engine._date("0002299"), "000229")

    def test_check_digit_is_mandatory_and_no_ocr_character_is_repaired(self):
        self.assertTrue(engine._checked("L898902C3", "6"))
        self.assertFalse(engine._checked("L8989O2C3", "6"))
        self.assertFalse(engine._checked("L898902C3", "<"))
        self.assertFalse(engine._checked("L898902C3", ""))

    def test_padded_number_uses_its_printed_check_digit(self):
        del self.reading["number_checked"]
        self.reading.update(number="12345", number_digit="9")
        self.assertEqual(engine._validated(self.reading, 2)["passport_number"], "12345")

    def test_other_document_marker_or_unconfirmed_single_row_is_rejected(self):
        self.reading["marker"] = "V"
        self.assertFalse(any(engine._validated(self.reading, 2).values()))
        self.reading["birth_date"] = None
        self.assertFalse(any(engine._validated(self.reading, 1).values()))

    def test_unspecified_sex_remains_null(self):
        self.reading["sex"] = "<"
        self.assertIsNone(engine._validated(self.reading, 2)["sex"])

    def test_possible_name_truncation_omits_both_name_fields(self):
        upper = engine.Row(0, 14, 10, 20)
        lower = engine.Row(30, 44, 10, 20)
        with patch.object(engine, "_fillers", side_effect=[{1, 9, 10}, set()]):
            pieces = engine._pieces([upper, lower], None)
        self.assertFalse({"given_names", "surname"} & {piece.field for piece in pieces})

    def test_disagreement_between_image_views_rejects_only_disputed_field(self):
        first = engine._validated(self.reading, 2)
        second = {**first, "given_names": "ANNA MARIE"}
        with patch.object(engine, "_binary", return_value="tesseract"):
            with patch.object(engine, "_read", side_effect=[first, second]):
                fields = engine.extract(Image.new("L", (300, 200)))
        self.assertIsNone(fields["given_names"])
        self.assertEqual(fields["surname"], "ERIKSSON")
