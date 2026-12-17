"""Check that a variable table stays a table in the exported background page."""
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from tentadown.exporter import export_exam
from tentadown.markdown import q


class TableTest(unittest.TestCase):
    def test_background_variable_table(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "exam.md"
            source.write_text("""---
title: Exam
---
# Problem 1

## Background {#background .document}

The data are in long format.

| Variable | Description |
| --- | --- |
| `hours` | Hours per week |
| `cost` | Monthly cost |

Read the values in the table.
""", encoding="utf-8")
            output = source.with_suffix(".zip")
            export_exam(source, output)
            with ZipFile(output) as package:
                name, = [name for name in package.namelist() if name.startswith("item_")]
                item = ET.fromstring(package.read(name))
        prompt = item.find(q("itemBody")).find(q("div"))
        before, top_gap, table, bottom_gap, after = list(prompt)[1:]
        self.assertEqual(before.text, "The data are in long format.")
        self.assertEqual(after.text, "Read the values in the table.")
        for spacer in (top_gap, bottom_gap):
            self.assertEqual((spacer.tag, spacer.text), (q("p"), "\u00a0"))
        self.assertEqual(table.tag, q("table"))
        headings = table.find(q("thead")).find(q("tr")).findall(q("th"))
        gap = "\u00a0" * 5
        self.assertEqual([cell.text for cell in headings], ["Variable" + gap, "Description"])
        rows = table.find(q("tbody")).findall(q("tr"))
        values = [(row[0].find(q("code")).text, row[1].text) for row in rows]
        self.assertEqual(values, [("hours", "Hours per week"), ("cost", "Monthly cost")])
        for row in rows:
            self.assertEqual(row[0].find(q("code")).tail, gap)


if __name__ == "__main__":
    unittest.main()
