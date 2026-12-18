"""Re-export imported exams from their Markdown and extracted assets alone."""
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest

from tests.support import PNG, run_cli


class ImportTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        self.source = self.directory / "source.md"

    def cli(self, *args):
        result = run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def rebuild(self, original, imported):
        rebuilt = imported.with_suffix(".rebuilt.zip")
        self.cli("export", imported, "-o", rebuilt)
        self.cli("compare", original, rebuilt)
        report = json.loads(self.cli("check", imported))
        self.assertEqual(report["status"], "match")
        return Decimal(report["computed_total"])

    def test_controls_keys_scores_and_default_output(self):
        self.source.write_text("""---
title: "Övning: del 2"
lang: sv-SE
---
# Start

## Rules {#rules .document}

Read the rules before continuing.

## Confirm {#confirm .acknowledgement}

[I have **read** the rules.]{.confirm}

Continue to the questions.

# Questions

## Mean {#mean .numeric points="1.25" answer="4" tolerance="0.05" width="8"}

The mean is {{answer}} kg.

## Name {#name .text-entry points="2" answers="OLS|ordinary least squares" case-sensitive="true" width="30"}

Name the estimator. {{answer}}

## Statement {#statement .true-false points="1" answer="false"}

A square has five sides.

{{answer}}

Consider a unit square.

## Choose one {#one .multiple-choice points="2"}

- [ ] *None*
- [x] $x+1$

This hint follows the choices.

## Exact selection {#exact .multiple-response points="3"}

- [x] A
- [ ] B
- [x] C

## Partial credit {#partial .multiple-response points="4" scoring="per-true" wrong="-0.5" max-selections="2"}

- [x] A
- [ ] B
- [x] C

## Explain {#short .short-text points="2" lines="6"}

Explain.

{{answer}}

Include units.

## Discuss {#long .essay points="5" lines="20"}

Discuss the result.

## Implement {#code .code points="3"}

Write a Python function.
""", encoding="utf-8")
        for archive, output in (("export.qti.zip", "export.md"), ("plain.zip", "plain.md")):
            with self.subTest(archive=archive):
                original = self.directory / archive
                self.cli("export", self.source, "-o", original)
                self.cli("import", original)
                imported = self.directory / output
                markdown = imported.read_text(encoding="utf-8")
                for setting in ('answer-min="3.95"', 'answer-max="4.05"', 'input-width="8"',
                                'input-width="30"', 'input-height="6"', 'input-height="20"'):
                    self.assertIn(setting, markdown)
                self.assertEqual(self.rebuild(original, imported), Decimal("23.25"))

    def test_prompt_formatting_pictures_and_resources(self):
        figure = self.directory / "plot.png"
        sheet = self.directory / "sheet.pdf"
        figure.write_bytes(PNG)
        sheet.write_bytes(b"Example attachment")
        self.source.write_text(r"""---
title: Resources
resources:
  - title: Formula sheet
    file: sheet.pdf
  - title: Calculator
    url: https://example.com/tools
    match: match_all_after
    rootUrl: https://example.com/
---
# Data

## Background {#intro .document}

![Graph](plot.png){.main}

Read **all** the data.\
Use the *table* below.

| Name | Formula |
| --- | --- |
| `area` | $\pi r^2$ |

3. Read the diagram.
4. Calculate the area.

&nbsp;

![Graph again](plot.png){width=120px height=60px}

## Value {#value .numeric points="1" answer="4"}

- Use the raw data.
- Round to integers.

Answer: {{answer}}
""", encoding="utf-8")
        original = self.directory / "original.zip"
        self.cli("export", self.source, "-o", original)
        figure.unlink()
        sheet.unlink()
        imported = self.directory / "new folder" / "editable.md"
        self.cli("import", original, "-o", imported)
        self.assertEqual(self.rebuild(original, imported), 1)
