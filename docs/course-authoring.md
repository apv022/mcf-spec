# MCF 1.1 course authoring

## Quick start

1. Create a package-root `manifest.yaml`.
2. Declare `mcf: "1.1"` and a package `kind`.
3. For a course, add ordered chapter directories under `chapters/`.
4. Add `chapter.yaml` and ordered `.mcf` lessons to each chapter.
5. Put every lesson's Markdown inside explicit activities.
6. Declare local assets that need attribution or accessibility alternatives.
7. Validate before distributing a directory or `.mcf.zip`.

Use `courses/minimal` as the smallest current course and
`courses/feature-showcase` as the complete syntax example.

## Minimal course

```yaml
mcf: "1.1"
kind: course
id: example-course
title: "Example Course"
language: en
chapters:
  - source: chapters/start
```

`chapters/start/chapter.yaml`:

```yaml
id: start
title: "Start"
lessons:
  - lessons/welcome.mcf
```

`chapters/start/lessons/welcome.mcf`:

```markdown
---
id: welcome
title: "Welcome"
---

:::mcf-activity
type: notes
id: welcome-notes
:::

# Welcome

This is portable course source.

:::mcf-end
```

## Authoring guidance

- Treat IDs as permanent public handles; do not derive persistence from titles.
- Put ordering in manifests and chapter files, never in filename sorting.
- Use BCP 47 language tags such as `en`, `fr-CA`, or `zh-Hant`.
- Use ISO 8601 durations such as `PT45M` and `PT2H`.
- Give every informative image meaningful Markdown alt text.
- Declare asset licenses, creators, captions, transcripts, and descriptions.
- Use `open_response` for ungraded reflection and `essay` for manually evaluated
  extended writing.
- Attach rubrics to manually evaluated essays and assignments.
- Keep completion rules about authored requirements, never a learner's stored
  status.
- Prefer standard core fields; use a reverse-domain extension only when the core
  cannot express the requirement.
- Treat imported packages as untrusted content.

## Math and YAML escaping

TeX in an ordinary Markdown activity body is written directly in the body. For
example, inline math can contain `\times`, `\sqrt`, `\%`, `\frac`, and
subscripts:

```markdown
The scale factor is $12\times 12$, and $x_1$ is the first value.
```

Display math is also written directly in the Markdown body:

```markdown
$$
\frac{1}{2} = 0.5
$$
```

TeX in a YAML rich-content field such as `prompt`, `hint`, `explanation`, option
text, or feedback is decoded by YAML before Markdown and math processing. Use a
single-quoted scalar for a one-line value:

```yaml
explanation: '$12\times 12 = 144$; $\sqrt{16}=4$; $37\%=0.37$.'
```

Use a literal block scalar, preferably `|-`, for multiline or display math:

```yaml
explanation: |-
  $$
  \frac{1}{2} + \sqrt{x^2}=|x|
  $$
```

If double quotes are deliberately required, escape each literal backslash:

```yaml
prompt: "Evaluate $\\frac{1}{2}$ and identify $x_1$."
```

Do not rely on a compiler or reader to repair malformed or semantically
unintended source. In particular, an unescaped `\t` in a YAML double-quoted
scalar becomes a tab; the decoded value no longer contains the intended
`\times` command. The same kind of issue can affect `\sqrt`, `\%`, and `\frac`.

## Standalone content

Set `kind` to `module`, `lesson`, `question_bank`, or `asset_collection` to
distribute reusable units. Every package still has a root `manifest.yaml`.

Use package relationships for translations, versions, derivations, and required
question banks. Do not copy external package content without preserving its
license and attribution.

## Validation

From this repository:

```bash
python3 scripts/check_conformance.py courses/feature-showcase
```

A passing schema check is necessary but not sufficient. Full validation also
checks paths, files, lesson grammar, uniqueness, answer references, rubric and
completion references, and package relationships.

## Trying the 1.2 candidate

`1.2-rc.1` is a release candidate. MCF 1.1 stays the current version; use the candidate for trials, not for
courses that must work everywhere. A candidate package declares `mcf: "1.2-rc.1"` in its manifest and otherwise
follows everything above. The full text is `versions/1.2-rc.1/spec/MCF.md`, and `courses/interactive-showcase` shows every
feature in a teaching context.

### A figure in five steps

1. **Decide what the learner changes and what they should notice.** If you cannot say it in one sentence, the figure is not ready.
2. **Name the quantities** under `parameters`, with sensible limits and a step. Three are plenty.
3. **Put the mathematics in `definitions`**, not in the marks. Then all views and readouts agree.
4. **Draw it** with `views`. Give axes and units; never colours.
5. **Write the `description` and a `fallback`.** The description says what is shown *and* what changing it does. Read it to someone who does not see the figure.

````markdown
```mcf-figure
id: line
description: >-
  A straight line through the origin. A larger slope makes it steeper; a negative one makes it fall.
parameters:
  - {id: m, label: "Slope $m$", value: 1, minimum: -3, maximum: 3, step: 0.5}
views:
  - type: plot
    x: {label: x, minimum: -5, maximum: 5}
    y: {label: y, minimum: -5, maximum: 5}
    marks:
      - {type: function, expression: "m*x", label: "m x"}
fallback:
  text: "For $m = 2$ the line passes through $(1, 2)$ and $(2, 4)$."
```
````

### Things that surprise people

- Names are case-sensitive and `e` and `pi` are constants, so a parameter cannot be called `e`. In a simulation, `t` is the time.
- `2x` is an error in your source; write `2*x`. Learners may type `2x`.
- `log` does not exist; use `ln` or `log10`. Angles are in radians: `sin(angle*pi/180)`.
- Division by zero is not an error. The value is *undefined*, the curve has a gap, and a point is not drawn.
- Compare decimal numbers with a tolerance: `abs(m - 0.3) < 0.01`, not `m == 0.3`.
- In flow-style YAML (`{...}`), quote every expression and every text that contains a comma, a colon, or a brace. Write TeX in single quotes or a `|-` block.
- In a simulation, halve `time.step` and compare. If the result changes, the step was too large.
- `label` in a view is not Markdown: `v_0`, `x^2`, and `v_{max}` work, `$v_0$` does not. Titles, captions, details, and parameter labels are Markdown with TeX.

### New questions

- `expression`: a formula. Choose `variables` ranges where the answer is defined, and `equivalence: constant` for antiderivatives.
- `matrix`: vectors, matrices, and small tables of numbers.
- `manipulative`: "set the figure so that ...". Give each check a `feedback` that helps without giving away the answer.
- `observation`: a table to record measurements. Ask a question about the pattern afterwards.
- `code`: a programming task with tests as data. Readers are not required to run code.
- Partial scoring of a `manipulative`: make sure that no check holds before the learner starts, or doing nothing earns points.
- Do not write "above", "left", or "from the bottom up" about a `flow` or about views: the reader decides on the layout.
- Do not repeat the `description` in `fallback.text`; readers without interaction show both. The description tells the idea, the fallback the content (a list, a table of values).
- Units in formulas: `\mu\mathrm{F}` and `\mathrm{k}\Omega`, not the characters `µ` and `Ω`. In `unit` fields the characters are right.
- `feedback_cases` on numeric, short-answer, expression, and matrix questions answer typical mistakes. Collect them from real ones.

### Worked examples

Use `mcf-steps` for solutions that should be opened one step at a time. Put a `check` where the learner can do the step alone. A check has no points.

### Tools in this repository

```bash
python3 scripts/check_conformance.py path/to/package     # validate
python3 scripts/render_fallbacks.py path/to/package      # draw the SVG named in fallback.image
```
