# Audit of the MCF 1.1 text, schemas, and suite

What a careful implementer has to guess, or finds in two versions. Nothing here changes MCF 1.1. The column "1.2-rc.1" says
where the candidate settles the point; every settlement keeps valid 1.1 packages valid. "Erratum" marks an
editorial correction that could be made to the 1.1 text if the maintainer wishes.

Checked against: `spec/MCF.md`, `schemas/1.1`, `conformance/`, `scripts/check_conformance.py`, and the behavior of `mcf-npm`
and `mcf-python` at the time of writing (read only).

## A. Contradictions

| # | Finding | 1.2-rc.1 |
|---|---|---|
| A1 | Section 5.2 forbids `..` in package paths, but every example of an image in Section 12 uses `../../../assets/...`, and Section 5.2 does not say that it applies only to YAML fields. | Section 5.2: YAML paths and rich-content targets are different things. Erratum. |
| A2 | Section 20 tells partial implementations not to claim a class, but the capability schema requires at least one entry in `conformance`. An honest partial implementation cannot publish a valid document. | Schema allows an empty list. |
| A3 | Section 19 calls the diagnostic for an unknown optional extension "informational"; the catalog lists it under `warnings`, and there is no list of `info` codes. | The code stays where it is; the 1.2 catalog adds an `info` group. |
| A4 | Section 14.7 splits words at punctuation, so `don't` is two words. `mcf-npm` splits at whitespace only. It also counts an unfinished last sentence, which the text does not. Results differ between implementations that both follow "the spec". The suite has no counting case, so nothing detects it. | Section 14.7 is rewritten step by step with the 1.1 meaning; `conformance/1.2/text-cases.yaml` has cases. |
| A5 | The suite requires a question with a repeated YAML key to give some code, but not which: `MCF_YAML_DUPLICATE_KEY` (its meaning fits) or `MCF_QUESTION_YAML_INVALID` (the fence is not valid YAML). The reference runner gives the second for fences and the first for files. | Section 37 states it for figures: the code of the fence. |

## B. Gaps that change results

| # | Finding | 1.2-rc.1 |
|---|---|---|
| B1 | "The YAML 1.2 data model" does not say which scalars are numbers. YAML 1.1 libraries read `010` as 8, `1:30` as 90, `1_000` as 1000, and `1e-3` as a string. The reference runner itself uses such a library. | Section 4 gives the exact patterns; cases in `text-cases.yaml`. |
| B2 | Response values are not defined. For `true_false` the JavaScript reader stores the strings `"true"` and `"false"`; a scoring test cannot be shared. | Section 32.1. |
| B3 | Markdown syntax characters to be removed before counting are not listed. | Section 14.7. |
| B4 | It is not said whether `keywords` without `minimum_keywords` requires all, one, or none. Implementations require all. | Section 14.7: all. |
| B5 | Keywords of several words: compared how? | Section 14.7: consecutive words. |
| B6 | Short-answer normalization has no order of steps and no definition of case-insensitive comparison (lower-casing and case folding differ for `ß`) or of whitespace. | Section 14.5. |
| B7 | A numeric response without a unit, when the question has one, is neither accepted nor refused. | Section 14.4: judged by its number. |
| B8 | `passed` has no meaning when neither `minimum_score` nor `passing_score` exists, and it is not said which wins when both do. | Section 17: the larger of those defined, else 1. |
| B9 | Whether `ungraded` and `completion` questions count in an activity's score, given that they have the default `points: 1`. Implementations leave them out. | Section 15: they do not count. |
| B10 | An optional question (`required: false`) that was not answered: `mcf-npm` leaves it out of the denominator. The formula in Section 15 has no such exception. | Not settled; the formula stands. Left open, because either choice would change the reported score of some reader. |
| B11 | Partial answers to `matching` and `ordering`: scored or refused? | Section 32.1: missing entries are wrong, repeated ones invalid. |

## C. Gaps in the grammar of a lesson

| # | Finding | 1.2-rc.1 |
|---|---|---|
| C1 | Only "fenced blocks" are mentioned: are `~~~mcf-question`, indented fences, fences in lists and quotes questions? | Section 10, rule 12. |
| C2 | A documentation example such as a four-backtick block that *shows* a question fence: the reference runner parses the inner fence as a question, because it does not track outer fences when it collects questions. | Rule 12 and a lesson case; the 1.1 runner is unchanged. |
| C3 | The runner reports `MCF_ACTIVITY_NESTED` for a `:::mcf-activity` line inside a code block, which rule 11 recommends as the way to write one. | The 1.2 checker does not. |
| C4 | `$5 and $10` may become a formula. No rule for a literal dollar sign, or for math inside code spans. | Section 12 (escape, precedence, and a recommendation). |
| C5 | A comment outside activities may contain a container marker; the grammar does not say that comments are recognized first. | Not changed. Readers seen so far recognize the comment first. |

## D. Schema, prose, and suite

| # | Finding | 1.2-rc.1 |
|---|---|---|
| D1 | `question_pool_size` counts "questions in the activity". The runner ignores referenced bank questions. | The 1.2 checker counts them. |
| D2 | `mcf-question-ref` fences are not looked at by the runner; a malformed one passes. | Checked against its schema. |
| D3 | `learning_outcomes` of a question are "local outcome IDs", but no rule or code covers one that does not resolve. | Not changed; adding an error could make a valid 1.1 package invalid. |
| D4 | `learning_outcomes`, `prerequisites`, and `relationships` may be empty lists in chapters and lessons but not in manifests. | Not changed. |
| D5 | `cover` and paths in rich content are not checked for existence by the runner, although Section 5.2 makes a missing file an error. | Not changed. |
| D6 | An unsafe path gives both `MCF_SCHEMA_INVALID` and a path code. The suite accepts supersets, so two implementations may report different sets for one fault. | New cases state exact sets; one code per fault (Section 37.1). |
| D7 | Several diagnostic triggers in the suite do not run the real path (for example `policy` and `package_set` probes only map an input to a code). They prove that a code exists, not that an implementation detects the fault. | New triggers are real packages, lessons, or figures. |
| D8 | A lesson without any activity is invalid by the grammar, but has no code of its own. | The checker uses `MCF_LESSON_FRONTMATTER_INVALID` as the nearest one; a better code would need a new version of the catalog. |

## E. Small editorial errata proposed for 1.1

- Section 14.7, step 5: "compare keywords using Unicode case folding" applies to response words as well.
- Section 14.7, step 6: "a non-empty run" should read "a run that contains a character other than whitespace"; otherwise `. .` has a sentence.
- Section 13: say that `MCF_QUESTION_YAML_INVALID` includes repeated keys.
- Section 20: `conformance` may be empty for partial implementations (needs a schema change, so not purely editorial).
- Section 23: mention that `info` is a severity without a code in the 1.1 catalog.

## F. Found by the independent implementations of 1.2

Notes only; 1.1 keeps its meaning.

- Section 4: whether core tags (`!!str`) are "custom" is open. mcf-python 1.1.0 refuses them, the others do not. 1.2 allows them.
- Section 14.4: the arithmetic of a tolerance is not stated. In binary64 `abs(1.01 - 1) <= 0.01` is false. 1.2 compares exactly in decimal. mcf-go and mcf-npm use that for 1.1 questions too, which the 1.1 text permits.
- Section 10: a `~~~mcf-question` block, or one in a list or comment, may be a question for one 1.1 reader and text for another (C1). A writer of 1.1 should avoid both.
- Section 17 and 15: whether an activity with a pending manual evaluation can be passed is open. In 1.2 it cannot.
- Section 20 and 24: no canonical limit for the nesting of YAML is given, although Section 22 demands one. 1.2 names a depth that must be accepted.
