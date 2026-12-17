# Inspera development notes

See the [README](README.md) for the Markdown format and the commands exam authors use. Run the checks below from the repository root with Python 3.9+ and Pandoc 3.

## What has been checked

| Feature | Local evidence | Import in GU DISA |
| --- | --- | --- |
| Multiple Choice and Multiple Response | Tests cover answer keys, exact grading, partial credit, deductions and selection limits. | The instructor confirmed all three [choice questions](#choice-questions) passed. |
| Numeric answers, manually graded questions, documents and acknowledgements | A full exam rebuild matched its original QTI export. The tests cover numeric tolerances and section totals. | No preview result recorded here. |
| Graded True/False | Local tests check both answer keys, points and field placement. | Native question type and marks still need confirmation. |
| Text Entry | Scoring was compared with a native two-answer export. Local tests cover accepted answers, case and spacing. | No preview result recorded here. |
| Tables and author-only notes | Tests check table structure and spacing, omission of notes and rejection of unclosed fences. | No preview result recorded here. |

The tests inspect generated files and evaluate scoring rules locally. Record results from Inspera separately, including which question set and settings were used.

## Run the local tests

```sh
python3 -m unittest discover
```

The suite uses synthetic inputs and creates temporary files as needed. It runs without a course repository or Inspera account.

### Compare with a native export

For an independent check, use a question set you have exported from Inspera and its Markdown counterpart. Keep them outside version control. To check a deliberate title change, supply the title from the Markdown file in `--expected-title`. Otherwise omit that option.

```sh
python3 build_exam.py exams/exam.md -o build/exam.qti.zip
python3 compare_exam.py exams/original.zip build/exam.qti.zip
```

A previous comparison matched five sections, 23 items, 100 points, 21 equations, 16 picture placements and three exam resources. The source and export remain outside this repository. The checks worth repeating include the following.

- Follow the section membership in the assessment XML, even if an item introduces the next section.
- Check every picture placement after deduplication, including main and inline pictures.
- Compare inline math with the native `<span class="math-tex">\(...\)</span>` format. The builder also uses that form for display math. Check sizing and alignment against a native display equation.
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

### Graded True/False

Use two items with different point values and opposite answer keys. Check that the correct answer earns each item's maximum, wrong and blank answers earn zero, and Author identifies both items as True/False.

The builder uses the `true_false` interaction variant from the GU export with explicit QTI scoring. The reference shows this variant inside an ungraded form. A standalone native graded export would help resolve any differences in classification or marks. See [Inspera True/False](https://support.inspera.com/hc/en-us/articles/360024580551-True-False) and [QTI scoring](https://support.inspera.com/hc/en-us/articles/360034609152-IMS-QTI-support).

### Text Entry

The native two-answer export used during development puts the first answer in `correctResponse` and checks every accepted answer in the scoring and feedback rules. The builder follows that structure. The native example ignores spaces, while the Markdown format preserves them in student responses.

For the [estimator example](README.md#automatically-graded-text-entry), try `ols` and `ordinary least squares` separately. Each should earn 2 points. A blank field, `least squares` and `ordinary  least squares` with two spaces should earn zero.

### Full exam

- Check the acknowledgement, a formula and the exam-wide resources.
- For a numeric range, try both inclusive endpoints, an outside value and a blank.
- Check main and inline pictures in the same item, a code editor and a hint after an answer field.

## Implementation and acceptance criteria

- [markdown_exam.py](markdown_exam.py) strips author-only fences before Pandoc parses the file. Preserve section and item order, response positions and picture placement when walking the syntax tree. Keep author notes and source checkmarks out of student prompts.
- [exam_points.py](exam_points.py) and [build_exam.py](build_exam.py) share the maximum-point rules. Keep decimal precision and reject a declared mismatch at build time. The points commands must work without local assets.
- [qti_items.py](qti_items.py) and the [scoring templates](templates/) define the controls, declarations and response processing. Reject unsupported types or attributes, inverted ranges, invalid markers, invalid keys and scoring rules that make full marks impossible. Include the item ID in diagnostics when available.
- [build_exam.py](build_exam.py) creates local identifiers from the exam title and stable item IDs. Reject missing or duplicate item IDs and missing assets. Preserve reproducible output for identical inputs, including the manifest and deduplicated media. Report section, item and point totals.
- [compare_exam.py](compare_exam.py) checks the generated manifest, dependencies, item references and assets. Preserve the order of paragraphs, visible spacers and hard breaks. Allow new identifiers and shared media while checking response settings, scoring and feedback.

## Deferred features

- **Grader notes and rubrics.** The builder rejects `.marking` blocks. Collect a native rubric export before designing a grader-only mapping. Existing `author-only` content stays in the source.
- **Multilingual questions.** The reference exam and True/False example use English. The builder writes one `lang` per exam. A future format could share an item ID, interaction structure and maximum score across translations while varying the prompt and answer alternatives. Count the item once in points reports. See [Inspera’s translation guide](https://support.inspera.com/hc/en-us/articles/360039391491-How-to-translate-a-Question-set).
