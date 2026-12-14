import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from benchmarks.fullpage import (MRZ_FIELDS, field_scores, page_summary, read_json, run_pages,
                                 schema_diagnostic, visible_form, VISUAL_KEYS)
from scripts.build_fullpage_notebook import build, DEST


class FullPageTest(unittest.TestCase):
    def setUp(self):
        self.expected = dict(zip(MRZ_FIELDS, ["TEST", "EXAMPLE", "Z0123", "UTO", "990101", "F", "300101"]))
        self.cases = [dict(page=object(), expected=self.expected, key="A", pixels=view, view=view)
                      for view in ("template", "photo")]

    def test_fields(self):
        got = dict(self.expected, given_names=" test ", surname=None, passport_number="ZO123",
                   expiry_date="2030-01-01")
        scores = field_scores(json.dumps(got), self.expected)
        self.assertEqual(scores["surname"], "empty")
        self.assertEqual(scores["passport_number"], "wrong")
        self.assertEqual(list(scores.values()).count("correct"), 5)
        self.assertEqual(read_json("```json\n" + json.dumps(got) + "\n```"), got)
        for bad in ("{}", "text", "null", '{"sex":"M",'+json.dumps(got)[1:],
                    json.dumps(dict(got, sex=42)),json.dumps(dict(got, extra="1"))):
            self.assertIsNone(read_json(bad))

    def test_resumption_and_denominators(self):
        reader = Mock(side_effect=[json.dumps(self.expected), RuntimeError("stop")])
        files = {}
        tmp = Path("example")
        with patch.object(Path, "mkdir"), \
             patch.object(Path, "exists", lambda p: p in files), \
             patch.object(Path, "write_text", lambda p, data, **kw: files.update({p:data})), \
             patch.object(Path, "read_text", lambda p, **kw: files[p]), \
             patch.object(Path, "replace", lambda p, dest: files.update({dest:files.pop(p)})):
            with self.assertRaises(RuntimeError):
                run_pages(self.cases, "A", tmp, reader, ["1"])
            reader = Mock(return_value="invalid")
            run = run_pages(self.cases, "A", tmp, reader, ["1"])
            reader.assert_called_once_with(self.cases[1]["page"])
            rows, fields = page_summary({"A":run})
            self.assertEqual(len(fields),14)
            self.assertEqual(rows[0]["all_seven"],1)
            self.assertEqual(rows[1]["invalid"],7)
            self.assertEqual(rows[1]["empty"],0)
            self.assertEqual(rows[1]["correct_pct"],0)
            with self.assertRaises(ValueError):
                run_pages(self.cases, "A", tmp, reader, ["2"])
            self.cases[1]["pixels"]="other"
            with self.assertRaises(ValueError):
                run_pages(self.cases, "A", tmp, reader, ["1"])
            different = run_pages(self.cases, "B", tmp, reader, ["1"])
            other = json.loads((Path(tmp)/"A.json").read_text(encoding="utf8"))
            with self.assertRaises(ValueError):
                page_summary({"A":other,"B":different})

    def test_schema_diagnostic_does_not_change_primary_score(self):
        raw=json.dumps(dict(self.expected, another="extra", sex=None))
        self.assertEqual(schema_diagnostic(raw,self.expected),6)
        self.assertEqual(schema_diagnostic(json.dumps(self.expected),self.expected),0)
        self.assertEqual(set(field_scores(raw,self.expected).values()),{"invalid"})

    def test_date_forms_and_visual_labels(self):
        self.assertEqual(set(VISUAL_KEYS),set(MRZ_FIELDS))
        self.assertEqual(visible_form(" V / M "), "V/M")
        self.assertNotEqual(visible_form(" V / M "), "M")
        raw=json.dumps(dict(self.expected, birth_date="01.01.1999"))
        self.assertEqual(field_scores(raw,self.expected)["birth_date"],"wrong")
        self.assertEqual(schema_diagnostic(raw,self.expected),0)

    def test_standalone_notebook(self):
        notebook=build()
        self.assertEqual(notebook,json.loads(DEST.read_text(encoding="utf8")))
        scope={}
        for c in notebook["cells"]:
            if c["metadata"].get("cellView")=="form":
                exec("".join(c["source"]),scope)
        self.assertEqual(len(scope["PAGE_MODELS"]),3)
        self.assertEqual(scope["read_json"](json.dumps(self.expected)),self.expected)
