# Modular Curriculum Format (MCF) 1.2, release candidate 1

## Status

**Release candidate, not stable.** This document defines the candidate version
`1.2-rc.1` of the Modular Curriculum Format (MCF). It is published for implementation
and review and may change incompatibly before 1.2. MCF 1.1 remains the current
specification. Nobody can claim conformance to 1.2 yet; an implementation may say that
it supports the candidate `1.2-rc.1`, and a class in its capability document (Section
20) is a claim about this candidate only.

MCF is an open, human-readable source format for portable educational content. It
standardizes authored educational intent, not a learning platform, user interface,
learner record, or compiler output.

The key words **MUST**, **MUST NOT**, **REQUIRED**, **SHALL**, **SHALL NOT**,
**SHOULD**, **SHOULD NOT**, **RECOMMENDED**, **NOT RECOMMENDED**, **MAY**, and
**OPTIONAL** in this document indicate requirement levels.

Text of 2026-12-29, corrected after three independent implementations and a review
(`docs/review-1.2.md`). Once a candidate has been released, any normative change to it
takes a new version string.

This text is complete: it contains all of MCF 1.1 and the additions. Sections 1 to 26
keep their 1.1 numbers and contain the changes marked in the list below; Sections 27 to
37 are new.

- Section 2: versions. Section 4: how plain scalars are read. Section 10: which fences
  are MCF fences.
- Sections 13 and 14: five new question types, `feedback_cases`, and `figure`; exact
  definitions of text normalization and counting.
- Section 17: thresholds. Section 20: capabilities. Section 24: two new classes.
- Section 27: expressions. Sections 28 to 30: figures, views, simulations. Section 31:
  worked examples. Section 32: responses and evaluation. Sections 33 and 34: fallback
  and interactive readers. Section 35: limits. Section 36: writing 1.1. Section 37:
  diagnostics.

Reasons and rejected alternatives are in `docs/design-1.2.md`. The normative texts of
MCF 1.0 and 1.1 are in `versions/1.0/` and `spec/`.

## 1. Design goals

MCF 1.2 has seven goals:

1. provide a stable, internally consistent source contract;
2. make parsing and validation deterministic across independent implementations;
3. support portable courses, modules, lessons, question banks, and asset collections;
4. represent richer pedagogy, assessment, accessibility, localization, and reuse;
5. define safe interchange and extension boundaries;
6. keep delivery, storage, accounts, analytics, and visual presentation outside the
   format; and
7. describe interactive figures, simulations, and worked examples as data that needs no
   code, network, or learner state, and that remains useful where it cannot run.

## 2. Versions and compatibility

A package of this candidate declares exactly:

```yaml
mcf: "1.2-rc.1"
```

MCF version strings are exact. `"1.2"`, `"1.2-rc.2"`, and `"1.2-rc.1"` are three
different versions, so that a later stable 1.2 cannot silently change the meaning of a
package written for this candidate. A reader that does not support a declared version
MUST report `MCF_VERSION_UNSUPPORTED`; it MUST NOT guess that a different version has
equivalent semantics.

An implementation of this version MUST also read and validate packages declaring
`mcf: "1.0"` and `mcf: "1.1"` according to their own specifications and schemas. It MUST
NOT apply later rules to them. In particular, in a 1.1 package a fence with the info
string `mcf-figure` or `mcf-steps` is an ordinary code block. Diagnostics SHOULD use the
current error-code catalog where an equivalent code exists.

Every valid 1.1 package becomes a valid 1.2-rc.1 package with the same meaning when its
version string is changed, with two exceptions: a body that already contains a code
block with the info string `mcf-figure` or `mcf-steps`, and an unquoted YAML scalar that
Section 4 no longer reads as a number or boolean, such as `0x1F`, `0o17`, or `True`.
That change is a deliberate writer operation; a writer MUST NOT silently change a
package's declared version. Section 36 defines the way back.

A writer MAY preserve or emit MCF 1.0 or 1.1 only when explicitly requested.

Additive changes may occur in a later 1.x version. Removing or reinterpreting existing
valid source of a stable version requires a new major version.

## 3. Package model

Every distributable unit is a package with a root `manifest.yaml`. The `kind` field
identifies its entry model:

- `course`: an ordered collection of chapters;
- `module`: an ordered collection of lessons;
- `lesson`: one standalone `.mcf` lesson;
- `question_bank`: a reusable YAML question collection; or
- `asset_collection`: a reusable collection of declared assets.

`kind` defaults to `course` when omitted.

### 3.1 Course package

```text
course/
|-- manifest.yaml
|-- chapters/
|   `-- chapter-id/
|       |-- chapter.yaml
|       `-- lessons/
|           `-- lesson.mcf
`-- assets/
```

`manifest.yaml`, `chapters/`, and at least one declared lesson are required. `assets/`
is optional. Ordering comes only from YAML declarations.

### 3.2 Module package

```text
module/
|-- manifest.yaml
|-- lessons/
|   `-- lesson.mcf
`-- assets/
```

A module manifest contains an ordered non-empty `lessons` list. Each item has a `source`
path relative to the package root.

### 3.3 Lesson package

```text
lesson/
|-- manifest.yaml
|-- lesson.mcf
`-- assets/
```

A lesson manifest has an `entry` path identifying one `.mcf` file.

### 3.4 Question-bank package

```text
bank/
|-- manifest.yaml
|-- questions.yaml
`-- assets/
```

A question-bank manifest has an `entry` path identifying a question-bank YAML file as
defined in Section 18.

### 3.5 Asset-collection package

An asset-collection manifest declares one or more assets and has no content entry. It is
intended for licensed, attributed, reusable media.

### 3.6 Package identity

Every package has an `id`. The pair `(id, version)` identifies a published package
version. Authors SHOULD use a stable, globally controlled ID such as a reverse-domain
identifier when packages will be distributed broadly:

```yaml
id: org.example.calculus-i
version: "1.1.0"
```

MCF does not operate a global package registry. Implementations MUST NOT assume that a
short ID is globally unique.

## 4. YAML profile

MCF YAML documents and fenced YAML objects use the YAML 1.2 data model restricted to
JSON-compatible values:

- mapping keys MUST be strings;
- duplicate mapping keys are invalid;
- custom tags, anchors, aliases, and merge keys are invalid;
- non-finite numbers are invalid;
- timestamps have no special MCF meaning and SHOULD be quoted strings;
- source MUST be UTF-8 without a byte-order mark; and
- readers MUST NOT execute or instantiate language-specific YAML objects.

The tags `!!str`, `!!int`, `!!float`, `!!bool`, `!!null`, `!!seq`, and `!!map` are not
custom; every other explicit tag is invalid. Nesting is bounded: a reader MUST accept
collections nested 32 deep, the outermost one of the document or fence included, and
MAY refuse deeper ones with `MCF_SECURITY_POLICY_REJECTED`. Which deeper nesting it
refuses is its own policy; authors SHOULD stay within 32.

Plain (unquoted) scalars are read as follows, and as strings in every other case:
`null`, `~`, and an empty value are null; `true` and `false` in lower case are booleans;
`[-+]?[0-9]+` is an integer; and `[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?`
is a number. So `1e-3` is a number, `010` is ten, and `yes`, `1:30`, `1_000`, and
`2026-01-05` are strings. Numbers have the nearest binary64 value. A plain number too
large for that, and the YAML spellings `.inf`, `-.inf`, `+.inf`, and `.nan` (also
`.Inf`, `.INF`, `.NaN`, `.NAN`), are non-finite numbers and therefore invalid. Writers
SHOULD quote strings that could be mistaken for another type.

Unknown core fields are invalid unless they occur inside an `extensions` value. Schemas
define where `null` is allowed; otherwise a field MUST be omitted rather than set to
`null`.

### 4.1 Rich-content scalar serialization

YAML decoding occurs before Markdown and TeX processing. A writer MUST serialize a
rich-content string so that its decoded YAML value exactly equals the intended
Markdown/TeX source. Writers SHOULD use a single-quoted scalar for single-line rich
content containing TeX backslashes, and SHOULD use a literal block scalar, preferably
`|-` when a trailing newline is not intended, for multiline or display-math rich
content:

```yaml
explanation: '$12\times 12 = 144$.'
```

```yaml
explanation: |-
  $$
  \sqrt{x^2}=|x|
  $$
```

An equivalent double-quoted scalar is possible when every intended literal TeX backslash
is YAML-escaped:

```yaml
explanation: "$12\\times 12 = 144$."
```

The following is a valid YAML scalar, but is a pitfall:

```yaml
explanation: "$12\times 12 = 144$."
```

It decodes `\t` as a tab and therefore does not contain the intended `\times` TeX
command. Similar failure modes affect `\frac`, `\sqrt`, and `\%` in double-quoted
scalars. A reader MUST pass the decoded scalar value into the rich-content pipeline
without reconstructing, repairing, or inferring lost source escapes. Plain scalars may
work, but SHOULD NOT be recommended for arbitrary rich content because YAML punctuation
can change their interpretation.

## 5. Identifiers, paths, and references

### 5.1 Identifiers

Local identifiers MUST match:

```text
[a-z][a-z0-9._-]*
```

Chapter and lesson IDs are unique within a course. Activity and question IDs are unique
within a lesson. Option, matching-item, ordering-item, rubric, criterion, and level IDs
are unique within their containing object. Asset IDs are unique within the package.

Figure and steps-block IDs share one namespace within a lesson. Question IDs in `check`
fields of steps blocks share the namespace of the lesson's questions. Names used in
expressions follow Section 27.2 instead.

IDs SHOULD remain stable when titles or file names change.

### 5.2 Paths

Package paths:

- use forward slashes;
- are relative, never absolute;
- MUST NOT begin with a Windows drive prefix such as `C:/`;
- MUST NOT contain an empty segment, `.` segment, or `..` segment;
- MUST NOT contain a backslash or NUL;
- are resolved case-sensitively; and
- MUST resolve to a regular file or declared directory within the package.

These rules hold for paths in YAML fields. A relative image or media target in rich
content is resolved from the file that contains it, may therefore contain `..` segments,
and MUST NOT leave the package root.

A missing referenced local file makes the package invalid. URL references are allowed
only where the relevant field permits them.

### 5.3 Package references

A relationship or dependency may identify a package by `id`, optional `version`, and
optional `href`. An `href` may be a safe package-relative archive path satisfying
Section 5.2 or an absolute `https` URL. Other URI schemes and arbitrary non-path strings
are invalid. Network resolution is not required for source validation unless explicitly
requested by the user.

## 6. Common metadata

The following optional metadata fields may occur on packages, chapters, lessons, and
activities unless a schema narrows their use:

```yaml
description: "A first course in calculus."
authors:
  - "Example Author"
license: CC-BY-4.0
subjects:
  - mathematics
  - calculus
keywords:
  - derivatives
  - rates of change
level:
  label: undergraduate
  identifier: first-year
estimated_duration: PT45M
prerequisites:
  - statement: "Understand functions and algebra."
learning_outcomes:
  - id: derivative-definition
    statement: "Explain a derivative as an instantaneous rate of change."
    framework:
      name: "Example Mathematics Framework"
      identifier: "CALC.DERIVATIVE.1"
      uri: https://example.org/outcomes/CALC.DERIVATIVE.1
```

`subjects` and `keywords` are non-empty lists of non-empty strings. `level` is either a
non-empty string or an object containing a human-readable `label` and optional
`identifier` and `uri`.

`estimated_duration` is an ISO 8601 duration string. Calendar years and months SHOULD
NOT be used because their elapsed length is context dependent.

A prerequisite is an object with a required `statement` and optional `identifier`,
`uri`, and `package`.

A learning outcome has a required `statement`, an optional local `id`, and an optional
`framework`. A framework has a required `name` and optional `identifier` and `uri`. MCF
does not define a universal subject, level, or curriculum vocabulary.

## 7. Relationships, dependencies, and localization

A manifest MAY declare relationships:

```yaml
relationships:
  - type: translation_of
    package: org.example.calculus-i
    version: "1.1.0"
    language: en-CA
    href: dependencies/calculus-i-en.mcf.zip
```

Core relationship types are:

- `translation_of`;
- `has_translation`;
- `is_version_of`;
- `has_version`;
- `derived_from`;
- `requires`; and
- `supplements`.

`package` is required. `version`, `language`, and `href` are optional.

Language values MUST be well-formed BCP 47 language tags under RFC 5646, including its
grandfathered forms, extension structure, and private-use form. Underscore-separated
locale identifiers are not language tags. Schema-aware validators MUST implement the
`bcp47` format as grammar validation rather than substituting a loose locale regular
expression. Readers MUST compare language tags case-insensitively and SHOULD preserve
author casing. A translated package SHOULD preserve stable IDs for semantically
corresponding content. Translation does not imply byte-for-byte structural identity.

Dependencies use `requires`. A package validator MUST report unresolved required
dependencies when validation is performed in a closed package set. It MAY report them as
unavailable rather than invalid during offline validation of one package.

## 8. Assets, attribution, and accessibility

A package MAY declare assets:

```yaml
assets:
  - id: velocity-video
    source: assets/video/velocity.mp4
    media_type: video/mp4
    title: "Velocity demonstration"
    description: "A cart accelerates along a measured track."
    creator: "Example Laboratory"
    license: CC-BY-4.0
    attribution_url: https://example.org/velocity
    integrity: sha256-BASE64_VALUE
    language: en
    captions:
      - source: assets/captions/velocity-en.vtt
        language: en
        kind: captions
    transcript:
      source: assets/transcripts/velocity.md
      language: en
    audio_description:
      source: assets/audio/velocity-description.mp3
      language: en
```

Required asset fields are `id` and `source`. `media_type` SHOULD be an IANA media type.
`integrity`, when present, uses Subresource Integrity syntax and MUST match the packaged
bytes.

Caption entries require `source`, `language`, and `kind`. Core kinds are `captions`,
`subtitles`, and `descriptions`. Transcript and audio-description objects require
`source` and MAY declare `language`.

An `alternates` entry identifies another packaged rendition of the same educational
asset. It requires `source` and `purpose`; optional fields are `language`, `media_type`,
and `description`. Core purposes are `accessible_alternative`, `low_bandwidth`, `print`,
and `transcoded`. An alternate is not a translation relationship between packages.

Every local file referenced by an asset record MUST exist. Asset records do not replace
Markdown alternative text. An informative image MUST still have useful alt text at each
use site; decorative images use empty alt text.

Rich content may refer to a declared asset as `asset:ASSET_ID` or use a relative file
path. A declared asset enables attribution and alternatives to travel with the source.

## 9. Course, chapter, and lesson structures

### 9.1 Course manifest

```yaml
mcf: "1.2-rc.1"
kind: course
id: intro-physics
title: "Introduction to Physics"
language: en
version: "1.1.0"
chapters:
  - source: chapters/motion
```

Required course fields are `mcf`, `id`, `title`, `language`, and `chapters`. `kind`
defaults to `course`. Each chapter item contains a `source` directory under `chapters/`.

### 9.2 Chapter

```yaml
id: motion
title: "Motion"
description: "Distance, velocity, and acceleration."
lessons:
  - lessons/01-introduction.mcf
  - lessons/02-velocity.mcf
```

Required fields are `id`, `title`, and a non-empty ordered `lessons` list. Lesson paths
are relative to the chapter directory.

### 9.3 Lesson

A `.mcf` lesson is UTF-8 Markdown with YAML frontmatter followed by one or more
activities:

```markdown
---
id: velocity
title: "Velocity"
---

:::mcf-activity
type: notes
id: velocity-notes
title: "Understanding velocity"
:::

Velocity is displacement over time.

:::mcf-end
```

Required frontmatter fields are `id` and `title`. Common metadata, `rubrics`,
`completion`, `relationships`, and `extensions` are optional.

## 10. Lesson lexical grammar

The following grammar is normative together with the rules below:

```ebnf
lesson          = frontmatter, separation, activity,
                  { separation, activity }, trailing ;
frontmatter     = delimiter, newline, yaml-lines, delimiter, newline ;
activity        = activity-open, newline, activity-yaml,
                  header-close, newline, activity-body, activity-end ;
activity-open   = ":::mcf-activity" ;
header-close    = ":::" ;
activity-end    = ":::mcf-end" ;
delimiter       = "---" ;
separation      = { blank-line | comment } ;
trailing        = { blank-line | comment } ;
newline         = LF ;
```

Additional rules:

1. Lines are normalized from CRLF to LF before parsing. Lone CR is invalid.
2. The first line MUST be `---`; leading content and UTF-8 BOMs are invalid.
3. Delimiter and container-marker lines have no leading or trailing characters.
4. The frontmatter closes at the next exact `---` line.
5. The activity header closes at the next exact `:::` line.
6. The activity body ends at the next exact `:::mcf-end` line that is not inside a
   fenced code block.
7. CommonMark fenced-code rules determine whether a marker is inside a fence.
8. Activities cannot nest.
9. Outside frontmatter and activities, only blank lines and complete HTML comments are
   permitted. Comments do not carry MCF semantics.
10. An unterminated frontmatter, activity header, code fence, or activity is invalid.
11. A literal marker at the start of a body line MUST be placed in a fenced code block
    or written using a character reference or other semantically equivalent Markdown
    representation.
12. Inside an activity body, an MCF fence is a CommonMark fenced code block made of
    backticks, opened on a line of the body itself with at most three spaces of
    indentation, whose info string, without surrounding whitespace, is exactly
    `mcf-question`, `mcf-question-ref`, `mcf-figure`, or `mcf-steps`. Text that looks
    like such a fence inside another code fence, an HTML block (a comment, for example),
    a list item, a block quote, or a rich-content string is content. Other info strings
    starting with `mcf-` are reserved and are ordinary code blocks in this version.

The YAML portions are interpreted using Section 4. Rich-content parsing begins only
after structural containers and MCF fences have been identified.

## 11. Activities

Activity types are:

- `notes`: instructional content;
- `practice`: formative work;
- `assessment`: evaluative work; and
- `assignment`: work intended for learner submission.

Every activity requires `type` and `id`; `title` and common metadata are optional. The
body of every activity type may contain rich content, questions, question references,
figures (Section 28), and worked examples (Section 31), in any order.

Practice and assessment activities MAY define:

```yaml
randomize: true
question_pool_size: 5
```

`question_pool_size` is a positive integer no greater than the number of questions in
the activity. Randomization changes delivery order, never authored identity or answer
semantics.

Assessment activities MAY define `passing_score` from 0 through 1.

Assignment activities require:

```yaml
submission:
  modes: [text, file]
```

Core submission modes are `text`, `file`, and `url`. Optional fields are
`minimum_files`, `maximum_files`, `accepted_media_types`, and `maximum_file_size`. A
maximum size is a positive integer byte count. An assignment MAY reference a rubric ID
and SHOULD set `evaluation: manual`. `submission` and an activity-level `rubric` are
valid only on `assignment`. When both file limits occur, `minimum_files` MUST NOT exceed
`maximum_files`.

MCF defines expected submission shape, not upload transport, storage, identity,
deadlines, or gradebook behavior.

## 12. Rich content and media

Rich content uses CommonMark-compatible Markdown. Readers MUST support paragraphs,
headings, emphasis, lists, links, block quotes, fenced code, and images. Readers SHOULD
support GitHub-style tables.

Math uses `$...$` inline and `$$...$$` for display math. Math is identified from
rich-content source before Markdown transformations are applied to the contents of the
math span. The contents of a recognized inline or display math span are opaque TeX
source for Markdown purposes. Readers MUST NOT remove or reinterpret TeX backslashes
inside recognized math spans. Readers MUST preserve the original TeX payload even if
they cannot render it; see Section 4.1 for YAML scalar serialization guidance.

Code spans and code blocks take precedence over math. `\$` is a literal dollar sign. To
keep prices from turning into formulas, readers SHOULD treat a single `$` as opening
math only when the next character is not whitespace, and as closing it only when the
previous character is not whitespace and the next is not a digit.

Images use Markdown:

```markdown
![Graph](../../../assets/images/graph.svg)
![Graph](asset:graph)
```

Audio and video use:

```markdown
@[audio](../../../assets/audio/example.mp3 "Example")
@[video](../../../assets/video/example.mp4 "Example")
@[video](asset:velocity-video "Velocity demonstration")
@[video](youtube:VIDEO_ID "Online video")
```

The media target is a relative path, declared asset reference, or registered provider
reference. MCF registers only `youtube:VIDEO_ID`. Unknown provider schemes require an
extension.

The rules on paths and assets hold wherever rich content is allowed: a local target that
is missing, unsafe, or an undeclared asset is an error also in a question, figure, or
worked example.

Raw HTML is untrusted rich content. A reader MAY sanitize or omit it and MUST NOT
execute scripts merely because they occur in MCF source. Writers SHOULD prefer portable
Markdown.

Media may occur wherever rich content is allowed, including prompts, option text, hints,
explanations, feedback, rubric descriptions, and assignment instructions.

## 13. Question objects

Questions occur in `mcf-question` fenced blocks:

````markdown
```mcf-question
id: q1
type: multiple_choice
prompt: "Which quantity includes direction?"
options:
  - id: speed
    text: "Speed"
  - id: velocity
    text: "Velocity"
    feedback: "Correct: velocity is a vector."
answer: velocity
hint: "Think about vectors."
explanation: "Velocity includes magnitude and direction."
points: 1
required: true
evaluation: automatic
```
````

The fence content is one YAML mapping. Common required fields are `id`, `type`, and
`prompt`.

Common optional fields:

- `hint`;
- `explanation`;
- `points`, a non-negative number defaulting to `1`;
- `required`, a boolean defaulting to `true`;
- `evaluation`;
- `learning_outcomes`, a list of local outcome IDs;
- `figure`, the ID of a figure in the same lesson with which the question is to be
  shown; and
- `extensions`.

A question in a question bank belongs to no lesson and MUST NOT use `figure`.

`prompt`, `hint`, `explanation`, option `text`, and `feedback` are rich-content strings.
A block scalar is recommended for multiline content.

Evaluation modes are:

- `automatic`: evaluated from an objective answer;
- `manual`: evaluated by a person or external process;
- `completion`: evaluated only against response-completion requirements; and
- `ungraded`: collected without correctness or completion evaluation.

Default evaluation is `automatic` for objective types, `manual` for `essay` and `code`,
`ungraded` for `open_response`, `completion` for `observation`, and `manual` for
assignment submissions.

### 13.1 Evaluation matrix

Question evaluation modes are normative:

| Question type | Permitted modes | Default |
|---|---|---|
| `multiple_choice` | `automatic` | `automatic` |
| `multiple_select` | `automatic` | `automatic` |
| `true_false` | `automatic` | `automatic` |
| `numeric` | `automatic` | `automatic` |
| `short_answer` | `automatic` | `automatic` |
| `matching` | `automatic` | `automatic` |
| `ordering` | `automatic` | `automatic` |
| `expression` | `automatic` | `automatic` |
| `matrix` | `automatic` | `automatic` |
| `manipulative` | `automatic` | `automatic` |
| `observation` | `completion` | `completion` |
| `code` | `manual`, `completion` | `manual` |
| `essay` | `manual`, `completion` | `manual` |
| `open_response` without completion fields | `ungraded` | `ungraded` |
| `open_response` with completion fields | `completion` | `completion` |

An essay referencing a rubric MUST use `manual`. An explicit mode that conflicts with
this matrix is invalid.

Activity evaluation modes are:

| Activity type | Permitted modes | Default |
|---|---|---|
| `notes` | `ungraded` | `ungraded` |
| `practice` | `automatic`, `manual`, `completion`, `ungraded` | derived |
| `assessment` | `automatic`, `manual`, `completion` | derived |
| `assignment` | `manual`, `completion`, `ungraded` | `manual` |

For practice and assessment, an omitted mode is derived after question resolution:
`manual` if any required question is manual; otherwise `completion` if any required
question is completion-based; otherwise `automatic`. An activity explicitly marked
`ungraded` has no score.

## 14. Question types

Section 32 defines the form of a response to each type and the result of evaluating it.

### 14.1 Multiple choice

`multiple_choice` requires at least two options and `answer`, which is one option ID.
Option IDs are unique. An option requires `id` and `text` and MAY include `feedback`.

A multiple-choice option MAY define `weight` from 0 through 1. When any option has a
weight, every option MUST have one and the answer option MUST have weight `1`. Selecting
an option awards `weight * points`. Without weights, the answer option awards all points
and every other option awards zero. Weights are not valid on multiple-select options,
whose partial-credit algorithm is defined below.

### 14.2 Multiple select

`multiple_select` requires at least two options and a non-empty, duplicate-free `answer`
list containing option IDs. Answer order is insignificant.

`scoring` is `exact` or `partial`, defaulting to `exact`. Exact scoring awards all
points only when selected IDs equal answer IDs.

Partial scoring is:

```text
max(0, correct_selected / correct_total
       - incorrect_selected / incorrect_total) * points
```

When there are no incorrect options, the second fraction is zero. A reader MUST not
round the result except for display.

### 14.3 True/false

`true_false` requires a boolean `answer`. A response is a boolean, not a string.

### 14.4 Numeric

`numeric` requires a numeric `answer`. It MAY define:

```yaml
unit: m/s
tolerance:
  absolute: 0.1
  relative: 0.01
```

As a shorthand, `tolerance` MAY be a non-negative number and means absolute tolerance.

A response is correct when either enabled test succeeds:

```text
absolute: abs(response - answer) <= absolute
relative: abs(response - answer) <= relative * abs(answer)
```

If both are present, satisfying either is sufficient. When the answer is zero, relative
tolerance alone is invalid. Default absolute tolerance is zero.

`unit` is a trimmed, case-sensitive expected label. MCF does not define unit conversion.
A reader MUST NOT treat a numerically equal response with a different supplied unit as
correct unless an extension defines conversion. A response without a unit is judged by
its number alone, and a unit supplied to a question without `unit` is ignored.

### 14.5 Short answer

`short_answer` requires exactly one of:

```yaml
answer: "MCF"
```

or:

```yaml
answers:
  - "MCF"
  - "Modular Curriculum Format"
```

An answer matches when it matches any accepted answer after normalization:

```yaml
normalization:
  trim: true
  case_sensitive: false
  collapse_whitespace: false
  unicode: NFC
```

Defaults are: trim is true, case sensitivity is false, whitespace collapsing is false,
and Unicode normalization is NFC. Allowed Unicode values are `NFC`, `NFD`, `NFKC`,
`NFKD`, and `none`.

Response and accepted answers are normalized in the same way and in this order: Unicode
normalization; trimming of characters with the Unicode property `White_Space`;
replacement of each run of such characters by one space, if collapsing is enabled;
Unicode full case folding, if not case-sensitive, followed by the Unicode normalization
again. The results are compared code point by code point.

### 14.6 Essay

`essay` represents manually evaluated extended writing. It MUST NOT define an objective
answer. It MAY reference a rubric and MAY define completion requirements from Section
14.7. Default evaluation is `manual`.

### 14.7 Open response

`open_response` represents a reflection, survey response, prediction, journal entry, or
other response without an objectively correct answer. It MUST NOT define an answer or
rubric.

It MAY define:

- `minimum_words`;
- `minimum_sentences`;
- `keywords`; and
- `minimum_keywords`.

These are completion conditions only. If any condition is present, evaluation defaults
to `completion`; otherwise it defaults to `ungraded`.

For both `essay` and `open_response`, word, sentence, and keyword counting MUST follow
this algorithm:

1. normalize the text to Unicode NFC;
2. replace each of the Markdown syntax characters `` \ ` * _ ~ # > [ ] ( ) | `` with a
   space;
3. *sentences* are counted in the result of step 2: each maximal run of characters other
   than `.`, `!`, and `?` that contains a character that is not whitespace and is
   followed by one of these three counts as one. Text after the last such mark does not
   count;
4. *words* are the maximal runs, in the result of step 2, of characters that are neither
   `White_Space` nor of general category P (punctuation). So `don't` and `3.14` are two
   words each, and `x=2` is one; and
5. a *keyword* is turned into a sequence of words by steps 1, 2, and 4. It occurs when
   that sequence, compared with Unicode full case folding, occurs as consecutive words
   of the response. Each keyword counts at most once; one without words never occurs.

`minimum_keywords` defaults to the number of `keywords`. A response is complete when it
satisfies every authored condition; without conditions, when it contains a character
that is not whitespace.

Implementations MAY display richer language-aware estimates but conformance results use
this algorithm.

### 14.8 Matching

`matching` requires at least two `premises`, at least two `responses`, and an `answer`
mapping from every premise ID to one response ID:

```yaml
type: matching
prompt: "Match each term."
premises:
  - id: velocity
    text: "Velocity"
responses:
  - id: vector
    text: "Magnitude and direction"
answer:
  velocity: vector
scoring: partial
reuse_responses: false
```

Premise and response IDs are unique within their respective lists. `reuse_responses`
defaults to false. When false, answer response IDs cannot repeat. Exact scoring requires
every pair to match. Partial scoring awards `correct_pairs / total_pairs * points`.

### 14.9 Ordering

`ordering` requires at least two items and an `answer` list containing every item ID
exactly once:

```yaml
type: ordering
prompt: "Order the steps."
items:
  - id: simplify
    text: "Simplify."
  - id: limit
    text: "Take the limit."
answer: [simplify, limit]
scoring: partial
```

Exact scoring requires the complete order. Partial scoring awards
`correct_positions / total_items * points`.

### 14.10 Expression

`expression` asks for a formula. The learner types it in the form of Section 27.8, and
it is compared with the answer as described in Section 32.4.

```yaml
type: expression
prompt: 'Find an antiderivative of $\cos(2x)$.'
answer: "sin(2*x)/2"
variables:
  - {id: x, minimum: -3, maximum: 3}
equivalence: constant
```

| Field | Type | Default |
|---|---|---|
| `answer` | expression string of type number, or a number | required |
| `variables` | list of `{id, minimum, maximum}` with optional `integer` | none |
| `equivalence` | `exact` or `constant` | `exact` |
| `tolerance` | as for `numeric` | Section 32.3 |

`id` is a name, unique in the list; `minimum < maximum`. With `integer: true` (default
`false`) only integers are tested and both bounds MUST be integers. `answer` may use the
variables, constants, and functions of Section 27, but no other names. The range SHOULD
lie where the answer is defined. For `constant` it SHOULD not contain a break in the
answer's domain: the constant could differ on each side, and a right answer would be
judged wrong. `constant` requires at least one variable.

### 14.11 Matrix

`matrix` asks for a matrix, a vector (one column or one row), or another small grid of
numbers.

| Field | Type | Default |
|---|---|---|
| `answer` | non-empty list of rows of equal, non-zero length | required |
| `tolerance` | as for `numeric` | Section 32.3 |
| `scoring` | `exact` or `partial` | `exact` |
| `row_labels`, `column_labels` | lists of rich strings, one per row or column | none |

An entry of `answer` is a number or a string containing an expression without variables,
such as `"1/sqrt(2)"`, which MUST be defined. The reader shows a grid of the authored
shape. Exact scoring requires every entry to match. Partial scoring awards
`matching_entries / total_entries * points`. If an entry of the answer is zero, a
tolerance with `relative` alone is invalid.

### 14.12 Manipulative

`manipulative` asks the learner to set the parameters of a figure in the same lesson.

```yaml
type: manipulative
prompt: "Adjust the launch angle until the ball lands between 39 m and 41 m away."
figure: projectile
checks:
  - expression: "abs(x - 40) <= 1"
    feedback: "Look at where the path meets the ground."
answer: {theta: 52}
```

| Field | Type | Default |
|---|---|---|
| `figure` | figure ID | required |
| `checks` | non-empty list of `{expression}` with optional `feedback` (rich) and `weight` (number above 0, default 1) | required |
| `answer` | mapping from parameter names to values | required |
| `scoring` | `exact` or `partial` | `exact` |

A check is a boolean expression over everything visible to the figure's observations.
The checks are evaluated with the parameters of the response and, if the figure has a
model, in its end state (Section 30.4). Exact scoring requires every check to be true.
Partial scoring awards the sum of the weights of true checks divided by the sum of all
weights, times `points`; it gives credit for nothing when a check already holds with the
authored values, which authors SHOULD avoid.

`answer` is one example of a solution; parameters that it leaves out keep their authored
value. It MUST satisfy every check, and the figure's authored parameter values MUST NOT.
Its values MUST be settable values (Section 28.2). `feedback` is guidance for a check
that is not yet satisfied.

### 14.13 Observation

`observation` is a table that the learner fills in from a simulation, an experiment, or
a text.

| Field | Type | Default |
|---|---|---|
| `columns` | non-empty list | required |
| `minimum_rows` | integer above 0 | `1` |
| `figure` | figure ID | none |

A column has `id` (local ID, unique in the question), `label` (rich), and optional
`type` (`number`, the default, or `text`), `unit` (plain text), and `expression`. A
column with `expression` is a `number` column that a reader fills from the figure's
current state when the learner records a row; it requires `figure`, and the expression
is numeric and sees what the figure's observations see. Learners can still edit it.

The response is complete when at least `minimum_rows` rows are complete. A row is
complete when every column has a finite number or, for `text`, a string that is not
blank.

### 14.14 Code

`code` is a programming exercise. MCF carries the task, never an execution environment.

| Field | Type | Default |
|---|---|---|
| `language` | plain text, such as `python` | required |
| `starter` | string | none |
| `solution` | string | none |
| `tests` | non-empty list of `{expected}` with optional `input` and `description` (rich) | none |

`starter`, `solution`, `input`, and `expected` are exact text, not rich content. Tests
are documentation that a person or a tool can use. With evaluation `completion`, the
response is complete when it is not blank and differs from `starter`, both without
trailing whitespace. `solution` is revealed under the same conditions as `explanation`.

A reader MUST NOT execute the learner's or the author's code by default. A reader that
offers a sandbox does so as an implementation feature outside MCF; one that does not
SHOULD say that the code is not run.

### 14.15 Feedback for typical errors

`numeric`, `short_answer`, `expression`, and `matrix` questions MAY define:

```yaml
feedback_cases:
  - answer: 9.81
    tolerance: {relative: 0.01}
    feedback: "That is the acceleration. The question asks for the force."
```

`answer` has the same form as the question's own `answer`; `feedback` is rich;
`tolerance`, not allowed for `short_answer`, defaults to the question's. The cases are
consulted, in order, only when the response is not `correct`. A case matches when the
response would be correct if the case's `answer` and `tolerance` replaced the
question's, everything else being equal; the first match supplies the feedback. A case
never changes the score. The `answer` of a case MUST be defined as the question's own must
(Sections 14.11 and 32.4). A case whose `answer`, given as a response, would be correct is
invalid. The rule against a zero with a relative tolerance alone does not apply to cases.

## 15. Feedback and scoring

`hint` is guidance available before correctness is known. `explanation` explains the
authored answer or evaluation intent. Option or item `feedback` is associated with that
response.

Implementations choose when feedback is displayed, but MUST preserve its association and
MUST NOT present feedback attached to an unselected option as though the learner
selected it.

Points are authored weights, not gradebook records. An activity score is:

```text
sum(question earned points) / sum(question available points)
```

Questions with `points: 0` and `ungraded` or `completion` questions do not affect either
sum. An activity with zero available points has no numeric score. Manual or pending
evaluations prevent a final activity score unless the implementation clearly reports a
provisional score.

## 16. Rubrics

Rubrics may be declared in a package manifest or lesson frontmatter:

```yaml
rubrics:
  - id: mathematical-explanation
    title: "Mathematical explanation"
    criteria:
      - id: correctness
        description: "The mathematics is correct."
        levels:
          - id: complete
            description: "Correct and fully justified."
            points: 4
          - id: partial
            description: "Mostly correct."
            points: 2
          - id: insufficient
            description: "Substantial errors."
            points: 0
```

A rubric requires `id`, `title`, and at least one criterion. A criterion requires `id`,
`description`, and at least two levels. A level requires `id`, `description`, and
non-negative `points`.

Within one criterion, level points MUST be unique. A rubric score is the sum of the
selected level points, at most one level per criterion. MCF defines the rubric and
calculation, not reviewer identity, comments, moderation, or storage.

A question or assignment refers to a rubric by local ID. Every reference MUST resolve in
the nearest lesson scope or package scope; lesson rubrics shadow package rubrics with
the same ID.

## 17. Completion rules

Completion rules express author intent, never learner state. They MAY occur only in
lesson frontmatter, so every activity and question reference is resolved within that
lesson:

```yaml
completion:
  all:
    - activity: introduction-notes
      requirement: viewed
    - activity: derivative-practice
      requirement: attempted
    - activity: derivative-assessment
      requirement: passed
      minimum_score: 0.7
```

A completion expression contains exactly one of `all` or `any`, each a non-empty list of
conditions. Nested expressions are allowed to a maximum depth of eight.

A condition identifies one lesson-local `activity` or `question` and one requirement:

- `viewed`;
- `attempted`;
- `answered`;
- `submitted`;
- `passed`; or
- `manually_marked_complete`.

`minimum_score` is from 0 through 1 and is allowed only with `passed`. The target ID
MUST resolve within the containing lesson. Package- and chapter-level completion
expressions are not defined.

The threshold of `passed` is the larger of `minimum_score` and the activity's
`passing_score`, as far as they are defined, and 1 when neither is. A question has
passed when its fraction (Section 32.2) reaches the threshold, an activity when its
score (Section 15) does. While a needed evaluation is pending, nothing has passed; the
points of a pending question count as available.

The format does not define event collection, learner identity, progress storage,
unlocking, deadlines, overrides, or synchronization.

## 18. Question banks

A question-bank entry is a YAML mapping:

```yaml
id: calculus-basics
title: "Calculus basics"
questions:
  - id: limit-001
    type: numeric
    prompt: "Evaluate the limit."
    answer: 2
```

Required fields are `id`, `title`, and a non-empty `questions` list. Questions use the
same objects as `mcf-question` fences.

An activity can reference bank questions:

````markdown
```mcf-question-ref
bank: org.example.calculus-basics
question: limit-001
```
````

`bank` identifies a declared `requires` relationship or a question-bank package
available in the package set. `question` is the stable bank-local ID.

References are resolved before randomization. Readers MUST preserve the bank and
question identities in normalized models and diagnostics. An unresolved reference is
invalid during closed-set validation.

## 19. Extensions

MCF supports namespaced extensions without allowing them to redefine core meaning:

```yaml
extensions:
  org.example.geogebra:
    required: false
    data:
      source: assets/constructions/triangle.ggb
```

Extension keys MUST be lowercase reverse-domain names with at least three dot-separated
segments. An extension value requires `required` and `data`.

A reader:

- MUST preserve unknown extensions when performing a lossless round trip;
- MAY ignore an unknown extension with `required: false` after reporting an
  informational diagnostic;
- MUST stop semantic processing of the containing object and report
  `MCF_EXTENSION_REQUIRED_UNSUPPORTED` for an unknown required extension; and
- MUST NOT allow an extension to change validation or meaning of core fields.

Executable extension content remains subject to the security rules.

## 20. Capability declarations

An implementation MAY publish a capability document:

```yaml
mcf_capabilities: "1.2-rc.1"
implementation:
  name: Example Reader
  version: "2.0.0"
mcf_versions: ["1.0", "1.1", "1.2-rc.1"]
conformance: []
package_kinds: [course, module, lesson]
question_types: [multiple_choice, numeric, expression, matrix]
features: [archive, figure, figure.plot, figure.model, steps]
extensions:
  - org.example.geogebra
```

A capability declaration reports support; it does not change package validity.
Advertising a conformance class asserts support for all mandatory behavior of that class
and version. Partial implementations MUST list concrete capabilities, leave
`conformance` empty, and MUST NOT claim full conformance.

`features` uses the 1.1 names `archive`, `accessibility_assets`, `completion`,
`localization`, `rubrics`, and `question_banks`, and the names of Section 33.1:
`figure`, `figure.plot`, `figure.diagram`, `figure.space`, `figure.flow`,
`figure.timeline`, `figure.circuit`, `figure.table`, `figure.model`, `figure.data`,
`steps`, and `feedback_cases`. Listing one of the latter means that the feature works
interactively, not that its fallback is shown.

A capability document claiming any conformance class MUST list `"1.0"`, `"1.1"`, and
`"1.2-rc.1"` in `mcf_versions`, because reading the earlier versions is mandatory.

## 21. Archive convention

The standard archive suffix is `.mcf.zip`. The ZIP root contains `manifest.yaml`
directly.

Archive entries:

- use UTF-8 names and forward slashes;
- MUST satisfy Section 5 paths;
- MUST NOT be absolute, duplicated, encrypted, symlinks, hard links, devices, sockets,
  or other special files;
- MUST NOT escape the extraction root after normalization;
- MUST have matching local-header and central-directory names; and
- MUST be rejected if their declared or actual expansion exceeds an implementation's
  documented resource limits.

Readers MUST validate paths before extraction. Implementations SHOULD process archives
without writing untrusted entries to disk and SHOULD document limits for entry count,
individual size, total expanded size, and compression ratio.

For deterministic conformance testing, the canonical package-reader profile rejects an
archive exceeding any of: 4,096 entries, 64 MiB for one expanded entry, 512 MiB total
expanded bytes, or a 200:1 per-entry compression ratio. Implementations MAY enforce
stricter limits. If a trusted deployment explicitly raises a limit, it MUST still
recognize the canonical over-limit fixture and be able to report
`MCF_ARCHIVE_LIMIT_EXCEEDED` when tested with the canonical profile.

Archive entry order has no semantic meaning. Source ordering remains declarative.

## 22. Security and trust

Valid MCF source is not automatically trusted content.

Readers and compilers:

- MUST prevent package-root escape;
- MUST NOT execute raw HTML scripts, embedded code, SVG scripts, or extensions by
  default;
- MUST treat `javascript:`, `data:text/html`, `file:`, and equivalent active URI schemes
  as unsafe;
- MUST sanitize generated HTML;
- MUST require an explicit user or administrator policy before fetching remote
  resources;
- MUST bound YAML nesting, archive expansion, file sizes, and parser work;
- SHOULD verify declared integrity before using an asset;
- MUST evaluate expressions only as defined in Section 27, without a host-language
  evaluator;
- MUST insert label text, plain text, units, and names into output as text, never as
  markup;
- MUST make a link active only for `http`, `https`, `mailto`, a target inside the
  package, or a scheme that the reader itself provides;
- MUST show a packaged SVG only in a way that runs no script and loads nothing from it
  (as an image, for example), or sanitize it first;
- MUST treat formulas as untrusted: TeX commands that load files, set HTML attributes, or
  make links stay disabled, and macro expansion is bounded;
- SHOULD, when it exports a table for spreadsheets, keep text that starts with `=`, `+`,
  `-`, or `@` from being read as a formula;
- MUST apply the limits of Section 35 before and during evaluation, and SHOULD keep long
  evaluations from blocking the interface.

An implementation MAY reject content according to a stricter security policy. It MUST
distinguish a source-invalid diagnostic from a policy rejection.

## 23. Validation and error reporting

A valid package has:

- valid YAML under Section 4;
- the required layout and fields for its package kind;
- resolvable and safe local paths;
- valid BCP 47 languages and declared metadata;
- valid lesson grammar;
- supported core activity and question types;
- unique, well-formed IDs;
- valid type-specific answers and scoring;
- resolved local rubrics, completion targets, assets, and closed-set references;
- valid figures, models, datasets, expressions, and worked examples within the canonical
  limits;
- valid extension declarations; and
- a manifest whose declared order is preserved.

Diagnostics have:

```yaml
code: MCF_QUESTION_DUPLICATE_OPTION_ID
severity: error
message: "Option ID 'a' occurs more than once."
file: chapters/test/lessons/test.mcf
line: 14
column: 3
object_id: q1
```

`code` and `severity` are portable. Message wording and source location precision are
implementation-specific. Core error codes are defined in
`conformance/1.2/error-codes.yaml`; Section 37 says when the codes added in 1.2 apply.

Severity values are `error`, `warning`, and `info`. A package is invalid when one or
more `error` diagnostics are produced.

## 24. Conformance classes

### 24.1 Validator

A conforming validator MUST parse every core package kind, apply every normative
validation rule, and emit applicable standard error codes. It need not render content.

### 24.2 Reader

A conforming reader MUST perform validator behavior, preserve ordering and identity,
expose all core semantic fields, and avoid silently discarding unsupported required
content.

### 24.3 Writer

A conforming writer MUST produce valid source, stable non-conflicting IDs, deterministic
ordering, declared dependencies, and lossless preservation of unknown optional
extensions when editing existing content.

### 24.4 Package reader

A conforming package reader MUST safely process directory and `.mcf.zip` packages,
enforce Section 21, and provide identical source semantics for both.

### 24.5 Full implementation

A full implementation satisfies validator, reader, writer, package-reader, and evaluator
requirements. Rendering, compilation, or learner-state support is not required for full
format conformance.

### 24.6 Evaluator

A conforming evaluator MUST evaluate expressions (Section 27), datasets and models
(Sections 28 and 30), and responses to every question type (Section 32) with the results
required by this document and the suite.

### 24.7 Interactive reader

A conforming interactive reader is a reader and an evaluator that renders every view
type of Section 29, every question type, and worked examples, and satisfies Section 34.
A reader that is not interactive follows Section 33.2.

## 25. Canonical conformance materials

The schemas in `schemas/1.2`, the files in `conformance/1.2`, and the packages in
`fixtures/1.2` are the conformance materials of this candidate;
`conformance/1.2/suite.yaml` lists them. The 1.1 materials remain normative for 1.1.
When prose, schema, and fixture behavior appear to conflict, implementations MUST report
the conflict; the normative specification text controls until the repository is
corrected.

Schemas validate data shape. Rules involving file resolution, uniqueness across files,
Markdown structure, scoring, security policy, or reference graphs require semantic
validation.

## 26. Out of scope

MCF does not define:

- generated HTML, CSS, JavaScript, or compiler output;
- visual themes or interaction design;
- learner accounts or identity;
- stored responses, progress, attempts, or grades;
- classrooms, rosters, gradebooks, or institutional roles;
- deadlines assigned to particular learners or cohorts;
- analytics, recommendations, notifications, or payments;
- certificates or badges;
- synchronization or cloud storage;
- AI tutor behavior;
- execution of program code; or
- accessibility conformance of a particular rendered application.

MCF carries portable author intent. Implementations control delivery and operations.

## 27. Expression language

Figures, models, manipulative checks, and `expression` and `matrix` questions use one
small expression language. It is bounded, total, and deterministic. It has no strings,
assignment, input, output, randomness, clock, or access to the host. An implementation
MUST NOT pass expression source to a host-language evaluator, and MUST resolve names
only against the tables in this section, never against properties of a host object
(`constructor` and `toString` are ordinary unknown names).

### 27.1 Values and types

There are two types: *number*, an IEEE 754 binary64 value, and *boolean*. Every numeric
result is either a finite binary64 value or the single value *undefined*. Booleans are
never undefined.

Types are checked before evaluation. An expression whose types do not fit is invalid
(`MCF_EXPRESSION_INVALID`); it never fails at evaluation time.

### 27.2 Lexical rules

Whitespace is space, tab, CR, and LF; it separates tokens and is otherwise ignored. All
other characters outside the token set are errors.

```ebnf
number   = ( digits, [ ".", [ digits ] ] | ".", digits ), [ exponent ] ;
exponent = ( "e" | "E" ), [ "+" | "-" ], digits ;
digits   = digit, { digit } ;
name     = letter, { letter | digit | "_" } ;
letter   = "A".."Z" | "a".."z" ;
operator = "+" | "-" | "*" | "/" | "^" | "(" | ")" | ","
         | "<=" | ">=" | "==" | "!=" | "<" | ">" ;
```

The longest token is taken. An `e` or `E` after a number belongs to the number only when
a complete `exponent` follows; so `2e3` is one number, while `2e` is the number `2`
followed by the name `e`. A number literal MUST be finite. Names are case-sensitive and
at most 32 characters long.

The words `and`, `or`, `not`, `if`, `true`, `false`, `sum`, `product`, `count`, `cell`,
`pi`, `e`, and every function name in Section 27.5 are *reserved*. A reserved word
cannot be declared as a parameter, definition, argument, state, dataset, column, index,
or variable.

### 27.3 Grammar

```ebnf
expression  = conjunction, { "or", conjunction } ;
conjunction = negation, { "and", negation } ;
negation    = "not", negation | comparison ;
comparison  = additive, [ relation, additive ] ;
relation    = "<" | "<=" | ">" | ">=" | "==" | "!=" ;
additive    = term, { ( "+" | "-" ), term } ;
term        = unary, { ( "*" | "/" ), unary } ;
unary       = ( "-" | "+" ), unary | power ;
power       = primary, [ "^", exponentpart ] ;
exponentpart = ( "-" | "+" ), exponentpart | power ;
primary     = number | name | call | "(", expression, ")" ;
call        = name, "(", expression, { ",", expression }, ")" ;
```

From tightest to loosest: `^` (right associative), unary `-` and `+`, `*` and `/`
(left), `+` and `-` (left), one comparison (not associative: `a < b < c` is invalid),
`not`, `and`, `or`. Therefore `-x^2` is `-(x^2)`, `2^3^2` is `2^(3^2)`, `2^-1` is `0.5`,
and `a*-b` is valid. There is no implicit multiplication in authored source.

### 27.4 Names and scope

A name in call position MUST be `if`, `sum`, `product`, `count`, `cell`, a function in
Section 27.5, or an author-defined function with the same number of arguments. A name
elsewhere MUST be `pi`, `e`, `true`, `false`, or a value visible at that place. Naming a
function without calling it is invalid.

Scoping is lexical. A local name (function argument, `sum`/`product` index, mark
variable, repeat index, dataset column in a `data` mark) hides a figure-level name or an
outer local name with the same spelling, also a dataset: with an index `d`, `count(d)`
is invalid. The column in `cell` is looked up in the dataset and hides nothing. The
enclosing field defines the visible names; Section 28.4 lists them.

### 27.5 Functions

All functions take and return numbers. Angles are in radians.

| Function | Result |
|---|---|
| `sin` `cos` `tan` `asin` `acos` `atan` `sinh` `cosh` `tanh` | the usual functions |
| `sec(x)` `csc(x)` `cot(x)` | `1/cos(x)`, `1/sin(x)`, `cos(x)/sin(x)` |
| `atan2(y, x)` | the IEEE 754 `atan2`; `atan2(0, 0)` is `0` |
| `exp` `ln` `log10` `log2` `sqrt` `cbrt` | as named; `cbrt(-8)` is `-2` |
| `abs(x)` `sign(x)` | `sign` is `-1`, `0`, or `1` |
| `floor` `ceil` `trunc` | rounding down, up, toward zero |
| `round(x)` | with `r = trunc(x)`: `r + sign(x)` if `abs(x - r) >= 0.5`, else `r` (half away from zero) |
| `min(a, b, ...)` `max(a, b, ...)` | two or more arguments |
| `mod(a, b)` | floored remainder: let `r` be the exact IEEE remainder truncated toward zero (C `fmod`); if `r != 0` and `r` and `b` have different signs, `r + b`; else `r` |
| `hypot(a, b)` | `sqrt(a^2 + b^2)` without intermediate overflow |
| `clamp(x, a, b)` | `min(max(x, a), b)` |

`log` is not defined, because its base differs between fields. A diagnostic for it
SHOULD suggest `ln` and `log10`.

Special forms:

- `if(c, a, b)`: `c` is boolean; `a` and `b` have the same type, which is the type of
  the result. Only the chosen branch is evaluated.
- `sum(i, from, to, body)` and `product(i, from, to, body)`: `i` is a name, visible only
  in `body`. `from` and `to` are evaluated once and MUST be integers (a value that is
  undefined, not an integer, or of magnitude above 2^53 makes the result undefined).
  `body` is evaluated for `i = from, from+1, ..., to` and accumulated in that order
  starting from `0` (or `1`). When `to < from`, the result is `0` (or `1`). More than
  10,000 terms makes the result undefined.
- `count(d)`: the number of rows of dataset `d`.
- `cell(d, c, i)`: the value in column `c` of row `i` of dataset `d`; the first row is
  `1`. `d` and `c` are written as bare names. A missing cell or an `i` that is not the
  number of an existing row gives undefined.

### 27.6 Evaluation

`+ - * /` are the IEEE 754 binary64 operations with round-to-nearest-even. `a ^ b` is
IEEE `pow`: `0^0` is `1`, and a negative base with a non-integer exponent is undefined.
Each operation is rounded on its own; a compiler that fuses `a*b + c` into one operation
SHOULD be told not to. Operands are evaluated left to right. `and` and `or` stop as soon
as the result is known.

Undefined values follow four rules:

1. an operation or function whose mathematical or IEEE result is not a finite number
   (division by zero, `sqrt(-1)`, `ln(0)`, overflow) is undefined;
2. every arithmetic operation, function, `sum`, or `product` with an undefined operand
   or term is undefined, including `0 * undefined` and `min`;
3. every comparison with an undefined operand is `false`, including `!=`; and
4. `if` is undefined only when the chosen branch is.

Underflow to zero or a subnormal value is a normal result. Transcendental functions may
differ between libraries in the last digits. Two numeric results *agree* in conformance
tests when `abs(a - b) <= 1e-12 + 1e-9 * abs(b)`, unless a test states another
tolerance.

### 27.7 Size and work

One expression is at most 2,000 characters and 500 nodes, with at most 64 simultaneously
open parentheses. A node is a number, a name, a unary, binary, or comparison operator,
`and`, `or`, `not`, or a call; parentheses are not nodes. The declared index of `sum`
and the bare names in `count` and `cell` are not nodes.

Evaluating a node costs one operation each time it is evaluated, including inside loops
and called functions. A definition without arguments is evaluated once for given values
of the parameters, `t`, and states, as an evaluation of its own; naming it costs one
operation. One evaluation of one expression has a budget of 1,000,000 operations;
exceeding it gives undefined. Because implementations may simplify or cache, the budget
is a floor for acceptance and a ceiling only in order of magnitude: an implementation
MUST evaluate everything whose cost is within the budget and MUST stop before four times
the budget.

### 27.8 Expressions typed by learners

Responses to `expression` and `matrix` questions use the same language with these
changes, which never apply to authored source:

1. before lexing, `−` (U+2212) becomes `-`; `×`, `·`, and `⋅` become `*`; `÷` becomes
   `/`; and `π` becomes `pi` surrounded by spaces;
2. juxtaposition multiplies. In the grammar, `term` becomes

   ```ebnf
   term       = unary, { ( "*" | "/" ), unary | juxtaposed } ;
   juxtaposed = power ;   (* only when its first token is a name or "(" *)
   ```

   so juxtaposition has the same precedence and associativity as `*`: `2x^2` is
   `2*(x^2)`, `1/2x` is `(1/2)*x`, and `x 2` is an error;
3. a name followed by `(` is a call when it is a function name or special form; when it
   is a variable or constant, the parenthesis is a juxtaposed factor, so `x(x+1)` is
   `x*(x+1)`; and
4. the result MUST be a number.

Names are not split: `xy` is one unknown name. A response that does not parse, has an
unknown name, or breaks a limit is *invalid*, not wrong: the reader MUST tell the
learner what is wrong and MUST NOT count it as an incorrect attempt. A reader SHOULD
show the learner how it understood the expression, because of cases such as `1/2x`.

## 28. Interactive figures

A `mcf-figure` fence contains one YAML mapping. It describes a diagram, graph, or
simulation as data: named quantities, relations between them, and views that draw them.
A figure is not a program, and its source never says how a control looks.

````markdown
```mcf-figure
id: spring
title: "A mass on a spring"
description: >-
  Position of a mass on a spring against time. A stiffer spring makes it
  oscillate faster; more damping makes the swings die out sooner.
parameters:
  - {id: k, label: "Spring constant $k$", unit: N/m, value: 10, minimum: 1, maximum: 50, step: 1}
  - {id: c, label: "Damping $c$", unit: kg/s, value: 0.5, minimum: 0, maximum: 5, step: 0.1}
definitions:
  - {id: omega, expression: "sqrt(k)", label: "Angular frequency", unit: rad/s}
model:
  time: {end: 10, step: 0.01, unit: s}
  state:
    - {id: x, initial: 0.1, rate: "v", label: Position, unit: m}
    - {id: v, initial: 0, rate: "-k*x - c*v", label: Velocity, unit: m/s}
views:
  - type: plot
    x: {label: Time, unit: s, minimum: 0, maximum: 10}
    y: {label: Position, unit: m, minimum: -0.12, maximum: 0.12}
    marks:
      - {type: trajectory, x: "t", y: "x"}
observations: [omega]
fallback:
  image: assets/images/spring.svg
```
````

A fence may occur in the body of any activity type.

### 28.1 Figure fields

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | local ID | required | unique among the figures and steps blocks of the lesson |
| `description` | plain text | required | what is shown and what changing it does; the text alternative of the figure |
| `views` | list of views | required | one or more views, in reading order (Section 29) |
| `title` | rich | none | |
| `caption` | rich | none | |
| `parameters` | list | none | adjustable inputs (Section 28.2) |
| `definitions` | list | none | named expressions and functions (Section 28.3) |
| `datasets` | list | none | tables of numbers (Section 28.5) |
| `model` | mapping | none | a simulation (Section 30) |
| `observations` | list | none | live readouts (Section 28.6) |
| `fallback` | mapping | none | static alternative (Section 28.7) |
| `extensions` | extensions | none | Section 19 |

"Rich" means rich content under Section 12. "Plain text" is shown as written, with no
Markdown. The IDs of parameters, definitions, datasets, and states are *names* (Section
27.2), not local IDs; they share one namespace and MUST be unique in the figure. In a
figure with a model, the name `t` is the model time and cannot be declared at figure
level.

Wherever a table says *numeric expression*, the value is a YAML number or a string
containing an expression of type number. *Boolean expression* is a YAML boolean or a
string containing an expression of type boolean. A *point* is a list of two numeric
expressions (three in a `space` view).

A list or string that is present is not empty unless this document says otherwise.
`description` is written for someone who cannot see the figure. Every figure SHOULD
have a `fallback`; it appears in print, in readers without interactive support, and in
1.1 output.

### 28.2 Parameters

| Field | Type | Default | Applies to |
|---|---|---|---|
| `id` | name | required | all |
| `label` | rich | required | all |
| `type` | `number`, `boolean`, `choice` | `number` | all |
| `value` | number, or boolean for `boolean` | required | initial value |
| `unit` | plain text | none | `number`, `choice` |
| `minimum`, `maximum` | numbers | required | `number`; `minimum < maximum` |
| `step` | number above 0 | `(maximum - minimum) / 100` | `number`; at most `maximum - minimum` |
| `choices` | list of `{value, label}` | required | `choice`; at least two, distinct numeric values |

A parameter of type `boolean` is a boolean in expressions; the other two are numbers.
`value` MUST be within `minimum` and `maximum`, or equal to one of the choice values.

The *settable values* of a `number` parameter are its authored `value`,
`minimum + k*step` for integers `k >= 0` while below `maximum`, and `maximum`. A control
moves between settable values. A reader that accepts a typed or dragged number takes the
nearest settable value (the lower of two equally near). An authored number counts as
settable when it is within `1e-9 * (maximum - minimum)` of a settable value, so that
decimal fractions work; by the same tolerance, a multiple of `step` just below `maximum`
is `maximum`. A program that restores a saved state or shows the figure of a worked
example MAY set any value within the range. Authors SHOULD compare a parameter with a
tolerance, not with `==`, unless it is a choice or steps through integers.

A `choice` value is a number so that it can be used in expressions, for example
`if(shape == 1, x^2, x^3)`.

### 28.3 Definitions

| Field | Type | Default |
|---|---|---|
| `id` | name | required |
| `expression` | expression of either type, or a YAML number or boolean | required |
| `arguments` | list of 1 to 8 distinct names | none |
| `label` | rich | the `id` |
| `unit` | plain text | none |

A definition with `arguments` is a function of numbers; without them it is a value. An
expression may use only definitions that come *before* it in the list, so recursion is
impossible.

A definition is *time-dependent* when it uses `t`, a state, or a time-dependent
definition.

### 28.4 Names visible in each field

| Field | Visible in addition to parameters, datasets, and definitions |
|---|---|
| `definitions[].expression` | only *earlier* definitions; its own arguments; with a model, `t` and states |
| `model.state[].initial` | nothing more, and time-dependent definitions are *not* visible |
| `model.state[].rate`, `next`; `model.stop` | `t` and states |
| `observations`, circuit components | with a model, `t` and states |
| any field of a mark or a `table` view | with a model, `t` and states; plus the repeat index and the mark variable where Section 29 says so |

In a mark, `t`, states, and time-dependent definitions have their values at the time
cursor (Section 30.4), except in a `trajectory` mark.

### 28.5 Datasets

A dataset has an `id` (name), `columns` (one or more distinct names), and exactly one
of:

- `rows`: a list of rows, each with one entry per column. An entry is a number, or
  `null` for a missing value; or
- `source`: a packaged CSV file, as a package path (Section 5.2) or `asset:ID`.

The CSV profile is deliberately small: UTF-8 without a byte-order mark, LF or CRLF,
fields separated by commas, no quoting (a `"` anywhere is an error). Spaces and tabs
around a field are ignored. The first line is the header. Every name in `columns` MUST
occur exactly once in the header; other columns are ignored and may contain anything.
Every line has as many fields as the header; empty lines at the end are ignored. A field
in a declared column is empty (missing) or an optional `+` or `-` followed by a finite
`number` as in Section 27.2. A file with only a header has no rows.

`columns` is required even with `source`, so that expressions can be checked without
opening the file.

### 28.6 Observations

An observation is a live readout. It is either a string naming a numeric parameter,
state, argument-free definition, or `t`, whose label and unit it takes; or a mapping. A
string naming anything else, such as a boolean parameter, a definition whose value is a
boolean, or a function, is an unresolved reference (Section 37.1, stage 4).

| Field | Type | Default |
|---|---|---|
| `expression` | numeric expression | required |
| `label` | rich | required |
| `unit` | plain text | none |

A reader shows label, value, and unit. An undefined value is shown as the word or sign
the reader uses for "undefined", never as `NaN`, `0`, or an empty space. A reader SHOULD
round what it shows to a few significant digits, so that `0.1 + 0.2` reads `0.3`;
rounding never enters a calculation.

### 28.7 Fallback

`fallback` has at least one of:

- `image`: a packaged image, as a package path or `asset:ID`. The figure's `description`
  is its text alternative;
- `text`: rich content; and
- `table`: `columns`, a non-empty list of rich strings, and `rows`, a non-empty list of
  rows with the same length whose entries are numbers or rich strings.

Unlike images in rich content, which are resolved from the lesson file, paths in figure
fields are always package paths.

### 28.8 Label text

Text drawn inside a view (`label` on an axis, tick, mark, edge, or component; `text` on
a mark or flow node) is *label text*: plain Unicode text with subscripts and
superscripts, because Markdown and TeX cannot be required inside every drawing surface.
A character is a Unicode code point.

```ebnf
labeltext = { script | escape | character } ;
script    = ( "_" | "^" ), ( "{", { escape | plain }, "}" | single ) ;
escape    = "\", ( "_" | "^" | "{" | "}" | "\" ) ;
plain     = any character except "}" and "\" ;
single    = any character except "{" "}" "_" "^" "\" and whitespace ;
character = any character ;
```

`_` starts a subscript and `^` a superscript: `v_0`, `x^2`, `v_{max}`, `10^{-3}`.
Without braces a script is exactly one character, so `v_max` has the subscript `m`. An
`_`, `^`, or `\` that starts no valid `script` or `escape` is that literal character.
Label text has no errors. Scripts do not nest. The parsed form is a list of runs
`{text, script}` with `script` one of `base`, `sub`, `sup`. An empty script (`_{}`)
gives no run, neighbouring `base` characters form one run, and each script is a run of
its own.

## 29. Views

Every view has `type` and MAY have `id` (a local ID unique in the figure), `title`
(rich), and `description` (plain text). Types are `plot`, `diagram`, `space`, `flow`,
`timeline`, `circuit`, and `table`. A reader may place views side by side when there is
room; their order is the reading order.

Authors never give colours, sizes, or fonts. `series`, `emphasis`, `line`, and `fill`
carry meaning; the reader maps them to a palette that is legible in its themes and
distinguishable without colour.

### 29.1 `plot` and `diagram`

A `plot` has `x` and `y` axes; a `diagram` has the same plane without axes, for
geometry, free-body diagrams, and annotated illustrations. Shapes are sets of points in
the units of the axes: with unequal scales a `circle` looks like an ellipse, and on a
`log` axis a `line` or `segment` is bent.

| Field | View | Type | Default |
|---|---|---|---|
| `x`, `y` | `plot` | axis | required |
| `aspect` | `plot` | `fill` or `equal` (one unit has the same length on both axes; no effect with a `log` axis) | `fill` |
| `extent` | `diagram` | `{x: [min, max], y: [min, max]}`, numbers, `min < max`; always equal aspect | required |
| `marks` | both | list of marks | required, at least one |

Axis fields: `minimum` and `maximum` (required numbers, `minimum < maximum`), `label`
(label text), `unit` (plain text), `scale` (`linear` or `log`, default `linear`; `log`
requires `minimum > 0`), `grid` (boolean, default `true`), and `ticks`: a number above 0
giving the spacing of ticks at its integer multiples (linear axes only), or a list of
`{value, label}`; by default the reader chooses ticks.

Marks are drawn in list order, later ones on top. Every mark has `type` and these common
fields:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | local ID | none | unique in the view |
| `label` | label text | none | name of the mark, shown at it or in a legend |
| `value` | numeric expression | none | shown after the label as "label = value unit"; requires `label` or `text` |
| `unit` | plain text | none | unit of `value` |
| `detail` | rich | none | shown when the learner activates the mark: an interactive label |
| `when` | boolean expression | `true` | the mark exists only while true |
| `repeat` | `{index, from, to}` | none | bounded copies |
| `series` | integer 1 to 6 | `1` | marks of one series belong together |
| `line` | `solid`, `dashed`, `dotted` | `solid` | |
| `emphasis` | `normal`, `strong`, `muted` | `normal` | |
| `fill` | boolean | `false` | closed shapes only: `polygon`, `circle`, `ellipse`, `rectangle` |

`repeat` draws one copy for each integer value of the name `index` from `from` to `to`
(numeric expressions, evaluated once; if one is not an integer of magnitude at most
2^53, nothing is drawn). The index is visible in every expression of the mark except
`from` and `to`. For each copy `when` is evaluated first; if it is false, nothing else
is. A copy with an undefined coordinate is not drawn.

Mark types, with their own fields:

| Type | Fields (required unless a default is shown) |
|---|---|
| `function` | `expression`; `variable` (name, `x`); `domain` ([a, b], the horizontal extent). Draws `y = expression` |
| `parametric` | `x`, `y`; `variable` (name); `domain` [a, b] |
| `area` | `expression`; `to` (numeric expression, `0`); `variable` (`x`); `domain` (the horizontal extent). Region between the two curves; `to` may use the variable |
| `contour` | `expression` in `x` and `y`; `levels`, 1 to 20 increasing numbers. Level curves |
| `vector_field` | `x`, `y`: components at the point (`x`, `y`); `columns` (2 to 40, `15`); `rows` (2 to 40, `11`); `length` (`proportional` or `uniform`, `proportional`) |
| `data` | `dataset`; `x`, `y`; `as` (`points`, `line`, `bars`; `points`). One item per row |
| `trajectory` | `x`, `y`. The path of the model run up to the time cursor (requires `model`) |
| `point` | `x`, `y`; `drag` (list of `x` and/or `y`, none) |
| `segment`, `arrow` | `from`, `to`: points |
| `line` | exactly one of `x`, `y`, or `through` (point) with `slope`. Unbounded straight line |
| `polyline` | `points`, at least 2 |
| `polygon` | `points`, at least 3; closed |
| `circle` | `center` (point), `radius` |
| `ellipse` | `center`, `rx`, `ry`; `rotation` (`0`) |
| `arc` | `center`, `radius`, `start`, `end`: from angle `start`, counterclockwise when `end > start` |
| `rectangle` | `from`, `to`: opposite corners |
| `angle` | `vertex`, `from`, `to`: points. The angle turned counterclockwise from the ray through `from` to the ray through `to` |
| `text` | `at` (point), `text` (label text); `align` (`start`, `middle`, `end`; `middle`) |
| `image` | `source` (package path or `asset:ID`); `from`, `to`: opposite corners |

Coordinates are in the plane's own units, `y` upward, angles in radians counterclockwise
from the positive `x` direction. A negative radius counts as an undefined coordinate.

In `function`, `parametric`, and `area`, the variable is visible in `expression`, `to`,
`x`, and `y`, and in no other field. In `contour` and `vector_field` the names `x` and
`y` are the point; both need linear axes. In `data`, the dataset's column names are
visible in `x` and `y` and stand for the values of the current row, so `y: "ln(c)"`
linearizes a column. In `trajectory`, `x` and `y` are evaluated at every grid time from
the start to the cursor. `value` and `when` see only the names of Section 28.4 and the
repeat index.

`drag` makes a point a control. For each listed axis, that coordinate MUST be the bare
name of a `number` parameter; dragging sets the parameter to the settable value nearest
the pointer. The parameter keeps its ordinary control as well.

*Drawing hints (informative).* Sample curves at 200 or more places, more where they
bend, and break them where a sample is undefined or where a jump is larger than the
view. Sample contours on a grid of at least 60 by 40. Place vector-field arrows at the
centres of `columns` by `rows` equal cells, `x_i = xmin + (i + 0.5)*(xmax -
xmin)/columns`, and scale proportional lengths so that the longest fits its cell. Clip
to the view.

### 29.2 `space`

A three-dimensional view with right-handed axes, `z` up, in orthographic projection.
`x`, `y`, and `z` are axes with only `minimum`, `maximum`, `label`, and `unit`. `camera`
is `{azimuth, elevation}` in degrees, defaults `-60` and `30`, elevation from `-90` to
`90`: the direction from which the scene is seen first. `marks` is required. A learner
can turn the scene.

Common mark fields are as in Section 29.1; `fill` applies to `polygon`. Types:

| Type | Fields |
|---|---|
| `surface` | `expression` in `x` and `y`, giving `z`; `domain` (`{x: [a, b], y: [a, b]}` of numeric expressions, default the axes) |
| `curve` | `x`, `y`, `z`; `variable`; `domain` [a, b] |
| `trajectory` | `x`, `y`, `z` |
| `point` | `x`, `y`, `z` |
| `segment`, `arrow` | `from`, `to`: points with three coordinates |
| `polygon` | `points`, at least 3 |
| `text` | `at`, `text` |

*Projection (informative).* With azimuth `a` and elevation `h`, a point has screen
coordinates `right = -x*sin(a) + y*cos(a)` and `up = -x*sin(h)*cos(a) - y*sin(h)*sin(a)
+ z*cos(h)`.

### 29.3 `flow`

A graph of boxes and arrows: flowcharts, concept maps, argument maps, causal chains.

- `direction`: `down` (default) or `right`;
- `nodes`: one or more of `{id, text}` with optional `shape` (`process` default,
  `decision`, `terminal`, `data`), `series`, `emphasis`, and `detail`. `id` is a local
  ID, unique in the view; and
- `edges`: a list, possibly empty, of `{from, to}` with optional `label` and `line`.
  `from` and `to` are node IDs; loops and parallel edges are allowed.

The graph is the meaning. Position is the reader's, so text SHOULD NOT say "above" or
"left"; node order is the reading order.

### 29.4 `timeline`

- `events`: one or more of `{id, date, title}` with exactly one of `at` (a number) or
  `range` (`{from, to}`, numbers, `from < to`), and optional `detail` and `series`. `id`
  is a local ID, unique in the view; `date` is plain text for people ("c. 340 BCE");
  `title` is label text; and
- `unit`: optional plain text naming the numeric axis ("year").

Numbers only fix the scale and position; earlier is smaller. Events are read in authored
order, which SHOULD be chronological.

### 29.5 `circuit`

`components` is a list of one or more components on an integer grid. A position is
`[column, row]` with integers from 0 to 100; columns go right and rows go **down**.

| Field | Type | Default |
|---|---|---|
| `type` | `wire`, `resistor`, `capacitor`, `inductor`, `battery`, `source`, `current_source`, `lamp`, `switch`, `diode`, `ammeter`, `voltmeter`, `ground`, `node` | required |
| `from`, `to` | positions that differ in exactly one coordinate | required, except `ground` and `node` |
| `at` | position | required for `ground` and `node`, and only there |
| `closed` | boolean expression | required for `switch`, and only there |
| `id` | local ID, unique in the view | none |
| `label` | label text | none |
| `value`, `unit` | as for marks; `value` requires `label` | none |
| `detail` | rich | none |
| `series`, `emphasis` | as for marks | `1`, `normal` |

Components connect where their ends share a position; crossing wires without a shared
end do not connect. A battery, source, or current source drives conventional current out
of its `to` end, so `to` is the positive terminal; a diode conducts from `from` to `to`.
MCF does not solve circuits: the author's definitions or model give the values.

### 29.6 `table`

A table of computed values. `columns` is a list of one or more `{label, expression}`
with optional `unit`; `label` is rich, `expression` numeric. `repeat`, as in Section
29.1, is required and makes one row for each value of the index.

## 30. Simulations

`model` turns a figure into a simulation. A run is a pure function of the parameters,
computed on a fixed time grid that starts at 0. Playing a simulation moves a cursor over
a finished run; it never changes the result.

| Field | Type | Default |
|---|---|---|
| `time.end` | number above 0 | required |
| `time.step` | number above 0 | required |
| `time.unit` | plain text | none |
| `time.label` | rich | `Time` in the reader's language |
| `time.cursor` | number from 0 to `end` | `0` |
| `state` | list of states | required, at least one |
| `stop` | boolean expression | never |

A state has `id` (name), `initial` (numeric expression), exactly one of `rate` or `next`
(numeric expression), and optional `label` (rich, default the `id`) and `unit`. Either
every state has `rate` (continuous model) or every state has `next` (discrete model).

### 30.1 Grid

Here and in Section 30.4, `round` is the function of Section 27.5. Let `h = step` and
`N = round(end / step)`. `abs(N*step - end) <= 1e-9 * end` MUST hold
and `N` MUST be at least 1. Grid time `n` is `t_n = n*h`, computed as that product, for
`n = 0..N`.

### 30.2 Computing a run

1. At `n = 0` every state has the value of its `initial`.
2. If any state is undefined at grid point `n`, the run ends at point `n - 1` with
   status `undefined`.
3. Otherwise point `n` belongs to the run. If `stop` is true there, the run ends at `n`
   with status `stopped`. `stop` is also tested at `n = 0`.
4. If `n = N`, the run ends with status `complete`. Otherwise compute point `n + 1`.

For a discrete model, every `next` is evaluated with `t = t_n` and the states at point
`n`; all states then change together.

For a continuous model, let `y` be the vector of states and `f(t, y)` the vector of
`rate` values. The method is the classical fourth-order Runge-Kutta method, computed for
each state in exactly this form:

```text
k1 = f(t_n,       y)
k2 = f(t_n + h/2, y + (h/2)*k1)
k3 = f(t_n + h/2, y + (h/2)*k2)
k4 = f(t_n + h,   y + h*k3)
y_next = y + (h/6)*(k1 + 2*k2 + 2*k3 + k4)      (sum taken left to right)
```

Time-dependent definitions are evaluated anew at each stage from that stage's `t` and
`y`. An undefined value in any stage makes the next point undefined.

The normative result is the result of this method on this grid, not the exact solution
of the differential equation. Implementations agree on a run when status and number of
points are equal and every state agrees within `1e-9 + 1e-7 * abs(value)`, unless a test
states another tolerance. Authors choose `step` small enough for their model; halving it
and comparing is the usual check.

### 30.3 Work

A run has at most 20,000 steps. Its budget is 10,000,000 operations, counted as in
Section 27.7 over all rates, stop tests, and time-dependent definitions; each of these
definitions counts once per stage in which it is used. A run that
exceeds the budget is not shown; the reader shows the fallback and says why.

### 30.4 Time cursor

The cursor is a point of the run. It starts at point `round(cursor / step)`, or at the
last point if the run is shorter. When a parameter changes, the run is recomputed and
the cursor keeps the number that was asked for, again limited to the last point: after a
shorter run, a longer one returns to it. In all fields other than
those of `model` and `trajectory`, `t`, states, and time-dependent definitions have
their values at the cursor. If the run has no points, they are undefined.

The *end state* of a figure gives them their values at the last point of the run
instead. It is used to evaluate `manipulative` questions.

## 31. Worked examples

A `mcf-steps` fence contains a worked example that a learner can open one step at a
time.

| Field | Type | Default |
|---|---|---|
| `id` | local ID | required; unique among figures and steps blocks of the lesson |
| `title` | rich | required |
| `steps` | list, at least one | required |
| `introduction`, `conclusion` | rich | none |
| `extensions` | extensions | none |

Each step has:

| Field | Type | Default |
|---|---|---|
| `id` | local ID, unique in the block | required |
| `content` | rich | required |
| `title` | rich | none |
| `hint` | rich | none |
| `check` | question object | none |
| `figure` | `{id, set}` | none |

A `check` asks the learner something before the next step. It is a question object of
any type with evaluation `automatic`. Its `id` shares the namespace of the lesson's
question IDs. It is formative: it MUST NOT have `points` or `required`, does not belong
to the activity's questions, never affects a score, pool, or completion, and cannot be
the target of a completion condition.

`figure.id` names a figure in the same lesson and `set` maps some of its parameters to
values they accept: of the right type and within range or equal to a choice, not
necessarily settable by stepping. A reader that supports the figure offers to show it
with those values.

A reader that supports `steps` MUST let the learner reveal steps one at a time and MUST
offer a control that shows all of them. No answer to a check may block the next step.
Other readers and print show every step in full and at once, with the answers of checks
and their explanations.

## 32. Responses and evaluation

MCF does not define how responses are stored. For testing and exchange between
components, it defines the JSON value of a response and the result of evaluating it.

### 32.1 Response values

`null` means unanswered for every type.

| Type | Response |
|---|---|
| `multiple_choice` | option ID |
| `multiple_select` | list of distinct option IDs; `[]` is unanswered |
| `true_false` | `true` or `false` |
| `numeric` | number, or `{"value": number, "unit": string}`; `unit` optional |
| `short_answer`, `essay`, `open_response`, `code` | string; one with only whitespace is unanswered |
| `matching` | object from premise ID to response ID; missing premises are unmatched; `{}` is unanswered |
| `ordering` | list of distinct item IDs; missing items are misplaced; `[]` is unanswered |
| `expression` | string (Section 27.8); one with only whitespace is unanswered |
| `matrix` | list of rows of the authored shape; an entry is a number, a string containing a learner expression without variables, or `null`; all `null` is unanswered |
| `manipulative` | object from parameter ID to number or boolean; missing parameters have their authored `value` |
| `observation` | list of rows, each an object from column ID to number, string, or `null`; `[]` is unanswered |

A value of another shape, an unknown or repeated ID, a repeated response in `matching`
without `reuse_responses`, an expression that does not parse, or a parameter value
outside its range is an *invalid* response.

### 32.2 Result

| Field | Value |
|---|---|
| `status` | `correct`, `partial`, `incorrect`, `complete`, `incomplete`, `unanswered`, `invalid`, `pending`, or `ungraded` |
| `fraction` | 0 if unanswered; the earned share from 0 to 1 for automatic evaluation; otherwise `null` |
| `feedback` | list of authored feedback strings, possibly empty |

`unanswered` and `invalid` apply first, in every evaluation mode, and have no feedback.
Then the mode decides:

- `automatic`: `fraction` as in Section 14; `correct` when it is 1, `incorrect` when it
  is 0, otherwise `partial`. Earned points are `fraction * points`;
- `manual`: `pending`;
- `completion`: `complete` or `incomplete`; and
- `ungraded`: `ungraded`.

`feedback` contains, in this order: the `feedback` of each selected option in option
order; for `matching`, that of each chosen response in premise order; for
`manipulative`, that of each unsatisfied check in order; and the matching feedback case,
if any (Section 14.15). Feedback on premises and ordering items belongs to the item
itself and is shown with it.

An `invalid` response MUST NOT be recorded as an attempt.

### 32.3 Comparing numbers

A *tolerance* is a non-negative number (absolute) or a mapping with `absolute` and/or
`relative`. A value `r` matches an expected value `a` when `abs(r - a) <= absolute` or
`abs(r - a) <= relative * abs(a)`; a missing test does not succeed by itself, and exact
equality always matches.

These tests are exact in decimal: every number, computed ones too, stands for the
shortest decimal that reads back as the same binary64 value (what ECMAScript writes for
it), and the difference and product are not rounded. So 1.01 is within 1% of 1, although
the binary64 difference is slightly more than 0.01.

For `numeric` the default is exact equality, as in 1.1. For `expression` and `matrix`,
whose answers are computed, the default is `{absolute: 1e-9, relative: 1e-6}`; an
authored tolerance replaces it entirely.

### 32.4 Comparing expressions

An `expression` answer is compared with a response numerically at fixed points.

With no variables there is one *candidate point*. Otherwise there are 32, numbered
`k = 1..32`. For the variable in position `j` (from 1), let `p_j` be the `j`-th prime
(2, 3, 5, 7, 11, 13, 17, 19) and

```text
u = m - floor(m)   where   m = 0.5 + k*sqrt(p_j)
real variable:      value = minimum + (maximum - minimum)*u
integer variable:   value = minimum + floor((maximum - minimum + 1)*u)
```

A candidate is *usable* when the authored answer is defined there. The question is
invalid (`MCF_QUESTION_FIELDS_INVALID`) with fewer than 8 usable points, or, without
variables, if the answer is undefined.

- `equivalence: exact`: the response is correct when at every usable point it is defined
  and matches the answer (Section 32.3).
- `equivalence: constant`: let `c` be response minus answer at the first usable point.
  The response is correct when at every usable point it is defined and response minus
  `c` matches the answer. If `C` is not one of the variables, a response may use the
  name `C`, whose value is 0: a learner may write "`x^2 + C`".

Sampling cannot prove an identity, but expressions of the size used in teaching that
agree at 32 scattered points and are not equal are not a practical concern. It does not
judge form: `(x+1)^2` is a correct answer to "expand $(x+1)^2$". Authors SHOULD ask such
questions in another way, for example for coefficients with `matrix`.

## 33. Feature detection, negotiation, and fallback

### 33.1 Feature function

The features used by a lesson are a function of its source. Take all question objects
(in fences, checks, and those referenced banks that are at hand) and all figures, and
collect:

- `question_types`: the `type` of every question; and
- `features`: `figure` if there is a figure; `figure.T` for the type `T` of every view;
  `figure.model` if a figure has `model`; `figure.data` if a figure has `datasets`;
  `steps` if there is a steps block; and `feedback_cases` if a question has that field.

Each list is sorted by code point and has no duplicates. The features of a package are
the union over its lessons and questions. These are the names used in capability
declarations (Section 20). Nothing about features is written in the package.

### 33.2 Fallback

A reader that does not support a feature MUST NOT drop the block silently. It processes
each block on its own:

1. A figure whose features are all supported is shown interactively.
2. Otherwise the reader shows the figure's `title`, fallback image (with the description
   as its text alternative), `description`, fallback table, fallback text, and
   `caption`, SHOULD keep this order, and reports `MCF_FEATURE_FALLBACK` with the figure
   ID. It MAY still show those views that it supports.
3. A steps block falls back to all its parts printed in order, and is reported likewise.
4. A question of an unsupported type is shown with its prompt, the note that it cannot
   be answered here, and, where the reader shows explanations, its answer and
   explanation. Its status is `pending`, never `incorrect`, and `MCF_FEATURE_FALLBACK`
   is reported.
5. A question that needs an unsupported figure (`manipulative`, or `observation` whose
   columns record from it) is treated as in rule 4.
6. Unsupported `feedback_cases`, or a figure that cannot be shown beside another question,
   need no report: the question keeps its meaning and its score.

The same rules apply when scripting is off, when a limit stops an evaluation, and in
print.

`MCF_FEATURE_FALLBACK` is informational: the package is valid.

## 34. Interactive reader requirements

An interactive reader renders every view type and satisfies all of the following.

1. **Controls.** Every parameter has a visible control with its label, current value,
   and unit. Each works with a keyboard alone and with a single pointer without dragging
   (for example a slider with step buttons or a number field), whether or not the
   parameter can also be dragged in a view. Pointer targets are at least 24 by 24 CSS
   pixels and SHOULD be 44 by 44.
2. **Reset.** One control returns all parameters, the cursor, and any camera to their
   authored state.
3. **Time.** Nothing moves until the learner starts it. A simulation has play, pause,
   single step forward and back, reset, and a scrubber operable by keyboard. Under a
   reduced-motion preference there is no continuous motion: play moves in a few discrete
   steps or shows the end of the run, and all states stay reachable.
4. **Text alternative.** The description is available to assistive technology as the
   figure's description, and sighted learners can read it. Labels, node text, event
   text, and details are real text, not only drawn shapes.
5. **Data alternative.** For every `plot` and for a model, the learner can open a table of
   the plotted values at the current parameters; a selection of evenly spaced values is
   enough for curves, runs, and fields. `flow`, `timeline`, and `circuit` views have an
   equivalent list form. A `diagram` or `space` view relies on descriptions and details.
   A static page that shows the fallback needs none of these.
6. **Announcements.** After a parameter changes, the new value and the observations are
   announced politely once the change settles, never once per animation frame.
7. **Not colour alone.** `series` differ also in dash, marker, pattern, or a direct
   label. Text and essential graphics meet the contrast requirements of WCAG 2.2 AA in
   every theme.
8. **Activation.** Marks, nodes, events, and components with `detail` are focusable and
   open with Enter, Space, click, or tap; the detail can be dismissed and stays open
   until then.
9. **Camera.** A `space` view can be turned with the keyboard and with buttons or a
   single pointer without dragging.
10. **Failure.** When scripting is unavailable, a limit is reached, or evaluation fails,
    the fallback is shown with the reason. An undefined value leaves a gap or an
    "undefined" readout; it does not hide the rest of the figure.
11. **Print.** Print shows the fallback, or the views at their current state, with the
    description.
12. **Narrow screens.** At a width of 320 CSS pixels, and with text enlarged to 200%,
    the page does not scroll sideways. A view that would become illegible may scroll
    inside its own region, also with the keyboard.

Learner changes to a figure are learner state: they are never written into the package.

## 35. Canonical limits

These limits bound the work that untrusted source can demand. A validator applying the
canonical profile reports `MCF_FIGURE_LIMIT_EXCEEDED` for anything above them. An
implementation MAY enforce stricter limits only as a policy rejection
(`MCF_SECURITY_POLICY_REJECTED`), never as a source error. The same values are in
`conformance/1.2/limits.yaml`.

| Limit | Value |
|---|---|
| bytes in one `mcf-figure` or `mcf-steps` fence (UTF-8) | 262,144 |
| figures and steps blocks in one lesson, together | 64 |
| parameters / definitions / datasets / observations in one figure | 24 / 64 / 8 / 24 |
| choices in one parameter | 24 |
| dataset columns / rows in all datasets of a figure together | 32 / 10,000 |
| bytes in one CSV file | 4,194,304 |
| views in a figure / marks in a view | 8 / 100 |
| ticks on one axis: length of the list, or `(maximum - minimum) / ticks` | 100 |
| copies made by one `repeat` | 500 |
| mark copies in one view, all marks together | 2,000 |
| points in a `polyline` or `polygon` | 200 |
| nodes / edges in a `flow` | 100 / 200 |
| events in a `timeline` | 200 |
| components in a `circuit` | 200 |
| columns in a `table` view | 12 |
| states in a model / steps in a run | 24 / 20,000 |
| operations in a run | 10,000,000 |
| characters / nodes / open parentheses in an expression | 2,000 / 500 / 64 |
| terms in one `sum` or `product` | 10,000 |
| operations in one evaluation of an expression | 1,000,000 |
| steps in a steps block | 50 |
| `feedback_cases` in a question | 20 |
| `variables` in an `expression` question | 8 |
| rows / columns in a `matrix` answer | 20 / 20 |
| checks in a `manipulative` / columns in an `observation` | 20 / 12 |

Limits that depend on values (copies, terms, operations) are checked by a validator in
the *initial evaluation*: the authored parameter values, the run, every argument-free
definition and observation at the initial cursor, and every `repeat`. At other parameter
values they apply when the figure is used: a `sum`, `product`, or expression over its
limit is undefined, a `repeat` over its limit draws nothing, and the reader tells the
learner that a limit was reached.

These limits do not bound the total. A validator that bounds its whole work reports a
policy rejection. A reader MUST bound the work of drawing a figure once, which depends
on how densely it samples. The bound is for all views of the figure together, SHOULD be
at least 10,000,000 operations, as for a run, and reaching it is treated like any other
limit. What a reader counts as one operation of drawing is its own choice.

## 36. Writing 1.1 from 1.2 (downlevel)

A writer MAY offer to convert a 1.2-rc.1 package into a 1.1 package for readers that do
not support 1.2. The result is an ordinary valid 1.1 package. It loses interaction and
automatic scoring, never text. It MUST be requested explicitly and MUST come with a
report. An implementation that offers it MUST do it as follows.

### 36.1 Package

`mcf` becomes `"1.1"`. IDs, order, metadata, assets, and all files are kept. Every
lesson body and question bank is converted as below; Markdown and questions not
mentioned are kept as they are. YAML may be written anew with the same decoded value,
and MUST be where a reader of the YAML 1.2 core schema would decode it differently
(`True`, `0x1F`). The report has one entry per changed object, in the order of the
output (lessons as the package declares them): file, object ID, object type, and what
was lost, in words for people. Extensions of figures and steps go with their block and
are named there. Because the content differs, a writer SHOULD ask for a new package
`version` before publishing.

Conversions produce Markdown *paragraph blocks* joined by one blank line, also from the
text before and after them. Parts that are empty or only whitespace are omitted. Further
lines of a list item are indented by two spaces. "Rich" values are inserted as they are,
without trailing whitespace. Plain text (descriptions, units, short answers, `language`)
is inserted without whitespace at its start and end, with each other run of whitespace
turned into one space, and with a backslash before each of
`` \ ` * _ [ ] < > $ # | ~ & ``. Numbers are written as ECMAScript's
`Number.prototype.toString` writes them. The English words below are the defaults; a
writer MAY use the package language. If an inserted line outside a code fence would be
exactly a container marker of Section 10, its first `:` is written `&#58;`. A code fence
that inserted rich content leaves open is closed. The same two rules hold for the
`prompt` of a question when blocks are added after it (Section 36.4). A code block that
a 1.1 reader could take for a question, that is, one whose info string starts with
`mcf-` and that is not an MCF fence of this version, gets the info string `text`, in
inserted and in authored Markdown and in such a prompt. CommonMark decides what a code
block is: text in an HTML block or comment that only looks like one is kept.

### 36.2 Figures

A figure is replaced by these blocks:

1. `**title**`;
2. with `fallback.image`: `![description](path)`, the path being relative to the lesson
   file, or the `asset:ID` as authored, and in angle brackets if it contains whitespace
   or a parenthesis. A writer that can draw the figure MAY add an SVG of its initial
   state as a new file under `assets/` and use that when there is no image;
3. without an image: the description as a paragraph;
4. `fallback.table` as a pipe table: each row, the header included, is written
   `| a | b |`, the separator has `---` for every column, each `|` in a cell is written
   `\|`, and a line break in a cell becomes one space;
5. `fallback.text`; and
6. `caption`.

### 36.3 Steps

`**title**`; `introduction`; then for step number *n*: `**Step n: title**`, or
`**Step n**` without a title; `content`; `*Hint:* hint`; and for a check
`*Check:* prompt`, a bullet list of its options (or, for `matching`, premises and
responses; for `ordering`, items) as `- text`, `*Answer:* answer`, and its
`explanation`; finally `conclusion`. A step's `figure` is dropped.

The *answer text* is: for choices, the texts of the correct options in option order
joined by `; `; for `true_false`, `True` or `False`; for `numeric`, the number and unit;
for `short_answer`, the first accepted answer; for `matching`, `premise → response`
pairs joined by `; `; for `ordering`, the item texts joined by ` → `; for `expression`,
the authored string in a code span; for `matrix`, the rows in a code span as
`[a, b; c, d]`; and for `manipulative`, `name = value` pairs joined by `, ` in parameter
order.

### 36.4 Questions

`feedback_cases` and `figure` are removed from every question. A question that had only
those changes is otherwise unchanged. The new types become:

| 1.2 type | 1.1 question |
|---|---|
| `expression`, `matrix`, `manipulative` | `open_response` with `points: 0`. `explanation` is `**Answer:** answer text`, a blank line, and the original explanation |
| `observation` | `open_response` with `points: 0`. The prompt is followed by the block `*Record:*` and a bullet list of the column labels, each with its unit in parentheses |
| `code` | `essay` with the same `evaluation`, default `manual`. The prompt is followed by `*Language:* language`, the `starter` in a fenced code block, and `*Tests:*` with a bullet per test: description, then `` input `…` `` if present and `` expected `…` ``, joined by `; `. `explanation` is `**Solution:**`, the `solution` in a fenced code block, and the original explanation |

`id`, `prompt`, `hint`, `required`, `points` (for `code`), `learning_outcomes`, and
`extensions` are kept. A code span uses one backtick more than the longest run of
backticks in its text, and a code block at least three and one more than that run; a
code span whose text begins or ends with a backtick or a space has a space added at each
side. In test strings a line break is written `\n`, and an empty string `(empty)`,
without a code span.

The learner checks these answers themselves. They are never graded automatically, so a
1.1 reader cannot mark a right answer wrong.

### 36.5 Consequences for completion

If a converted `expression`, `matrix`, or `manipulative` question is the target of a
`passed` condition, the requirement becomes `answered` and `minimum_score` is removed.
If an assessment or practice activity no longer has any question (referenced bank
questions included) with points above 0 and automatic or manual evaluation, its
`passing_score` is removed and `passed` conditions on it become `attempted`. A
referenced question that is not at hand counts as having them. These changes are in the
report.

## 37. Diagnostics added in 1.2

The catalog is `conformance/1.2/error-codes.yaml`; it contains every 1.1 code unchanged
and adds:

| Code | Severity | Reported when |
|---|---|---|
| `MCF_FIGURE_YAML_INVALID` | error | a figure fence is not one YAML mapping under Section 4 (repeated keys included) |
| `MCF_FIGURE_VIEW_UNSUPPORTED` | error | a view `type`, or a mark `type` for that view, is not defined in Section 29 |
| `MCF_FIGURE_FIELDS_INVALID` | error | a figure has a missing, unknown, wrongly typed, or contradictory field, outside `model` and `datasets` |
| `MCF_MODEL_INVALID` | error | the same inside `model`; the grid rule of Section 30.1 fails; or a state is undefined at `n = 0` with the authored values |
| `MCF_DATASET_INVALID` | error | the same inside `datasets`, or a CSV file breaks the profile of Section 28.5 |
| `MCF_FIGURE_REFERENCE_UNRESOLVED` | error | a figure ID, node ID, dataset name, observation name, or parameter name used as a reference does not exist (Section 37.1) |
| `MCF_FIGURE_LIMIT_EXCEEDED` | error | a limit of Section 35 is exceeded, also in steps, questions, and expressions |
| `MCF_EXPRESSION_INVALID` | error | an authored expression, wherever it occurs, has a syntax, name, arity, or type fault |
| `MCF_STEPS_INVALID` | error | a steps fence is not one YAML mapping, or has invalid fields, or a check has a type or field that Section 31 does not allow, or `set` has an unacceptable value |
| `MCF_FEATURE_FALLBACK` | info | a reader showed a fallback instead of a supported interaction (Section 33.2) |

### 37.1 One code for one fault

Each fault has one code. A validator reports every independent fault it can find, but
not the consequences of one it has already reported (a reference to a figure, for
example, while the ID of a figure in the lesson is missing or cannot be read; or an
observation that names a definition without arguments, while any name of the figure is
repeated). For each
figure or steps block it works in this order and stops at the end of a stage that found
a fault in that block:

1. *Size and syntax.* Fence size (`MCF_FIGURE_LIMIT_EXCEEDED`), then YAML
   (`MCF_FIGURE_YAML_INVALID`, `MCF_STEPS_INVALID`).
2. *Types.* Unknown view and mark types (`MCF_FIGURE_VIEW_UNSUPPORTED`), the empty string
   included. A type that is missing or no string is a fault of shape.
3. *Shape.* Fields, as described by the schemas and the rules of Sections 28 to 31 that
   need no other object: `MCF_MODEL_INVALID` inside `model`, `MCF_DATASET_INVALID`
   inside `datasets`, `MCF_STEPS_INVALID` in a steps block, otherwise
   `MCF_FIGURE_FIELDS_INVALID`. The value of `model` or `datasets` itself counts
   as inside. An invalid or reserved name is a shape fault of the place where it is
   declared, and a `drag` coordinate that names no number parameter one of its mark. Rules
   that compare fields are applied to every part (parameter, dataset, `time` of the
   model, view, or fallback) that the schema accepts, also when another part is refused.
   Too many items is always `MCF_FIGURE_LIMIT_EXCEEDED`.
4. *Identity and references.* Repeated IDs and names (`MCF_ID_DUPLICATE`), unsafe paths
   and missing files (`MCF_PATH_INVALID`, `MCF_PATH_TRAVERSAL`, `MCF_FILE_MISSING`,
   `MCF_ASSET_REFERENCE_UNRESOLVED`), CSV content (`MCF_DATASET_INVALID`), and
   `MCF_FIGURE_REFERENCE_UNRESOLVED`. Whether an observation names a boolean definition
   belongs here, unless the expression of that definition is itself at fault.
5. *Expressions.* `MCF_EXPRESSION_INVALID`, or `MCF_FIGURE_LIMIT_EXCEEDED` for size. An
   unknown name inside an expression is always `MCF_EXPRESSION_INVALID`, also for
   datasets and columns in `count` and `cell`.
6. *Initial evaluation.* `MCF_MODEL_INVALID` and `MCF_FIGURE_LIMIT_EXCEEDED` (Section
   35).

A question follows the same order with its own codes. Each of these is one stage:
`MCF_QUESTION_YAML_INVALID`;
`MCF_QUESTION_TYPE_UNSUPPORTED`; shape, `MCF_QUESTION_FIELDS_INVALID`, or, as in 1.1,
`MCF_ID_INVALID` for a question ID that is a string without the form of Section 5.1;
identity and references (a missing figure or a parameter that the figure does not have
is `MCF_FIGURE_REFERENCE_UNRESOLVED`); an `answer` value that a parameter cannot take
(`MCF_QUESTION_FIELDS_INVALID`); `MCF_EXPRESSION_INVALID`; and last the rules that need
evaluation, which are `MCF_QUESTION_FIELDS_INVALID`: too few usable points, an undefined
entry of a matrix, a feedback case that matches the answer, a manipulative `answer` that
fails a check, and an initial state that already satisfies every check. A zero with a
relative tolerance alone is a fault of shape in `numeric`, and in `matrix` one that
needs evaluation, also when the entry is a number.

`MCF_ID_INVALID` is only for the ID of the question itself. Another ID inside it (of an
option, premise, response, item, variable, or column) and a `figure` without the form
of an ID are faults of fields. The rules that compare fields are applied when the schema
accepts everything except the question's ID and the length of a list, so a wrong ID, a
list that is too long, and a ragged matrix are three faults, and all are reported.

If the figure that a question or step uses has a fault of stages 1 to 3, nothing that
needs the figure is tested. After a later fault, the names and values in `answer` and
`set` still are, but not the expressions of the question and what needs evaluation.

## Appendix A. Normalized blocks (informative)

Compilers can be compared through one common form of an activity body. Beside whatever
else an implementation produces, an activity has `blocks`, an ordered list:

```yaml
- {kind: markdown, content: "..."}
- {kind: question, id: q1}
- {kind: question_ref, bank: org.example.bank, question: limit-001}
- {kind: figure, figure: {...}}
- {kind: steps, steps: {...}}
```

`figure` and `steps` are the decoded YAML mappings as authored, without added defaults.
A `markdown` block has the body lines between two MCF fences joined by LF, without
leading and trailing blank lines; one that would be empty is left out. Everything that
is not a top-level `mcf-question`, `mcf-question-ref`, `mcf-figure`, or `mcf-steps`
fence is part of a `markdown` block, including other code fences. Questions themselves
stay in the activity's `questions` list, and questions inside steps stay in their step.

## Appendix B. Reserved names (informative summary)

`and or not if true false sum product count cell pi e sin cos tan sec csc cot asin acos
atan atan2 sinh cosh tanh exp ln log10 log2 sqrt cbrt abs sign floor ceil round trunc
min max mod hypot clamp`
