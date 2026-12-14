"""Offline invariants for the MIDV experiment. No model weights or original photos needed."""

import io
import json
import tarfile
import unittest
from collections import Counter
from copy import deepcopy
from unittest.mock import Mock, mock_open, patch

from PIL import Image

from benchmarks.midv_data import (PASSPORTS, midv_annotations, midv_archive, midv_image,
                                  midv_lines, midv_reference, midv_split, photo_condition, prepare_midv)
from benchmarks.midv_run import export_midv, read_cases


REFERENCE = ("P<FINVIRTANEN<<MARIA<OLIVIA".ljust(44, "<"), "XP82716024FIN7112214F1108213211271<426U<<<04")


def archive_of(files):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        for name, data in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    stream.seek(0)
    return tarfile.open(fileobj=stream, mode="r:")


def example_case():
    record = {"regions": [
        {"shape_attributes": {"x": 1, "y": 1 + i * 8, "width": 44, "height": 4},
         "region_attributes": {"field_name": f"mrz_line{i}", "value": text}}
        for i, text in enumerate(REFERENCE)
    ]}
    image = Image.new("RGB", (46, 14), "white")
    image.paste("black", (0, 8, 46, 14))
    return {"key": "fixture/00", "view": "template", "condition": "clean",
            "reference": midv_reference(record), "lines": midv_lines(image, record)}


class MidvDataTests(unittest.TestCase):
    def test_partitions_keep_captures_together_and_exclude_bad_references(self):
        keys = {f"{country}/{i:02}" for country in PASSPORTS for i in range(100)}
        splits = midv_split(keys)
        self.assertEqual({k: len(v) for k, v in splits.items()}, {"pilot": 20, "validation": 80, "test": 298})
        assigned = [key for group in splits.values() for key in group]
        self.assertEqual(len(assigned), len(set(assigned)))
        self.assertEqual(keys - set(assigned), {"aze_passport/53", "lva_passport/92"})
        self.assertEqual(Counter(k.split("/")[0] for k in splits["pilot"]), dict.fromkeys(PASSPORTS, 5))
        self.assertEqual(Counter(photo_condition(k.split("/")[1]) for k in splits["pilot"]),
                         dict.fromkeys(("perspective", "outdoors", "table", "glare", "low_light"), 4))
        with self.assertRaisesRegex(ValueError, "srb_passport/04"):
            midv_split(keys - {"srb_passport/04"})

    def test_photo_conditions_follow_still_photo_numbering(self):
        ranges = [(0, 19, "perspective"), (20, 29, "text"), (30, 39, "keyboard"),
                  (40, 49, "outdoors"), (50, 59, "table"), (60, 69, "glare"),
                  (70, 89, "low_light"), (90, 99, "cloth")]
        for first, last, condition in ranges:
            for i in (first, last):
                self.assertEqual(photo_condition(f"{i:02}"), condition)

    def test_annotations_use_document_group_and_filename_not_json_key(self):
        data = {"opaque": {"filename": "00.jpg", "regions": []}}
        files = {"annotations/aze_passport.json": json.dumps(data).encode(),
                 "annotations/lva_passport.json": json.dumps({"_via_img_metadata": data}).encode()}
        with archive_of(files) as archive:
            self.assertEqual(set(midv_annotations(archive)), {"aze_passport/00", "lva_passport/00"})
        data["other"] = data["opaque"]
        with archive_of({"annotations/aze_passport.json": json.dumps(data).encode()}) as archive:
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                midv_annotations(archive)

    def test_jpeg_is_oriented_before_applying_annotations(self):
        jpg = io.BytesIO()
        exif = Image.Exif()
        exif[274] = 6
        Image.new("L", (24, 16)).save(jpg, "JPEG", exif=exif)
        with archive_of({"images/aze_passport/00.jpg": jpg.getvalue()}) as archive:
            page = midv_image(archive, "aze_passport/00")
        self.assertEqual((page.mode, page.size), ("RGB", (16, 24)))

    def test_pilot_photo_is_oriented_before_rectification(self):
        key = "aze_passport/00"
        exif = Image.Exif()
        exif[274] = 6
        jpg = io.BytesIO()
        Image.new("RGB", (14, 46)).save(jpg, "JPEG", exif=exif)
        template = Image.new("RGB", (46, 14))
        with (patch("benchmarks.midv_data.midv_archive", return_value="templates.tar"),
              patch("tarfile.open"), patch("pathlib.Path.exists", return_value=False),
              patch("benchmarks.midv_data.midv_annotations", return_value={key: {}}),
              patch("benchmarks.midv_data.midv_split", return_value={"pilot": [key]}),
              patch("benchmarks.midv_data.midv_photo_subset", return_value=({key: {}}, {key: jpg.getvalue()})),
              patch("benchmarks.midv_data.midv_image", return_value=template),
              patch("benchmarks.midv_data.midv_reference", return_value=REFERENCE),
              patch("benchmarks.midv_data.midv_lines", return_value=example_case()["lines"]),
              patch("benchmarks.midv_data.rectify_midv", return_value=template) as rectify):
            cases = prepare_midv("cache", photos=True)
        self.assertEqual(rectify.call_args.args[0].size, (46, 14))
        self.assertEqual([(c["key"], c["view"]) for c in cases], [(key, "template"), (key, "photo")])

    def test_bad_cached_archive_fails_without_network(self):
        with (patch("urllib.request.urlopen") as request,
              patch("pathlib.Path.mkdir"), patch("pathlib.Path.exists", return_value=True),
              patch("pathlib.Path.open", mock_open(read_data=b"broken")),
              patch("pathlib.Path.stat", return_value=Mock(st_size=6))):
            with self.assertRaisesRegex(ValueError, "Archive verification failed"):
                midv_archive("cache", "templates")
            request.assert_not_called()

    def test_reader_only_sees_ordered_pixels_and_warmup_does_not_count(self):
        case = example_case()
        calls = []

        def reader(lines):
            self.assertEqual([line.getpixel((0, 0)) for line in lines], [(255, 255, 255), (0, 0, 0)])
            self.assertTrue(all(line.size == (46, 6) and not line.info for line in lines))
            calls.append(lines)
            return "", ""

        rows = read_cases(reader, [case])
        self.assertEqual((len(calls), len(rows), rows[0]["edits"]), (2, 1, 88))
        with self.assertRaises(ValueError):
            read_cases(reader, [])
        for malformed in (("only one",), "AB", (None, "")):
            with self.assertRaises(ValueError):
                read_cases(Mock(return_value=malformed), [case])
        with self.assertRaisesRegex(RuntimeError, "reader failed"):
            read_cases(Mock(side_effect=RuntimeError("reader failed")), [case])

    def test_comparison_requires_same_split_pixels_and_expected_fields(self):
        rows = read_cases(lambda lines: ("", ""), [example_case()])
        first = {"model": "A", "split": "pilot", "rows": rows}
        second = dict(first, model="B")
        target = "result.csv"
        with patch("pathlib.Path.open", mock_open()) as write:
            self.assertEqual(len(export_midv({"A": first, "B": second}, target)), 2)
            write.assert_called_once()
            write.reset_mock()
            mismatches = [dict(second, split="test"), dict(second, rows=rows * 2),
                          dict(second, model="C"), dict(second, rows=[])]
            for key, value in (("pixels_sha256", ["different", "pixels"]), ("key", "fixture/01"),
                               ("reference_sha256", "different"), ("view", "unexpected"),
                               ("expected", dict(rows[0]["expected"], sex="M"))):
                variant = deepcopy(second)
                variant["rows"][0][key] = value
                mismatches.append(variant)
            for variant in mismatches:
                with self.assertRaises(ValueError):
                    export_midv({"A": first, "B": variant}, target)
            write.assert_not_called()
