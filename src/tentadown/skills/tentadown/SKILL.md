---
name: tentadown
description: Help teachers write, edit and review exams in Tentadown Markdown for Inspera or DISA. Use for question syntax, math, pictures, point totals, answer keys, grading notes and QTI import or export.
---

# Writing with Tentadown

Use the teacher's questions, language and scoring instructions. Read the
existing exam and local instructions before editing.

## Markdown and commands

- Run `tentadown guide` for the Markdown syntax. Look up a problem type by
  name, for example `tentadown guide multiple-choice`. Use `tentadown guide math`
  or `tentadown guide pictures` for formulas and images.
- For multilingual exams, read `tentadown guide languages`. Keep the language
  order and any question-specific language settings. Use one question ID
  and one answer key across translations.
- Use `instruction="Select one alternative."` for an optional student direction
  on the heading or language block. See `tentadown guide instructions`.
- Start a new exam with `tentadown init` in its folder, or import an existing
  question set with `tentadown import original.zip -o exam.md`.
  For a new exam, set the languages in order, for example
  `tentadown init midterm --lang sv-SE en-US`. Both commands accept
  `--with-examples` for author-only samples matching the exam languages.
- Use `#` for sections and `##` for problems. Keep existing IDs and give new
  problems unique IDs. For example, a numeric question looks like this.

```markdown
## Speed {#speed .numeric points="2" answer="60"}

A train covers 120 km in 2 hours. Its average speed is {{answer}} km/h.
```

- Write math as `$v = d/t$` or put `$$v = d/t$$` in its own paragraph.
  Use `![Distance over time](figures/trip.png)` for a picture.
  Put a shared `{.main}` picture once before the language blocks. Inside
  the blocks, use inline pictures without `.main`.
- Use `tentadown questions exam.md` and `tentadown check exam.md` to count
  points. `tentadown export exam.md` checks syntax and referenced files.
  Import and export ask before using a suggested input or replacing a file.
  For validation, specify the input and use `-o` with an unused temporary path.

## Reviewing an exam

For a review in chat, use these checks in the background. Focus on issues
worth raising with the teacher. Leave the file unchanged unless asked to edit.

- Do the question and section points add up to the intended total?
- Can students answer each question using the information available to them,
  including figures and attachments?
- Is the wording clear and idiomatic in each language? Do the translations
  ask for the same thing and keep alternatives in the same order?
- Are the automatic answer keys correct and complete? Solve the questions
  independently and check the marked choices and accepted variants.
- For numeric answers, is the tolerance reasonable for the requested precision?
  Could rounding an intermediate result too early put a student outside the
  accepted range? Could a plausible mistake, such as using a different number
  from the table, still fall inside it?

When asked to add answers, put automatic keys in the question syntax. For
manually graded questions, put example answers or suggested grading matrices
in fenced `author-only` blocks after the question. Check that the criteria
add up to the available points. See `tentadown guide author-only`.
