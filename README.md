# Tentadown

Tentadown converts between editable **Markdown** and **Inspera QTI 2.2 ZIPs**. Start from an existing Inspera (DISA) question set or write a new exam. You can check the points and compare a new export with the original question set. All commands run locally.

[Setup](#one-time-setup) · [Import from QTI](#import-from-qti) · [Export for Inspera](#export-for-inspera) · [Write an exam](#write-your-own-exam) · [Question types](#item-types) · [Formatting and resources](#formatting-and-resources) · [Points](#read-the-points-reports) · [Compare ZIPs](#compare-two-question-sets)

## One-time setup

Install **uv** and **Pandoc 3**. [uv](https://docs.astral.sh/uv/guides/projects/) sets up a separate Python 3.12 environment for this tool. You can start without Python installed or leave an existing Miniconda setup in place. Pandoc reads the Markdown files.

On **Windows**, open PowerShell and run these commands.

```powershell
winget install --id astral-sh.uv -e
winget install --id JohnMacFarlane.Pandoc -e
```

On **macOS** with Homebrew, open Terminal and run this command.

```sh
brew install uv pandoc
```

Without Homebrew or WinGet, use the [standalone uv installer](https://docs.astral.sh/uv/getting-started/installation/#standalone-installer) and the [Pandoc installer](https://pandoc.org/installing.html) for your system.

### Check the installation

Open a new terminal in the folder containing `pyproject.toml` and `uv.lock`. Keep the whole project together, including the hidden [`.python-version`](.python-version) file.

If the tool folder syncs through **Dropbox or OneDrive**, use `uv run --isolated` instead of `uv run` throughout this guide. This keeps the temporary Python environment outside the synced folder.

Run the installation check while online the first time.

```sh
uv run tentadown doctor
```

You should see the Python and Pandoc versions followed by **Tentadown is ready.** You can then work offline. Run `uv run tentadown --help` to see all commands.

If your network blocks Python downloads, you can use an existing Python 3.12 installation by adding `--no-managed-python` after `uv run` in each command.

## Import from QTI

In Inspera, export a **question set** as **QTI 2.2** with **Include Inspera namespaces and content** enabled. Save the ZIP intact. From the Tentadown folder, run the following command.

```sh
uv run tentadown import "exams/original.zip" -o "exams/editable.md"
```

Open `exams/editable.md` to edit the questions, answers and marks. Keep the adjacent `editable-assets/` folder with the Markdown file if the exam has pictures or attachments. External links stay as links. Keep these files private because the Markdown includes the answer key.

Without `-o`, both `original.zip` and `original.qti.zip` produce `original.md` beside the ZIP. Import refuses to replace existing Markdown or asset folders. To keep the original ZIP when you [export](#export-for-inspera) after editing, choose a different output path with `-o`.

Tentadown exports the Markdown to a temporary ZIP and [compares it with the original](#compare-two-question-sets) before saving. It accepts a single-language question set with one test part and the [item types](#item-types) and scoring rules described below. An unsupported interaction, a custom scoring rule or a failed comparison stops the import. Standalone question banks and other QTI versions are outside this format.

The imported file uses new question IDs such as `q1` and `q2`. A numeric tolerance becomes inclusive `min` and `max` bounds. Author-only notes are absent from QTI and cannot be recovered.

## Export for Inspera

Run these commands from the same folder on Windows or macOS.

[Write your exam](#write-your-own-exam) in Markdown. The commands below assume you have saved it as `exams/exam.md`. You can use another path, including a file outside this repository. Git ignores the local `exams/` and `exports/` directories and ZIP files. Keep the Markdown and ZIP private because both contain the answer key.

```sh
uv run tentadown questions "exams/exam.md"
uv run tentadown check "exams/exam.md"
uv run tentadown export "exams/exam.md" -o "exports/exam.qti.zip"
```

The first command lists the questions. Look for `"status": "match"` in the [points check](#read-the-points-reports). The `export` command reports the section, item and point totals. Without `-o`, it writes `exam.qti.zip` beside `exam.md`. Each export replaces any file at the output path.

In Inspera, choose **Import QTI → Create new (Skapa ny)** and select `exports/exam.qti.zip`. Use **Preview → Check answer** to check how questions appear and how answers are scored.

## Write your own exam

Use one UTF-8 Markdown file per exam. Write the sections and questions in the order students should see them.

- Start with a YAML block between `---` lines. Give the exam a `title`. Set `total-points` to catch scoring mistakes and `lang` to choose one language for the whole exam. The default is `en-US`.
- Start each section with `#` and each item, including instruction pages, with `##`. Use plain text for titles. Each section needs at least one item.
- In braces after the item title, give a unique, stable ID such as `#mean` and one type such as `.numeric`. Start the ID with a letter and use only English letters, digits, hyphens and underscores.
- Add a positive `points` value to each graded item. Omit it for documents and acknowledgements. Put answer keys in the heading attributes or the checked options. Use the body for the student prompt and keep [author-only notes](#author-only-notes) in a separate fenced block.

The YAML header goes at the top of the file. Replace the title and total with your own values. You can omit the entire `resources` list when you have no [attachments or links](#math-pictures-and-resources).

```yaml
---
title: "Your exam title"
lang: en-US
total-points: 100
resources:
  - title: Formula sheet
    file: formula-sheet.pdf
  - title: Calculator
    url: https://www.desmos.com/scientific
    match: match_all_after
---
```

After the header, add a section heading such as `# Part 1`. Leave a blank line before each item. A numeric question might look like this.

```markdown
## Mean {#mean .numeric points="2" answer="5"}

The mean of 2, 4 and 9 is {{answer}}.
```

## Item types

| Type | What to write | What students see |
| --- | --- | --- |
| `.document` | Instructions or background information | An ungraded page |
| `.acknowledgement` | `[I have read the rules.]{.confirm}` in its own paragraph | A Yes/No question worth zero points. Text can follow it. |
| `.numeric` | One `{{answer}}` and either `answer` or both `min` and `max` | An automatically graded number field |
| `.text-entry` | One `{{answer}}` and either `answer` or `answers` | An automatically graded single-line text field |
| `.true-false` | One statement and `answer="true"` or `answer="false"` | True and False, in that order |
| `.multiple-choice` | A task list with exactly one checked option | Radio buttons for a single selection |
| `.multiple-response` | A task list with one or more checked options | Checkboxes with exact grading or partial credit |
| `.short-text` | A prompt and optionally `lines="10"` | A manually graded plain-text field that starts at three lines by default |
| `.essay` | A prompt and optionally `lines` | A manually graded rich-text editor with a word count and 17 lines by default |
| `.code` | A prompt that names the programming language | A manually graded code editor |

For numeric and text entries, place `{{answer}}` exactly once in the prose. Text after the marker appears after the field. Set `width` to the expected character count if needed. For True/False and manually graded items, the answer field follows the prompt by default. To move it earlier, put `{{answer}}` in a paragraph of its own.

### Numeric answers

Use `answer="5"` for an exact match. To accept a range, choose one of these forms.

- `answer="0.00056" tolerance="0.00002"` allows an absolute difference of up to 0.00002 in either direction.
- `min="0.00054" max="0.00058"` gives the same range. Use explicit bounds when the range is asymmetric.

Both endpoints count. A match earns full points. An incorrect or blank response earns zero.

### Automatically graded text entry

```markdown
## Estimator {#estimator .text-entry points="2" answers="OLS|ordinary least squares"}

Which estimator minimizes the sum of squared residuals? {{answer}}
```

Use `answer="GDP"` for a single word or phrase. Use `answers="OLS|ordinary least squares"` for alternatives, separated by a vertical bar. Each answer must be a distinct single line of 1 to 500 characters. The converter trims spaces around each authored answer. It compares the student's entire response, including its spacing and punctuation. Matching ignores capitalization by default. Add `case-sensitive="true"` when capitalization matters. Add `ignore-spaces="true"` to ignore spaces in both the key and the student's response, as in some native Inspera exports. [Inspera Text Entry documentation](https://support.inspera.com/hc/en-us/articles/360024298132-Text-Entry)

In this example, `ols` and `ordinary least squares` each earn 2 points. A blank field or `least squares` earns zero.

### Graded True/False

```markdown
## Intercept {#intercept .true-false points="2" answer="true"}

In the fitted regression $\hat y = 3 + 2x$, the predicted value at $x = 0$ is 3.
```

Give each independently graded statement its own ID and points. A correct answer earns full points. A wrong or blank answer earns zero.

### Multiple Choice and Multiple Response

Write a single top-level Markdown task list where the choices should appear. Include at least two alternatives. Write the text on the same line as the checkbox and omit `{{answer}}`. Start each correct alternative with `- [x]` and each incorrect alternative with `- [ ]`. The converter preserves source order and leaves every choice initially unselected. The item’s `points` is its maximum under either grading scheme.

```markdown
## Inference {#inference .multiple-response points="4"}

Select all true statements about the reported two-sided t-test.

- [x] At the same degrees of freedom, t-statistics of $-2$ and $2$ give the same two-sided p-value.
- [ ] A p-value is the probability that the null hypothesis is true.
- [x] The test statistic for a zero null is the estimate divided by its standard error.
```

For a **single answer**, use `.multiple-choice` and check exactly one alternative. Selecting it earns the full points. A wrong or blank answer earns zero.

For **multiple answers**, use `.multiple-response`. With the default **exact selection**, the student must select every checked alternative and leave every other alternative unselected to earn the points. A subset, an extra selection, or a blank earns zero.

For **partial credit**, keep the same list and replace its heading with the following line.

```markdown
## Inference {#inference .multiple-response points="4" scoring="per-true" wrong="-1" max-selections="2"}
```

Each correct selection earns an equal share of the points. Here each earns 2 and a wrong selection deducts 1, so choosing the first two alternatives earns 1 point. Set `wrong` to zero (the default) or a negative number. Unselected alternatives contribute zero. The score cannot fall below zero.

Partial credit requires an explicit `max-selections`. Specify `"unlimited"` or an integer from the number of correct alternatives through the total number of alternatives. With unlimited selections and no deduction, selecting everything earns full marks. For exact selection, the limit is optional and defaults to unlimited.

## Formatting and resources

### Paragraph spacing and tables

Separate paragraphs with a blank line in Markdown. Inspera displays a blank line between ordinary prompt paragraphs. A single newline within a Markdown paragraph wraps normally. End a line with a backslash for a hard line break within that paragraph.

A standalone inline picture or a list can follow its introduction directly. To request a visible blank line there or at the end of a prompt, write `&nbsp;` on its own, separated from other blocks by blank lines. In a Markdown list, blank lines between entries give each entry its own paragraph.

Use simple Markdown pipe tables with one header row. Leave out captions, merged cells and footers.

### Author-only notes

Use an `author-only` fence to keep notes or editable output beside a question. For example, paste the contents of the Stata Results window into the fence. It preserves column alignment in a Markdown preview, so you can edit the values and take a screenshot. Link the finished PNG outside the fence if students should see it.

````markdown
```author-only
. regress price mpg

       price | Coefficient  Std. err.
-------------+-----------------------
         mpg |   -238.8943    53.0767
```

![Regression of price on mileage](figures/price-mpg.png){.main}

Interpret the coefficient on mileage.
````

Put each fence on its own line. You can repeat the block beside any question. The `export`, `questions` and `check` commands skip everything inside, including image links and `{{answer}}` markers. A missing closing fence stops the export and reports the opening line.

These notes stay in the Markdown file. Tentadown does not support `.marking` blocks or importing grading rubrics.

### Math, pictures and resources

- **Math.** Write inline math as `$...$`. For an equation on its own line, put it in a separate paragraph. Tentadown uses the same math formatting for `$...$` and `$$...$$`, so preview the result in Inspera.
- **Pictures.** Use PNG files with paths relative to the Markdown file. Put `![Description](figures/name.png){.main}` on its own in a paragraph for one illustration above the prompt. Use `![Description](figures/name.png)` for a picture within the prompt. Add dimensions such as `{width=369px height=87px}` if needed. Reuse the same path wherever the image should appear.
- **Exam resources.** List attachments and links under `resources` in display order. Each entry needs a `title` and either a relative `file` path or an HTTP(S) `url`. The ZIP includes local files. For external links, preserve any required `match` and `rootUrl` settings.

## Read the points reports

The `questions` and `check` commands write JSON to standard output and work before you add the image files or attachments. Point values are decimal strings to preserve fractional marks.

- `questions` lists each item in exam order with `section_number`, `section`, `id`, `title`, `type` and `points`. Ungraded items contribute zero.
- `check` reports section subtotals and compares `computed_total` with `declared_total` from the YAML `total-points` field. A match returns exit code 0. A mismatch (`mismatch`) or missing declaration (`undeclared`) returns 1. The `export` command rejects a mismatch but allows an omitted total.

A successful question listing returns 0. Both commands return 2 for input errors and print the diagnostic to standard error.

## Compare two question sets

To check a new export, pass the original QTI 2.2 export first and the generated ZIP second. For an Inspera export, choose **QTI 2.2** and enable **Include Inspera namespaces and content**.

```sh
uv run tentadown compare "exams/original.zip" "exports/exam.qti.zip"
```

The comparison checks section and question order, text, paragraph spacing, line breaks, answer fields, scoring, pictures and exam resources. IDs can change, and repeated images can share a single file. If you deliberately changed the exam title, add `--expected-title "New title"`. Preview the imported set in Inspera to check how it looks and scores there.

---

For contributors, see the [development notes](DEVELOPMENT.md).
