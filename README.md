# Tentadown

Write an exam in a plain text file, check the points and turn it into a ZIP you can import into Inspera (DISA). You can also [start from an existing Inspera question set](#starting-from-an-existing-exam). Tentadown works locally on your computer.

[One-time setup](#one-time-setup) · [Practice exam](#your-first-exam) · [Start a new blank exam](#starting-a-new-blank-exam) · [Start from an existing exam](#starting-from-an-existing-exam) · [Writing with AI](#writing-with-ai) · [Markdown format](#markdown-format) · [Multiple languages](#multiple-languages) · [Commands](#command-reference) · [Troubleshooting](#troubleshooting)

## Your first exam

### Create a practice exam

After [installing Tentadown](#one-time-setup), create an empty folder for practice. In your terminal, navigate to that folder and run the command below. If you’re unfamiliar with terminal navigation, you can [choose the folder in a dialog](#choose-a-folder-in-a-dialog).

```sh
tentadown example
```

Look in the folder for **example.md**. It’s a plain text file. The **.md** ending tells editors that the file uses Markdown, a way to mark headings and other formatting with ordinary characters.

Open the file in Notepad on Windows, TextEdit on Mac or [another text editor](#create-and-edit-text-files). Keep the terminal open. You should see this complete exam, ready to edit.

```markdown
---
format: tentadown
title: Practice exam
total-points: 3
---

# Part 1

## Mean {#mean .numeric points="2" answer="5"}

The mean of 2, 4 and 9 is {{answer}}.

## Median {#median .multiple-choice points="1"}

What is the median of 2, 4 and 9?

- [ ] 2
- [x] 4
- [ ] 5
```

The **header** between the two `---` lines gives the exam its title and says it should be worth 3 points. The line `# Part 1` starts a **section**. Each line beginning with `##` starts a new **problem**.

- **Mean** is a number question worth 2 points. The settings in braces give it a short name (`#mean`), tell Inspera to expect a number (`.numeric`) and give the correct answer (`5`). Students see a box where you wrote `{{answer}}`.
- **Median** is a multiple-choice question worth 1 point. The `x` marks 4 as the correct answer. Students see all three choices with nothing selected.

### Check the points and make a change

In the terminal, run these two commands, one at a time.

```sh
tentadown questions example.md
tentadown check example.md
```

The first lists the questions and their points. The second adds them up. Look for `"status": "match"` near the end. The two questions add up to the 3 points in the header.

1. In your editor, change `points="2"` to `points="3"` on the **Mean** line. Save the file.
2. Run `tentadown check example.md` again. You should see `mismatch`. The questions now add up to 4, while the header still says 3.
3. Change the header to `total-points: 4`, save and check again. You should see `match`.

### Export the exam and try it in Inspera

```sh
tentadown export example.md
```

You now have two files. Keep **example.md** for editing. Upload **example.qti.zip** to Inspera using **Import QTI → Create new (Skapa ny)**. Leave the ZIP intact. In **Preview → Check answer**, try entering 5 for Mean and choosing 4 for Median. After the change above, the two answers should earn 4 points together.

**Keep both files private.** They contain the answer key. After editing the text file, save it and export again. Type `y` when asked to replace the ZIP, or [choose a new output name](#export-for-inspera) to keep both versions.

### Try the city tour

The [city tour exam](examples/city-tour.md) uses all ten question types. Students read a map, calculate travel times and weigh the pros and cons of closing a street to cars.

<img src="examples/figures/city-map.png" width="420" alt="City tour map showing the museum, library, railway station and town hall around a crossroads">

In your terminal, navigate to the `examples` folder inside the downloaded Tentadown folder and run these commands.

```sh
tentadown check city-tour.md
tentadown export city-tour.md
```

Look for a total of 25 points and a file called **city-tour.qti.zip**. If you copy the exam elsewhere, take the `figures` folder with it.

### Create and edit text files

Save each exam as a **plain text file** with the `.md` extension, for example `exam.md`.

For your own exam, [start a new blank exam](#starting-a-new-blank-exam) or [import an existing one](#starting-from-an-existing-exam), then open `exam.md`.

- **Windows — Notepad.** Right-click the file and choose **Open with → Notepad**. If the headings appear in large type and you cannot see the `#` marks, switch to [Markdown syntax in the View menu](https://blogs.windows.com/windows-insider/2025/05/30/text-formatting-in-notepad-begin-rolling-out-to-windows-insiders/). Save edits with **Ctrl + S**. For a new file, choose **File → Save As**, set **Save as type** to **All files** and enter `exam.md`.
- **macOS — TextEdit.** Control-click the file in Finder and choose **Open With → TextEdit**. Save edits with **Command + S**. For a new file, choose **Format → Make Plain Text** if available, then save as `exam.md`. If asked which ending to keep, choose **.md**. If TextEdit changes the straight quotes or the three dashes, turn off **Smart Quotes** and **Smart Dashes** under **Edit → Substitutions**. See [TextEdit settings](https://support.apple.com/guide/textedit/txted1063/mac).
- **Linux.** Open the file in your usual text editor, such as GNOME Text Editor or Kate. Save with **Ctrl + S**.
- **Optional on all three systems — [Visual Studio Code](https://code.visualstudio.com/).** Choose **File → Open File** to edit an exam or **File → New Text File** and save as `exam.md`. Its [Markdown preview](https://code.visualstudio.com/docs/languages/markdown) is useful for checking lists, tables and pictures. Use Inspera’s preview to try the answer fields and scoring.

## Starting a new blank exam

Start here if you want to write an exam from scratch. Tentadown sets up the folder and the basic exam structure so you can write your first question without deleting any practice questions.

After [installation](#one-time-setup), navigate to your course folder in the terminal. If you’re unsure how, [choose the folder in a dialog](#choose-a-folder-in-a-dialog).

Choose **one** of the commands below. Replace `midterm` with your preferred folder name or omit it to use the current folder. Put the folder name before `--lang`. Without `--lang`, the exam starts in English (`en-US`).

**Blank exam**

```sh
tentadown init midterm
```

**Blank exam in Swedish**

```sh
tentadown init midterm --lang sv-SE
```

**Swedish and English exam with examples**

```sh
tentadown init midterm --lang sv-SE en-US --with-examples
```

The first language is the default. For [multiple languages](#multiple-languages), Tentadown creates a block for each language on the instructions page and in every sample question. The question heading and points are shared.

**Blank exam with examples for AI-assisted completions**

```sh
tentadown init midterm --with-examples
```

If you use [AI-assisted inline completions](#getting-better-inline-completions), examples in the same file can help your editor suggest how to format answer fields, assign points and mark correct answers as you type.

The examples appear in an [author-only block](#author-only-notes) at the end of `exam.md`. They don’t affect the point total or appear in the exported exam.

Each command creates the following files and folders.

| Inside the exam folder | What goes there |
| --- | --- |
| `exam.md` | Your exam. It starts with a header, one section and a page of instructions worth zero points. |
| `figures/` | [Pictures](#pictures) you refer to in the questions. |
| `handouts/` | [Attachments](#files-and-web-links) such as a formula sheet. |
| `AGENTS.md` | Instructions for an optional [AI assistant](#writing-with-ai). You can ignore this file when writing on your own. |

1. Open `exam.md` in a [text editor](#create-and-edit-text-files). Edit the title and instructions. Leave `format: tentadown` in place to identify the file.
2. Leave a blank line after the instructions and add your first problem. If you included examples, write above the author-only block. Try a [numeric question](#numeric-answers) or choose another [question type](#question-types-at-a-glance). For an example in the terminal, run `tentadown guide numeric`.
3. Set `total-points` to the intended maximum for the exam. Save the file.
4. In your terminal, navigate to the new exam folder (for example, `cd midterm`). If you created the exam in the current folder, stay there. Run the following commands.

```sh
tentadown questions exam.md
tentadown check exam.md
tentadown export exam.md
```

Review the question list and point total. The [export](#export-for-inspera) creates `exam.qti.zip` beside `exam.md` and asks before replacing an earlier ZIP. Keep both files private.

## Starting from an existing exam

Start here if you want to revise an exam you already have in Inspera (DISA). Tentadown converts the question set into a Markdown file that you can edit and export back to Inspera.

After [installing Tentadown](#one-time-setup), make an empty folder for the exam. Skip `tentadown init` because the import creates `exam.md` for you.

### Export the question set from Inspera

1. In Inspera, go to **Author → Question sets**. Find your exam and choose **More → Export to QTI** on its row.
2. Select **QTI 2.2**, enable **Include Inspera namespaces and content** and click **Continue**.
3. Download the ZIP, click **Done** and move the ZIP into the empty exam folder. **Leave it zipped.** Keep it private because it contains the answer key.

If **Export to QTI** is missing, your institution may need to enable it. See [Inspera’s export instructions](https://support.inspera.com/hc/en-us/articles/360034609012-Export-questions-and-question-sets-to-QTI).

### Import the ZIP into Markdown

In your terminal, navigate to the folder containing the ZIP and run the command below. If you’re unsure how to get there, [choose the folder in a dialog](#choose-a-folder-in-a-dialog).

```sh
tentadown import -o exam.md
```

Tentadown finds the only QTI question set in the folder. Check the suggested ZIP name, type `y` and press **Enter**. The `-o exam.md` option names the new Markdown file. Tentadown [checks that it can reproduce the question set](#import-from-qti) before saving it.

Open `exam.md` in a [text editor](#create-and-edit-text-files). If Tentadown created an `exam-assets` folder for pictures or attachments, keep it beside `exam.md`. After editing, save the file, check the points and [export a revised copy for Inspera](#export-for-inspera).

```sh
tentadown check exam.md
tentadown export exam.md -o revised.qti.zip
```

## Writing with AI

### Working with an AI agent

After running `tentadown init` or `tentadown import`, open the exam folder in your AI assistant. Your agent automatically reads `AGENTS.md`, which explains how to write and check a Tentadown exam. You can ask for help right away.

> Add this question to exam.md as a two-point numeric problem. Include the graph in figures/trip.png and put the answer box before the unit.

You can also ask for a review in chat.

> Review my exam. Can students answer every question with the information provided? Check the wording, points and answer keys, including the rounding allowances.

**Optional one-time setup.** The Tentadown skill helps your agent write and review exams across projects. During a review, it guides your agent to check for unclear wording, missing information, incorrect point totals and errors in answer keys or rounding allowances. It also helps with Markdown syntax and adding sample answers or suggested grading matrices to [author-only notes](#author-only-notes).

Run this command from any folder.

```sh
tentadown install-skill
```

Enter the number for **Codex**, **GitHub Copilot** or **Claude Code**. For another agent, choose its skills folder in the dialog. Press **Enter** without typing anything to cancel.

Start a new session if your assistant hasn't picked up the skill. See [Install or update a skill](#install-or-update-a-skill) for the file locations, commands that skip the menu and how to remove the skill.

### Getting better inline completions

If your editor suggests text as you type, nearby examples can help it follow Tentadown syntax. Add `--with-examples` when you [start a new blank exam](#starting-a-new-blank-exam) or [import a question set](#import-from-qti). Choose the command that fits your starting point.

```sh
tentadown init midterm --with-examples
tentadown init midterm --lang sv-SE en-US --with-examples
tentadown import original.zip --with-examples
```

For a new exam, the samples follow `--lang`. For an import, they follow the language list of the whole question set, even if some questions use fewer languages. Single-language samples use ordinary Markdown. For multilingual samples, copy the heading and all its language blocks together.

The examples appear at the end of the Markdown file in an [author-only block](#author-only-notes). Copy a question **outside** the block to use it, give it a unique ID and adjust the points. Questions left inside the block contribute no points and stay out of the ZIP. You can delete the entire block once you have enough examples of your own.

For an existing exam, try keeping the [city tour exam](examples/city-tour.md) open in another tab. It shows all ten question types.

Agent instructions and inline completions work differently. For example, GitHub Copilot's [inline suggestions](https://code.visualstudio.com/docs/editing/ai-powered-suggestions) use the current file and other open files. Installing an agent skill won't teach those suggestions the syntax. If you see no suggestions in a Markdown file, check whether they're enabled for Markdown in the Copilot menu.

## Markdown format

[Question types](#question-types-at-a-glance) · [Header](#exam-header) · [Headings](#sections-and-problem-headings) · [Formatting](#formatting-questions) · [Pictures](#pictures) · [Math](#mathematics) · [Author-only notes](#author-only-notes)

### Question types at a glance

Choose one type for each problem. The first two types are useful for instructions and carry no points. Follow a link for a complete example and the settings each type accepts.

| Type | What students see | Grading |
| --- | --- | --- |
| [`.document`](#document) | A page of instructions or background material | Ungraded |
| [`.acknowledgement`](#acknowledgement) | A statement with Yes and No buttons | Ungraded |
| [`.numeric`](#numeric-answers) | A box for a number | Automatic |
| [`.text-entry`](#automatically-graded-text-entry) | A single line for a word or phrase | Automatic |
| [`.true-false`](#true-or-false) | A choice between True and False | Automatic |
| [`.multiple-choice`](#multiple-choice) | A list with one possible selection | Automatic |
| [`.multiple-response`](#multiple-response) | Checkboxes for one or more selections | Automatic, with optional partial credit |
| [`.short-text`](#short-text) | A plain text box with several lines | Manual |
| [`.essay`](#essay) | An editor with formatting tools and a word count | Manual |
| [`.code`](#code) | A code editor | Manual |

### Exam header

Place the header at the top of the file between two lines of three ordinary hyphens. The simplest header only needs a title. This example shows every available field.

```yaml
---
format: tentadown
title: "City tour: afternoon visit"
lang: en-US
total-points: 25
resources:
  - title: Formula sheet
    file: handouts/formulas.pdf
  - title: Calculator
    url: https://www.desmos.com/scientific
    match: match_all_after
    rootUrl: https://www.desmos.com/
---
```

Use the field names exactly as shown. Put a space after each colon and copy the indentation using spaces. Use straight double quotes around a title that contains a colon. The header uses a format called YAML.

| Field | Required? | Value and default |
| --- | --- | --- |
| `format` | No | Tentadown adds `format: tentadown` when creating or importing an exam so `tentadown export` can find it. For older files without this field, give the filename explicitly. |
| `title` | Yes | A nonempty plain text name for the question set. |
| `lang` | No | A language code such as `sv-SE` or an ordered list such as `[sv-SE, en-US]` for [multiple languages](#multiple-languages). Defaults to `en-US`. |
| `total-points` | No | The intended maximum for the exam, zero or greater. Use a decimal point for fractions, such as `12.5`. Omit it to leave the total undeclared. A declared total must match before export. |
| `resources` | No | A list of files and web links available throughout the exam, in the order listed. Omit the whole list if there are none. |

#### Files and web links

Start each resource with `- title:`. Indent its remaining fields as in the header above. Give each resource exactly one of `file` and `url`.

| Field | Applies to | Meaning |
| --- | --- | --- |
| `title` | Both, required | The name students see. |
| `file` | Attachment | A path starting from the folder containing the exam. For the example above, put `formulas.pdf` in a subfolder named `handouts`. Tentadown includes the file in the ZIP. |
| `url` | Web link | A full address beginning with `https://` or `http://`. The ZIP stores the link. |
| `match` | Web link, optional | Inspera’s link matching setting. Tentadown copies the value as written. |
| `rootUrl` | Web link, optional | The root address for Inspera’s link settings. Keep the capital `U`. |

If you import a question set, keep its `match` and `rootUrl` values unless you intend to change the link settings. Tentadown leaves out either setting when omitted. Test access in Inspera. Use filenames with an extension made of letters or digits, such as `.pdf` or `.png`.

### Sections and problem headings

After the header, start a section with `#` and each problem with `##`. **Leave a blank line before each heading** and a space after the `#` or `##`. Otherwise the heading can become part of the preceding problem. An exam needs at least one section and each section needs at least one problem or instruction page. They appear in file order.

```markdown
# Getting around

## Walking time {#walking .numeric points="2" answer="30"}

You walk 2 km at 4 km/h. The walk takes {{answer}} minutes.
```

- **Titles.** Use plain text for section and problem names. Section headings take no settings. Put all text for students inside a problem or a [document](#document). A problem continues until the next `##` or `#` heading. Deeper headings such as `###` are unsupported.
- **Identifier.** Give every problem a unique name like `#walking` inside the braces. Start with an English letter, then use English letters, digits, hyphens or underscores. Keep it when reordering problems. Give a copied problem a new name.
- **Type and settings.** Include one type starting with a dot. Separate settings with spaces and write each setting once, using straight quotes around its value. Use only the settings listed for that type.
- **Points.** Every graded problem needs a positive maximum, such as `points="2"` or `points="0.5"`. Omit `points` entirely for documents and acknowledgements. Use a decimal point throughout the file.

### Question instructions

Use `instruction` on any question heading to give students a short direction. Write one line of plain text inside straight double quotes. The question itself goes below the heading.

```markdown
## Largest {#largest .multiple-choice points="1" instruction="Select one alternative."}

Which number is largest?

- [ ] 2
- [x] 5
```

- **Choices and editors.** Multiple choice, multiple response, True/False, short text, essay and code use the QTI prompt on the answer control.
- **Inline answers and reading pages.** Numeric answers, text entry, documents and acknowledgements show the instruction as a separate paragraph at the start, after any main picture. The acknowledgement keeps its own `[statement]{.confirm}`.
- **Translations.** A heading instruction applies to every language. To change it for one language, set `instruction` on that [language block](#multiple-languages). For example, use `::: {lang="sv-SE" instruction="Välj ett alternativ."}`.
- **Existing exams.** The old spelling `prompt` still works. Use only one spelling per heading or block. Import writes `instruction`.

### Multiple languages

For an existing exam, edit the `lang` line in the header or add it if it’s missing. Use `lang: [sv-SE, en-US]` for Swedish and English, with the default language first. For a new exam, [`tentadown init midterm --lang sv-SE en-US`](#init) sets this up for you.

Keep one heading per question. Wrap the existing text in a block for its language, then add a block for each translation. Tentadown counts the question once.

```markdown
---
format: tentadown
title: Statistics / Statistik
lang: [sv-SE, en-US]
total-points: 2
---

# Del 1 / Section 1

## Mean {#mean .numeric points="2" answer="5"}

::: {lang="sv-SE"}
Medelvärdet av 2, 4 och 9 är {{answer}}.
:::

::: {lang="en-US"}
The mean of 2, 4 and 9 is {{answer}}.
:::
```

- **Languages per question.** By default, every question needs one block for every listed language. For an English-only question, add `lang="en-US"` to its `##` heading and write the text normally without blocks. To change the default or use a subset, put the codes in the heading, for example `lang="en-US,sv-SE"`. Each must appear in the exam header.
- **Section titles.** DISA uses one title per section across all languages. To show both languages, combine them in the same `#` heading as in the example above.
- **Main pictures.** DISA allows one main picture per question, shared across all languages. Place it once in its own paragraph between the `##` heading and the first language block. Tentadown rejects `{.main}` inside language blocks. For different pictures, use inline images without `.main` in each block, as in the [bilingual example](examples/bilingual.md).
- **Shared settings.** Exam and question titles, resources, points and grading settings apply across languages. Put the answer field in each version where the student should see it.

Each example below adds one point. If you append all three to the exam above, change the header to `total-points: 5`.

#### Translate the instruction above the choices

Put `instruction` on each language block to translate the prompt students see above the options. The older spelling `prompt` also works. A block’s instruction overrides any instruction on the question heading.

```markdown
## Median {#median .multiple-choice points="1"}

::: {lang="sv-SE" instruction="Välj ett alternativ."}
Vilket av talen 2, 4 och 9 är medianen?

- [ ] Det minsta talet
- [x] Det mittersta talet
- [ ] Det största talet
:::

::: {lang="en-US" instruction="Select one alternative."}
Which of the numbers 2, 4 and 9 is the median?

- [ ] The smallest number
- [x] The middle number
- [ ] The largest number
:::
```

For both choice types, use plain text for translated alternatives. Tentadown checks that each list has the same number of options and the same boxes checked. Check that the options mean the same thing in the same order.

#### Override the True/False labels

Set `true` and `false` together to change the labels students see. The English block below uses the default labels. Keep the answer key on the heading as `answer="true"` or `answer="false"` in every language.

```markdown
## Even numbers {#even .true-false points="1" answer="false"}

::: {lang="sv-SE" instruction="Är påståendet sant eller falskt?" true="Sant" false="Falskt"}
Alla tre talen 2, 4 och 9 är jämna.
:::

::: {lang="en-US" instruction="Is the statement true or false?"}
All three numbers 2, 4 and 9 are even.
:::
```

Selecting **Falskt** or **False** earns the same point. For an [acknowledgement](#acknowledgement), use `yes="Ja" no="Nej"` on the Swedish block and plain text inside each `[statement]{.confirm}`.

#### Accept text answers in multiple languages

Put all accepted words or phrases in one `answers` setting, separated by `|`. Put `{{answer}}` once in each translation.

```markdown
## Range {#range .text-entry points="1" answers="variationsbredd|range"}

::: {lang="sv-SE"}
Vad kallas skillnaden mellan det största och det minsta värdet? {{answer}}
:::

::: {lang="en-US"}
What is the difference between the largest and smallest values called? {{answer}}
:::
```

The answer key is shared. A student reading the English question can enter **variationsbredd**, and a student reading the Swedish question can enter **range**. Either answer earns one point. The [text matching settings](#automatically-graded-text-entry) apply to all accepted answers.

To try a ready-made exam, run `tentadown check bilingual.md` and `tentadown export bilingual.md` from the `examples` folder. In Inspera Preview, switch languages in the [bilingual example](examples/bilingual.md) and check the wording, field placement and marks.

### Formatting questions

Use these formats in the text of any problem. The [Pandoc Markdown guide](https://pandoc.org/MANUAL.html#pandocs-markdown) has more examples. Tentadown supports a subset of Markdown. Ordinary links, block quotes, HTML and blocks of code in student text are unsupported. Put web links in [exam resources](#files-and-web-links).

#### Emphasis and spacing

| To write | Type this |
| --- | --- |
| *Italic* text | `*Italic*` |
| **Bold** text | `**Bold**` |
| Underlined text | `[Underlined]{.underline}` |
| A short code fragment | `` `fare(km)` `` |
| A subscript or superscript | `CO~2~` or `cm^2^` |

Separate paragraphs with a blank line. A single line break within a paragraph turns into a space. End a line with a backslash (`\`) to force a new line. For an extra visible blank line, put `&nbsp;` in a paragraph of its own.

#### Lists and tables

Begin a bullet with `- ` and a numbered step with `1. `, `2. ` and so on. Leave a blank line before and after a list or table. Use a simple table with a heading row and a row of dashes. Leave out captions, merged cells and footers.

```markdown
The city may close the street outside the station to cars on Saturdays.

| Group | Request |
| --- | --- |
| Museum visitors | More space for people waiting outside |
| Taxi drivers | A place to pick up passengers near the station |

1. Explain how the closure would affect each group.
2. Suggest a place where taxis could pick up passengers.
```

#### Pictures

Save a PNG in the exam folder, or put it in a subfolder such as `figures`. Use a simple filename without spaces. The path starts in the folder containing the exam text file, even if you run Tentadown from elsewhere.

```markdown
Use the map to find the station.

![City centre with four buildings around a crossroads](figures/city-map.png){width=600px}
```

This example uses the [city map](examples/figures/city-map.png) from the sample exam. Write a plain text description in square brackets. A picture normally appears where you put it. To place one above the question, add `{.main}` and give it a paragraph of its own. Each problem can have one main picture. To set the size, use `width`, `height` or both, for example `{.main width=480px height=320px}`. Use positive whole numbers of pixels. You can omit `px`. The [multiple-choice question](#multiple-choice) reuses the same path for a main picture.

For a [multilingual question](#multiple-languages), place the main picture before the first language block. Only inline pictures can go inside language blocks.

#### Mathematics

Use dollar signs around a formula, for example `The taxi fare is $C = 5 + 2d$.` For an equation on its own line, put it in a separate paragraph.

```markdown
You walk 2 km along the river at a constant speed of 4 km/h.
Use distance $d$ and speed $v$ to find the time in hours, then convert to minutes.

$$t = \frac{d}{v}$$
```

Tentadown converts both forms to the same Inspera math format, so check the size and position in Preview. For more on writing formulas, see [Pandoc’s math syntax](https://pandoc.org/MANUAL.html#math).

### Question types in detail

These examples come from the [city tour](examples/city-tour.md). Each can go under a section heading. For questions with a map, copy `examples/figures/city-map.png` from the Tentadown source folder into your exam's `figures` folder. When adding a problem, give it a fresh identifier and update `total-points`. For automatically graded questions, a correct answer earns the full points and a wrong or blank answer earns zero, except where you enable partial credit.

#### Document

```markdown
## Instructions {#instructions .document}

You arrive by train and have an afternoon to explore the city.
North is at the top of the map. The map is not drawn to scale.

![City centre with four buildings around a crossroads](figures/city-map.png){width=600px}

Use the marked crossings when planning your route. You may use a calculator.
```

Use a document for a page students only read. You can add an `instruction` to the heading. Omit points and the answer field.

#### Acknowledgement

```markdown
## Before you start {#rules .acknowledgement}

[I have read the instructions.]{.confirm}

Continue to the map question.
```

Write one statement in square brackets followed by `{.confirm}` in its own paragraph. Inspera places Yes and No choices there. You can include text before and after it. An optional `instruction` appears above the text. Omit the correct answer and points.

#### Numeric answers

```markdown
## Walking time {#walking .numeric points="2" answer="30" tolerance="0.1" input-width="5"}

You walk 2 km along the river at a constant speed of 4 km/h.
Use distance $d$ and speed $v$ to find the time in hours, then convert to minutes.

$$t = \frac{d}{v}$$

The walk takes {{answer}} minutes.
```

Put `{{answer}}` exactly once where students should enter the number. Give the maximum `points` and choose one way to specify the correct answer.

| Settings | Accepted numbers |
| --- | --- |
| `answer="30"` | Exactly 30 |
| `answer="30" tolerance="0.1"` | From 29.9 through 30.1, including both ends |
| `answer-min="29.9" answer-max="30.2"` | From 29.9 through 30.2, including both ends |

`tolerance` is an absolute difference, zero by default. It must be zero or greater and requires `answer`. When using bounds, give both `answer-min` and `answer-max`, with the lower value first, and omit `answer` and `tolerance`. The two bounds can be equal.

Optional `input-width` sets the width of the answer field in characters. Use a positive whole number. By default Tentadown uses the length of the longer of the two calculated bounds. The width does not limit how many characters students can enter.

Imported numeric questions may include `scoring="per-field"`. Keep it to preserve Inspera’s scoring rules and automatic field width. The answer bounds still apply.

#### Automatically graded text entry

```markdown
## Speed units {#units .text-entry points="2" answers="kilometres per hour|kilometers per hour"}

A road sign gives a speed limit of 30 km/h. Write the unit km/h in full.
{{answer}}
```

Put `{{answer}}` exactly once. Give the maximum `points` and either `answer="kilometres per hour"` for one accepted answer or `answers="kilometres per hour|kilometers per hour"` for alternatives separated by a vertical bar.

| Optional setting | Default | Effect |
| --- | --- | --- |
| `case-sensitive` | `"false"` | Set to `"true"` to require matching capitalisation. |
| `ignore-spaces` | `"false"` | Set to `"true"` to ignore spaces throughout the response and key. |
| `input-width` | 20 characters or the length of the longest accepted answer, whichever is greater | Sets the width of the answer field in characters. Use a positive whole number. This does not limit the length of the response. |

Each accepted answer must be a single line of 1 to 500 characters without tabs. Tentadown trims spaces around each key. Keys must be distinct under the chosen matching rules. The whole student response must match. In the example, both `Kilometres per hour` and `kilometers per hour` earn 2 points. The abbreviation `km/h` earns zero, as does `kilometres  per hour` with two spaces after the first word.

#### True or False

```markdown
## Taxi fare {#taxi .true-false points="2" answer="true"}

A taxi fare in euros is given by $C = 5 + 2d$, where $d$ is the distance
in kilometres. A 3 km ride costs 11 euros.
```

Give `points` and set `answer` to `"true"` or `"false"`. Use a separate problem for each statement. True and False appear in that order after the text. To move the choices, put `{{answer}}` once in its own paragraph, for example before a hint.

#### Multiple choice

```markdown
## City map {#map .multiple-choice points="2" instruction="Select one alternative."}

![Museum northwest, library northeast, station southwest, town hall southeast](figures/city-map.png){.main width=600px}

North is at the top. Which building is directly north of the railway station?

- [ ] The library
- [x] The museum
- [ ] The town hall
```

Give `points` and mark exactly one correct option. Students can select one answer. The checkbox list itself determines where the options appear. To let Inspera randomise their order, add `shuffle="true"` to the problem heading.

**For both choice types**, use one bullet list of at least two options. Keep it outside any other list. Start each option with `- [x]` for correct or `- [ ]` for incorrect, followed by a space and the option text on the same line. Keep each option to one paragraph. Omit `{{answer}}`. By default students see the options in the order you wrote them, initially unselected.

#### Multiple response

```markdown
## Travel time {#travel .multiple-response points="4"}

Which journeys take exactly 30 minutes at a constant speed?

- [x] Walking 3 km at 6 km/h
- [ ] Cycling 6 km at 15 km/h
- [x] Driving 25 km at 50 km/h
```

Mark at least one correct option. Give the maximum `points` for the whole question. The default `scoring="exact"` gives 4 points only for selecting walking and driving together. Any other selection earns zero.

For partial credit, replace the heading above with the one used in the city tour exam.

```markdown
## Travel time {#travel .multiple-response points="4" scoring="per-true" wrong="-1" max-selections="2"}
```

Each correct selection earns an equal share of the maximum. Here, walking alone earns 2 points, walking and cycling together earn 1, and cycling alone earns zero.

| Setting | Rules |
| --- | --- |
| `scoring` | `"exact"` (default) or `"per-true"` for partial credit. |
| `max-selections` | Use `"unlimited"` or a whole number from the number of correct options through the total number of options. Defaults to `"unlimited"` for exact scoring. Required for partial credit. |
| `wrong` | Only for partial credit. Give zero (the default) or a negative number for each incorrect selection. The score cannot fall below zero. |

With unlimited selections and no deduction, selecting every option earns full points under partial credit.

#### Short text

```markdown
## Giving directions {#directions .short-text points="3" input-height="5"}

![Crossings on all four sides. Museum northwest, library northeast, station southwest, town hall southeast.](figures/city-map.png){.main width=600px}

Describe two ways to get from the railway station to the library using
the marked crossings. Name the building you pass on each route.

{{answer}}

Use one sentence per route.
```

Give `points` for manual grading. Optional `input-height` sets the initial height of the plain text box in lines. Use a positive whole number. The box starts at 3 lines by default and expands as students type.

**For all three manually graded types**, the answer field follows the problem text by default. To place it earlier, use a single `{{answer}}` in its own paragraph, as in the short text example. Leave the grading key out of the student text.

#### Essay

```markdown
## A car-free street {#street .essay points="6" input-height="20"}

The city is considering closing the street between the station and
the museum to cars on Saturdays.

| Group | Request |
| --- | --- |
| Museum visitors | More space for people waiting outside |
| Taxi drivers | A place to pick up passengers near the station |

Should the city try the closure? Explain how it would affect each
group and suggest one way to address a drawback of your proposal.
```

Give `points` for manual grading. The editor includes formatting tools and a word count. Optional `input-height` sets the initial height of the editor in lines. Use a positive whole number. The editor starts at 17 lines by default and expands as students type.

An essay can include `instruction="Write your answer here."` on its heading. You can also give each language its own instruction.

#### Code

```markdown
## Fare calculator {#fare .code points="4"}

Write a Python function `fare(km)` that returns the cost of a taxi ride
in euros. The starting fare is 5 euros. Each kilometre adds 2 euros.
Allow fractional distances, such as 1.5 km.
```

Give `points` for manual grading. Students get a code editor. Specify the programming language in the question text. This type has no language or height setting and does not run the student’s code.

### Author-only notes

Keep a solution, reminder or working output alongside a problem by enclosing it in an `author-only` block. For example, add this after [Giving directions](#short-text).

````markdown
```author-only
One route goes north past the museum, then east to the library.
The other goes east past the town hall, then north to the library.
```
````

Put the opening and closing lines on their own. Use three or more backticks or tildes. Close with the same character at least as many times. The label `{.author-only}` also works. A missing closing line stops processing.

The `questions`, `check` and `export` commands skip the whole block, including headings, answer markers and pictures inside it. Keep the [map](#pictures) outside the block so students can see it. The notes stay in the text file and cannot be recovered from the ZIP. Tentadown does not export grader notes or rubrics.

## One-time setup

Install Tentadown once for your user account on each computer. **Run the installation command inside the folder you extract from the Tentadown ZIP.** After setup, work in your own course or exam folders. You can keep them in Dropbox or OneDrive.

### 1. Check what is already installed

**Any folder works for these checks.** On Windows, open **PowerShell** from the Start menu. On macOS, press **Command + Space**, type **Terminal** and press **Return**. On Linux, open **Terminal**.

Run each command separately, pressing **Enter** after each one. If a command isn't found, continue with the next one.

```sh
uv --version
pandoc --version
tentadown doctor
```

The message **Tentadown is ready.** means you can skip installation and [start a new blank exam](#starting-a-new-blank-exam) or [import an existing one](#starting-from-an-existing-exam). To get a newer version, [follow the update instructions](#update-or-remove-tentadown).

- If `uv --version` prints a version number, you already have [uv](https://docs.astral.sh/uv/guides/tools/). It installs Tentadown and manages Python for you. You can leave existing Python or Miniconda installations in place.
- If the first line of `pandoc --version` starts with `pandoc 3.`, you already have the required version of [Pandoc](https://pandoc.org/installing.html), which reads the Markdown files.
- If both tools are ready but the terminal cannot find `tentadown`, run `uv tool list`. If Tentadown is missing, continue to [step 2](#2-download-and-extract-tentadown). If it's listed, run `uv tool update-shell`, quit the terminal application and go to [step 4](#4-check-the-installation).

#### Install only missing tools

Stay online during setup. Use only the commands you need, from any folder.

| System | If uv is missing | If Pandoc is missing |
| --- | --- | --- |
| Windows | `winget install --id astral-sh.uv -e` | `winget install --id JohnMacFarlane.Pandoc -e` |
| macOS with Homebrew | `brew install uv` | `brew install pandoc` |

Without `winget` or Homebrew, use the [standalone uv installer](https://docs.astral.sh/uv/getting-started/installation/#standalone-installer) or the Pandoc installer for [Windows](https://pandoc.org/installing.html#windows) or [macOS](https://pandoc.org/installing.html#macos).

**Linux** — If Pandoc is missing, install Pandoc 3 through your distribution's software manager or follow the [Linux instructions](https://pandoc.org/installing.html#linux). If uv is missing, run the [uv installer](https://docs.astral.sh/uv/getting-started/installation/#standalone-installer).

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**On all systems**, if you have an older version of Pandoc, update it to version 3 using the same method you used to install it.

Quit the terminal application, reopen it and repeat the [checks above](#1-check-what-is-already-installed). If Tentadown was already installed and now reports that it's ready, you're done.

### 2. Download and extract Tentadown

If you already have a copy of the repository on your computer, use that folder and skip to step 3. Otherwise, download the project files. You don't need to install Git.

1. Open the [Tentadown repository on GitHub](https://github.com/adzemski/tentadown) and choose **Code → Download ZIP**, or [download the ZIP directly](https://github.com/adzemski/tentadown/archive/refs/heads/main.zip).
2. Find `tentadown-main.zip` in your Downloads folder. On Windows, right-click it and choose **Extract All**. On macOS, double-click it if your browser hasn't already extracted it. On Linux, right-click and choose **Extract Here**.
3. Open the extracted folder, usually called `tentadown-main`. Look for **`pyproject.toml`, `README.md` and the `src` folder together**. If you see another `tentadown-main` folder inside, open that one.

### 3. Install the Tentadown command

**In your terminal, navigate to the extracted folder from step 2.** If you’re unsure how, [open a terminal directly in that folder](#open-a-terminal-in-any-folder).

Run this command to list the contents of the current folder.

```sh
ls
```

Check that the list includes `pyproject.toml`, `README.md` and `src`. If any are missing, go back to [step 2](#2-download-and-extract-tentadown).

**In that same terminal**, run the following commands one at a time. Include the final dot on the first line. It tells uv to install the project in the current folder.

```sh
uv tool install --managed-python --python 3.12 .
uv tool update-shell
```

The first command sets up a separate copy of Tentadown using Python 3.12. The second makes the `tentadown` command available in new terminals. **Quit the terminal application completely** so it picks up the change when you reopen it.

### 4. Check the installation

Open a new terminal **outside the downloaded folder**, for example in your Documents folder or a course folder. Run this command.

```sh
tentadown doctor
```

You should see the Python and Pandoc versions followed by **Tentadown is ready.** You can now work offline. If you previously used `uv run tentadown`, you can drop the `uv run` prefix. [Try the practice exam](#your-first-exam) or run `tentadown --help` to see all commands. If the check fails, see [Troubleshooting](#troubleshooting).

## Command reference

The examples below assume you’re in your exam folder. You can also use paths such as `"Course A/exam.md"`. Put quotation marks around names with spaces. Run `tentadown --help` for the command list or add `--help` to any command, for example `tentadown export --help`.

| Command | Use it to |
| --- | --- |
| [`tentadown doctor`](#doctor) | Check the installation. |
| [`tentadown init midterm`](#init) | Create a folder for a new blank exam. |
| [`tentadown guide`](#guide) | Read the Markdown reference offline. |
| [`tentadown install-skill`](#install-or-update-a-skill) | Choose where to install the skill for writing and reviewing exams. |
| [`tentadown example`](#example) | Create a practice exam. |
| [`tentadown questions exam.md`](#questions) | List problems and their maximum points. |
| [`tentadown check exam.md`](#check) | Compare the sum of points with the header. |
| [`tentadown export exam.md`](#export-for-inspera) | Make an Inspera QTI 2.2 ZIP. |
| [`tentadown import original.zip`](#import-from-qti) | Turn an Inspera question set into editable text. |
| [`tentadown compare original.zip exam.qti.zip`](#compare-two-question-sets) | Check a new export against the original. |
| [`tentadown cd`](#choose-a-folder-in-a-dialog) | Choose a folder in a dialog and get the command to switch to it. |

For `example`, `export` and `import`, use `-o` or `--output` followed by a filename to choose where to save the result. Tentadown creates missing parent folders. A relative output path starts in the terminal’s current folder.

For `export` and `import`, you can omit the input filename. Tentadown looks in the current folder only. If exactly one file matches, it asks you to confirm that file. If none or several match, run the command again with the filename.

**Both commands ask separately before replacing an existing output file**, even when you specify the input or use `-o`. At each prompt, type `y` or `yes` and press **Enter** to continue. Press **Enter** alone to cancel.

### Doctor

```sh
tentadown doctor
```

Shows the Python version and location, checks for Pandoc 3 and reports whether the installation is ready. You can use `cd`, `init`, `guide`, `install-skill`, `example` and `compare` without Pandoc.

### Init

```sh
tentadown init
tentadown init "Autumn midterm"
tentadown init "Autumn midterm in Swedish" --lang sv-SE
tentadown init "Spring midterm" --lang sv-SE en-US --with-examples
```

Put the folder before `--lang` (also called `--languages`). Give one or more language codes in order, default first. You can also use `--lang sv-SE,en-US` or `--lang sv-SE --lang en-US`. The default is `en-US`. Swedish and English have built-in starter text. Other language codes get English wording to translate. Tentadown keeps your selected codes.

[Start a new blank exam](#starting-a-new-blank-exam) in the current folder or a named folder. Tentadown creates missing folders and keeps existing pictures and handouts. If `exam.md` or `AGENTS.md` already exists, choose another folder. Use `--with-examples` to include [sample questions for writing and inline completions](#getting-better-inline-completions).

### Guide

```sh
tentadown guide
tentadown guide multiple-response
tentadown guide resources
```

Read the [Markdown format](#markdown-format) and instructions for checking and exporting exams in your terminal. For a single topic, use a question type without the leading dot, or choose `header`, `resources`, `sections`, `instructions`, `languages`, `formatting`, `pictures`, `math` or `author-only`. Run `tentadown guide --help` for the full list.

### Install or update a skill

Run `tentadown install-skill` to choose an agent or browse for a skills folder. The installer saves the [skill](#working-with-an-ai-agent) as `tentadown/SKILL.md` inside that folder and prints the file location.

To skip the menu, specify the agent or the folder directly. Here `~` means your home folder.

| Command | File |
| --- | --- |
| `tentadown install-skill --agent codex` | `~/.agents/skills/tentadown/SKILL.md` |
| `tentadown install-skill --agent copilot` | `~/.copilot/skills/tentadown/SKILL.md` |
| `tentadown install-skill --agent claude` | `~/.claude/skills/tentadown/SKILL.md` |
| `tentadown install-skill --skills-dir "My Agent/skills"` | `My Agent/skills/tentadown/SKILL.md` |

For another agent, replace `My Agent/skills` with the folder where that agent looks for skills. You can also use `--skills-dir` if the folder dialog is unavailable.

After [updating Tentadown](#update-or-remove-tentadown), run the installer again with the same destination. If the file has changed, back up any edits you want to keep, then append `--force` to replace it. To remove the skill, delete only the installed `SKILL.md` file. Your exam folders keep their own `AGENTS.md` files.

### Example

```sh
tentadown example
tentadown example -o "My exam.md"
```

Each command creates a new copy of the [two-question practice exam](#your-first-exam). The default filename is `example.md` in the current folder. If the file exists, Tentadown asks you to choose another name and leaves your edits intact.

### Questions

```sh
tentadown questions exam.md
```

Lists each problem in order, including ungraded pages with zero points. The report gives `section_number`, `section`, `id`, `title`, `type` and `points` for each one.

### Check

```sh
tentadown check exam.md
```

Reports section subtotals, their sum (`computed_total`) and the header total (`declared_total`).

| Status | Meaning | What to do |
| --- | --- | --- |
| `match` | Both totals agree. | Export to check the rest of the exam. |
| `mismatch` | The totals differ. | Check the points on each problem and the header. Export stops until they agree. |
| `undeclared` | The header omits `total-points`. | Add it if you want to check the total. Export can proceed without it. |

Both points commands work before you add the pictures and attachments. A matching total only confirms the arithmetic. Export also checks the question settings, answer fields, formatting and referenced files.

### Export for Inspera

```sh
tentadown export exam.md
```

If the current folder contains just one `.md` file with `format: tentadown` in its opening header, you can run `tentadown export` and confirm the suggested file.

Export writes `exam.qti.zip` beside `exam.md` and reports the section, item and point totals. Local pictures and attachments travel inside the ZIP. Tentadown asks before replacing an existing ZIP. To keep an earlier ZIP, choose a different name.

```sh
tentadown export exam.md -o "exports/revised.qti.zip"
```

In Inspera, choose **Import QTI → Create new (Skapa ny)** and select the ZIP. Use **Preview → Check answer** to check how questions appear and how answers are scored.

### Import from QTI

[Export the question set from Inspera](#export-the-question-set-from-inspera) as **QTI 2.2** with **Include Inspera namespaces and content** enabled. If it is the only QTI 2.2 question set ZIP in the current folder, run `tentadown import` and confirm the suggested file. Both `original.zip` and `original.qti.zip` produce `original.md` beside the ZIP.

To specify both filenames, use a command like this one.

```sh
tentadown import original.zip -o exam.md
```

Edit `exam.md` in your [text editor](#create-and-edit-text-files). If the question set includes pictures or attachments, keep the new asset folder beside the file. Web links stay as links.

Import creates `AGENTS.md` beside the Markdown file using the same instructions as `tentadown init`. If `AGENTS.md` already exists, import leaves it unchanged. Add `--with-examples` to include [sample questions for inline completions](#getting-better-inline-completions) in the language order of the imported exam.

- **Existing files.** Import asks before replacing a Markdown file. Replacing it discards any edits and author-only notes that the ZIP cannot restore.
- **Attachments.** For `exam.md`, import normally creates `exam-assets`. If this folder exists and you confirm replacement of `exam.md`, import creates a fresh folder such as `exam-assets-2`. The old folder stays intact. If you're creating a new Markdown file and its asset folder already exists, import stops. Choose a new name with `-o`, for example `-o revised.md`.
- **Supported exams.** Import supports [one or more languages](#multiple-languages). It expects one test part and the [question types](#question-types-at-a-glance) and scoring rules described above. Standalone question banks, other QTI versions and custom scoring rules are unsupported.
- **Verification.** Before saving, Tentadown exports the text to a temporary ZIP and [compares it with the original](#compare-two-question-sets). If it cannot reproduce the question set, it stops and reports the problem.
- **What changes.** Problems receive fresh identifiers such as `q1` and `q2`. A numeric tolerance becomes inclusive `answer-min` and `answer-max` bounds. The text may look different even when the question set matches. Author-only notes are absent from the ZIP.

### Compare two question sets

To verify an import before making edits, export the imported file again and compare the two ZIPs. Put the original first and the Tentadown export second.

```sh
tentadown export exam.md
tentadown compare original.zip exam.qti.zip
```

The comparison checks the title, sections, problem order, languages, translated labels, wording, formatting, equations, answer fields, scoring, feedback, pictures and resources. It allows new identifiers and shared copies of repeated pictures. A successful comparison reports the counts and total points. If the files differ, Tentadown reports where it found differences.

If you deliberately renamed the exam, give its new title with `--expected-title`. Other checks still apply.

```sh
tentadown compare original.zip exam.qti.zip --expected-title "Revised exam"
```

### Choose a folder in a dialog

After [installing Tentadown](#one-time-setup), you can use `tentadown cd` to switch folders without typing the path.

1. In your terminal, run `tentadown cd`.
2. Select the folder you want to work in.
3. Copy the entire command Tentadown prints, including any quotation marks. Paste it into the same terminal and press **Enter**. This step changes the folder.

On macOS and Linux the command starts with `cd`. In Windows PowerShell it starts with `Set-Location -LiteralPath`. Run `ls` to check which files are in the folder.

Cancelling the dialog leaves you where you started. If your Python installation lacks Tkinter or the dialog cannot open, [open a terminal directly in the folder](#open-a-terminal-in-any-folder). Only the folder dialogs need Tkinter.

### Reports and exit codes for scripts

`questions` and `check` write JSON to standard output. Point values are decimal strings to preserve fractional marks. Diagnostics go to standard error. All commands return 0 on success. A command-line usage error returns 2.

- `questions` and `check` return 2 for input errors. `check` returns 1 for `mismatch` or `undeclared`.
- The other commands return 1 for processing errors. `compare` also returns 1 when the question sets differ.
- `import` and `export` return 1 if you decline a prompt or standard input ends before confirmation. For unattended use, specify the input file and an unused output path.

## Troubleshooting

| What happened | What to do |
| --- | --- |
| The terminal cannot find `uv` or `pandoc`, or Pandoc reports version 2. | Revisit [step 1](#1-check-what-is-already-installed) for the affected program. Restart the terminal application and check the versions again. |
| The install command cannot find a Python project. | [Open a terminal inside the extracted folder](#3-install-the-tentadown-command) and run `ls`. Look for `pyproject.toml` and `src`. Include the dot at the end of the install command. |
| Your network blocks Python downloads and you already have Python 3.12. | In step 3, use `uv tool install --no-managed-python --python 3.12 .` for the first command. Keep that Python installation on your computer. |
| The terminal cannot find `tentadown`. | Run `uv tool list`. If Tentadown is missing, repeat [step 3](#3-install-the-tentadown-command). If it is listed, run `uv tool update-shell`, quit the terminal application and reopen it. |
| Tentadown cannot find the exam file. | Run `ls` in the terminal. Check the folder, spelling and file extension. Put the complete filename in double quotes, including any spaces. |
| My AI assistant uses the wrong format for questions. | Ask it to read `AGENTS.md` and run `tentadown guide`. If it has no terminal access, paste the output of a [guide topic](#guide) into the conversation. |
| A command such as `init` is missing from `tentadown --help`, or you see `Unknown exam metadata: format`. | Older versions cannot read `format: tentadown`. [Update the installed command](#update-or-remove-tentadown) from the current project folder. |
| Tentadown cannot read the header or question settings. | Check that the file is plain text. Use three ordinary hyphens (`---`) and straight quotes (`points="2"`). In TextEdit, check **Edit → Substitutions**. |
| You see a decoding error or letters such as å, ä and ö look wrong. | Tentadown reads UTF-8 text. Open the original in an editor that shows the letters correctly, then save a copy with **UTF-8** selected as the encoding. |

### Open a terminal in any folder

Open the folder in your file manager, then follow the instructions for your system. This works even before you install Tentadown.

| System | How to open a terminal in a folder |
| --- | --- |
| Windows | In File Explorer, click the address bar at the top, type `powershell` and press **Enter**. |
| macOS | In Finder, choose **View → Show Path Bar** if needed. Control-click the folder at the bottom of the window and choose **Open in Terminal** or **Services → New Terminal at Folder**. |
| Linux | In your file manager, right-click an empty area of the folder and choose **Open in Terminal**. The wording varies by desktop. |

## Update or remove Tentadown

To update, [download and extract the latest copy](#2-download-and-extract-tentadown) or update your Git checkout. In your terminal, navigate to the updated folder. Check that `ls` shows `pyproject.toml` and `src`, then run the commands below. The final dot tells uv which copy to install. If you used `--no-managed-python` during setup, use that option again in place of `--managed-python` below.

```sh
uv tool install --reinstall --managed-python --python 3.12 .
tentadown doctor
```

If you installed an [agent skill](#install-or-update-a-skill), update or remove it separately. To remove the command, run `uv tool uninstall tentadown` from any folder. Your exam files stay where you saved them.

---

For contributors, see the [development notes](docs/DEVELOPMENT.md).
