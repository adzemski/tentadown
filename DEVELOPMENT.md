# Tentadown development notes

See the [README](README.md) for the Markdown format and the commands exam authors use. Follow the [setup instructions](README.md#one-time-setup) and run the checks from the repository root.

## Question type coverage

### Implemented

Tentadown supports these ten Markdown types for QTI 2.2 import and export. The [city tour exam](examples/city-tour.md) uses all ten. See the [Markdown reference](README.md#question-types-at-a-glance) for supported settings and [What has been checked](#what-has-been-checked) for verification in GU DISA.

| Inspera type | Tentadown Markdown | Grading |
| --- | --- | --- |
| Numeric Entry | `.numeric` | Automatic |
| Text Entry | `.text-entry` | Automatic |
| True/False | `.true-false` | Automatic |
| Multiple Choice | `.multiple-choice` | Automatic |
| Multiple Response | `.multiple-response` | Automatic |
| Text Area | `.short-text` | Manual |
| Essay | `.essay` | Manual |
| Programming | `.code` | Manual |
| Document | `.document` | Ungraded |
| Form with one Yes/No acknowledgement | `.acknowledgement` | Ungraded |

### Not implemented

These Inspera question types and variants have no Tentadown equivalent. Availability in Inspera varies by institution.

| Grading | Inspera types |
| --- | --- |
| [Automatic](https://support.inspera.com/hc/en-us/sections/4564122809245-Automatically-marked-question-types) | Code Compiler, Composite, Drag and Drop, Graphic Gap Match, Graphic Text Entry, Hotspot, Inline Choice, Inline Gap Match, Matching/Pairing, Math Entry, Numerical Simulation, Symbolic Math |
| [Manual](https://support.inspera.com/hc/en-us/sections/360002638672-Manually-marked-question-types) | Audio Record, Drawing, Math Working, Oral / Sketch, Upload Assignment |
| [Automatic or manual](https://support.inspera.com/hc/en-us/articles/39549337665053-Microsoft-Excel-Manually-marked) | Microsoft Excel |
| [Ungraded](https://support.inspera.com/hc/en-us/articles/360024300372-Form) | Forms with multiple fields or response types beyond a single Yes/No acknowledgement |

## What has been checked

| Feature | Local evidence | Import in GU DISA |
| --- | --- | --- |
| Multiple Choice and Multiple Response | Tests cover answer keys, exact grading, partial credit, deductions and selection limits. | The instructor confirmed all three [choice questions](#choice-questions) passed. |
| Numeric answers, manually graded questions, documents and acknowledgements | A full exam exported by Tentadown matched the original QTI package. The tests cover numeric tolerances and section totals. | No preview result recorded here. |
| Graded True/False | Local tests check both answer keys, points and field placement. | Native question type and marks still need confirmation. |
| Text Entry | Scoring was compared with a native two-answer export. Local tests cover accepted answers, case and spacing. | No preview result recorded here. |
| Import from QTI | Synthetic question sets cover all ten item types, rich prompts, scoring and resources. Three native Swedish–English exports passed import, re-export and comparison. | No preview result recorded for the rebuilt sets. |
| [Multiple languages](README.md#multiple-languages) | Native exports include translated Multiple Choice and Text Entry, an English-only numeric field and a Swedish-only essay. Synthetic tests cover three languages and all ten types. | Check language switching and marks in Preview. |
| Tables and author-only notes | Tests check table structure and spacing, omission of notes and rejection of unclosed fences. | No preview result recorded here. |

The tests inspect generated files and evaluate scoring rules locally. Record results from Inspera separately, including which question set and settings were used.

## Project layout

- [`src/tentadown/`](src/tentadown/) contains the converter, QTI comparison code and scoring templates. The [command-line interface](src/tentadown/cli.py) handles arguments, output and exit codes. The installed `tentadown` command and `python -m tentadown` share that entry point.
- [`tests/`](tests/) contains the test suite. [`support.py`](tests/support.py) provides shared test data, the CLI runner and a small QTI scoring evaluator. Tests generate inputs in temporary folders.
- The root script `export_exam.py` maps to `tentadown export`, `compare_exam.py` to `tentadown compare`, and `exam_points.py` to `tentadown questions` and `tentadown check`. The scripts also work directly from a source checkout with Python 3.9+.

## Python environment and dependencies

[`.python-version`](.python-version) selects Python 3.12. [`pyproject.toml`](pyproject.toml) tells uv to use its managed Python even when a Conda environment is active. The converter uses only the standard library. Pandoc 3 is an external executable on `PATH` for the Markdown commands. ZIP comparison works without it.

Use `uv add PACKAGE` for future runtime dependencies or `uv add --dev PACKAGE` for development tools. Review and commit both `pyproject.toml` and [`uv.lock`](uv.lock) after changing dependencies. Keep `.venv/`, local exams and build products out of version control.

By default, uv creates `.venv/` on the first run. For a checkout in a synced folder, use `uv run --isolated` or set [`UV_PROJECT_ENVIRONMENT`](https://docs.astral.sh/uv/concepts/projects/config/#project-environment-path) to a dedicated local directory for this project only. Never point it at a shared Conda environment.

## Test and build

Run these commands from the project root. `--locked` makes uv report a stale lockfile instead of updating it.

```sh
uv run --locked tentadown doctor
uv run --locked python -m unittest discover
uv build
```

The [uv build backend](https://docs.astral.sh/uv/concepts/build-backend/) writes a wheel and source archive to `dist/`. The wheel includes the XML scoring templates, exam starter templates and authoring skill. The source archive also includes the version pin, lockfile, development notes, tests and compatibility scripts. Use synthetic inputs for testing and keep course materials outside the package.

`tentadown guide` reads the Markdown and validation sections of the README. A checkout uses the local file and an installed wheel uses the copy in the package description. When renaming headings or moving shared grading rules, check the topic selections in `guide.py`. Test the built wheel outside the checkout with `tentadown guide`, `tentadown guide numeric` and both variants of `tentadown init`. For installer tests, use a temporary home directory so the test cannot change your personal skills.

### Check the folder picker

On Windows, macOS and Linux, `tentadown cd` and the custom folder option in `tentadown install-skill` share `tkinter.filedialog.askdirectory`. The automated tests simulate the dialog, so check the window on each desktop when changing the picker.

1. Run `uv run --locked tentadown cd` in PowerShell on Windows or a terminal on macOS or Linux. The picker should open in front of the terminal with focus.
2. Drag the picker by its title bar before clicking anything else. It should stay open.
3. Choose a folder with spaces and an apostrophe in its name. Paste the printed command, press **Enter** and run `pwd` to verify the path.
4. Run the picker again and click **Cancel**. Check that Tentadown prints no command and the working folder stays the same.
5. With a temporary home directory, run `uv run --locked tentadown install-skill`. Choose the custom folder option and select an empty test folder. Check that the installer creates `tentadown/SKILL.md` inside it.

### Compare with a native export

For an independent check, export a question set from Inspera and import it into a fresh Markdown file. Keep them outside version control. To check a deliberate title change, supply the title from the Markdown file in `--expected-title`. Otherwise omit that option.

```sh
uv run tentadown import exams/original.zip -o exams/exam.md
uv run tentadown export exams/exam.md -o exports/exam.qti.zip
uv run tentadown compare exams/original.zip exports/exam.qti.zip
```

A previous comparison matched five sections, 23 items, 100 points, 21 equations, 16 picture placements and three exam resources. The source and export remain outside this repository. The checks worth repeating include the following.

- Follow the section membership in the assessment XML, even if an item introduces the next section.
- Check every picture placement after deduplication, including main and inline pictures.
- Compare inline math with the native `<span class="math-tex">\(...\)</span>` format. The exporter also uses that form for display math. Check sizing and alignment against a native display equation.
- Check bundled files and external links, including `match` and `rootUrl` settings.

## Check an import in Inspera

Use **Import QTI → Create new (Skapa ny)**. Check the question type in Author and try responses with **Preview → Check answer**. If the results differ, create a small native question set with the affected settings and [export it as QTI 2.2](https://support.inspera.com/hc/en-us/articles/360034609012-Export-questions-and-question-sets-to-QTI) with **Include Inspera namespaces and content** enabled. Re-exporting the imported set also lets you inspect what Inspera stored.

### Choice questions

The instructor confirmed the three cases below in GU DISA. For a repeat check, use three alternatives A, B and C in source order. Confirm that Author shows Multiple Choice for single selection and Multiple Response for both checkbox policies.

| Settings | Expected marks in Preview |
| --- | --- |
| Single selection, B correct | B earns 2. A, C and a blank each earn 0. Only one selection is possible. |
| Exact selection, A and C correct | A + C earns 4. A alone, all three options and a blank each earn 0. |
| Partial credit, A and C correct, −1 for B, at most two selections | A + C earns 4. A alone earns 2. A + B earns 1. B alone and a blank each earn 0. The third selection is blocked. |

### Question instructions

The [Markdown instruction setting](README.md#question-instructions) maps to the QTI prompt on choice and extended text controls. The native examples confirm the Multiple Choice and Essay mappings. [QTI 2.2](https://www.imsglobal.org/question/qtiv2p2p4/QTIv2p2p4-ASI-InformationModelv1p0/imsqtiv2p2p4_asi_v1p0_InfoModelv1p0.html) defines inline text entries without child elements. For these, documents and acknowledgements, preserve the instruction as a visible `p.tentadown-instruction` after the main illustration. Keep the confirmation statement in its own prompt. Test language overrides, answer placement and marks in Preview.

### Multiple languages

`init` and `import --with-examples` share the Markdown templates and localized text in [starter.json](src/tentadown/templates/starter.json). Keep `init` independent of Pandoc. Check that the samples export when copied out of the author-only fence and that the untouched block has no effect on the exported exam. Test a mixed question set where the first item uses fewer languages than the assessment.

The three local reference sets contained 1, 3 and 5 items worth 1, 12 and 14 points respectively. Keep the ZIPs and their editable imports outside version control. The [bilingual example](examples/bilingual.md) is a separate synthetic exam.

- Preserve the assessment language order and each item's own default and supported languages. The order can differ between items. A document carries these on its wrapper.
- [`qti_body.py`](src/tentadown/qti_body.py) separates and combines language blocks. Native translated paragraphs precede the default text and use `lang` and `display: none`. Inline fields repeat with a shared response ID. Choice questions have one control with translated prompt and option labels in `inspera:label-lang-*` attributes.
- The native single-choice example maps one option to full credit. The numeric example has an empty hint map and stores the per-field weight directly under `defaultValue`. Both leave `SCORE_ALL_CORRECT` empty and supply a score cap. Import verifies the complete scoring tree before saving.
- Preview both languages, then switch after entering an answer. Confirm the selected alternative or text survives, each accepted text answer works and the total counts each question once. Bilingual numeric fields, manual controls, binary labels, documents and multiple response still need independent native examples.

### Graded True/False

Use two items with different point values and opposite answer keys. Check that the correct answer earns each item's maximum, wrong and blank answers earn zero, and Author identifies both items as True/False.

The exporter uses the `true_false` interaction variant from the GU export with explicit QTI scoring. The reference shows this variant inside an ungraded form. A standalone native graded export would help resolve any differences in classification or marks. See [Inspera True/False](https://support.inspera.com/hc/en-us/articles/360024580551-True-False) and [QTI scoring](https://support.inspera.com/hc/en-us/articles/360034609152-IMS-QTI-support).

### Text Entry

The native two-answer export used during development puts the first answer in `correctResponse` and checks every accepted answer in the scoring and feedback rules. The exporter follows that structure. The native example ignores spaces. The importer represents this with `ignore-spaces="true"`. By default, spaces count in student responses.

For the [speed units example](README.md#automatically-graded-text-entry), try `Kilometres per hour` and `kilometers per hour` separately. Each should earn 2 points. A blank field, `km/h` and `kilometres  per hour` with two spaces should earn zero.

### Full exam

- Check the acknowledgement, a formula and the exam-wide resources.
- For a numeric range, try both inclusive endpoints, an outside value and a blank.
- Check main and inline pictures in the same item, a code editor and a hint after an answer field.

## Implementation and acceptance criteria

- [markdown.py](src/tentadown/markdown.py) strips author-only fences before Pandoc parses the file. Preserve section and item order, response positions and picture placement when walking the syntax tree. Keep author notes and source checkmarks out of student prompts.
- [points.py](src/tentadown/points.py) and [exporter.py](src/tentadown/exporter.py) share the maximum-point rules. Keep decimal precision and reject a declared mismatch during export. The points commands must work without local assets.
- [qti_items.py](src/tentadown/qti_items.py) and the [scoring templates](src/tentadown/templates/) define the controls, declarations and response processing. Reject unsupported types or attributes, inverted ranges, invalid markers, invalid keys and scoring rules that make full marks impossible. Include the item ID in diagnostics when available.
- [exporter.py](src/tentadown/exporter.py) creates local identifiers from the exam title and stable item IDs. Reject missing or duplicate item IDs and missing assets. Preserve reproducible output for identical inputs, including the manifest and deduplicated media. Return section, item and point totals for the CLI to display.
- [importer.py](src/tentadown/importer.py) follows the test references in order. [import_items.py](src/tentadown/import_items.py) recovers keys and grading settings. [import_prompt.py](src/tentadown/import_prompt.py) renders prompts and removes spacing that the exporter restores. Verify the Markdown against the input package with only its referenced assets available before creating any output files.
- [compare.py](src/tentadown/compare.py) checks the generated manifest, dependencies, item references and assets. Preserve the order of paragraphs, visible spacers and hard breaks. Allow new identifiers and shared media while checking response settings, scoring and feedback.

## Deferred features

- **Grader notes and rubrics.** The exporter rejects `.marking` blocks. Collect a native rubric export before designing a grader-only mapping. Existing `author-only` content stays in the source.
