# Review of the candidate 1.2-rc.1

2026-12-29. The reviewer did not write the candidate. Basis: the text, schemas, cases, and showcase at `5ff3dd5`; the questions of three independent implementations
(mcf-go, mcf-npm, mcf-python); about 110 probe lessons run through all three and the reference checker; and the suite, before and after. Not normative.

Cases: 701 before, 791 after (808 after the second round, below). Every row below says what was done; "case" names are in `conformance/1.2`.

## Findings of the review

Ranked by the harm they could do.

| # | Finding | Resolution |
|---|---|---|
| 1 | **Endless loop.** `repeat` had no bound on the size of its limits, only on their distance. With `from: 1e300, to: 1e300` a counting loop never ends; mcf-npm hangs, in the validator and in the browser. | 29.1: a limit above 2^53 in magnitude counts as no integer, as in `sum`. Cases `repeat-with-huge-bounds`, `repeat-with-huge-bounds-draws-nothing`. |
| 2 | **Unlimited ticks.** `ticks: 0.001` on an axis from 0 to 1000 asks for a million labels and grid lines. Every other count had a limit. | Limit of 100 ticks on one axis (35). Three cases. |
| 3 | **Drawing work.** The limits bound single evaluations, not a drawing: 100 marks with 500 copies, each a curve of 200 samples with 10,000 terms, are within all of them. Feedback cases were unlimited, and each costs 32 evaluations. | 35: a reader must bound the work of one drawing, with a recommended floor; 20 feedback cases. A validator that bounds its total time reports a policy rejection. |
| 4 | **Injection.** The text covered labels, but not SVG files (scripts, external references), TeX commands that make links or load files, active link schemes in rich content, or text that a spreadsheet reads as a formula. "The same caution as any other file" is no rule. | 22: four concrete rules. Label text, units, and names were already covered. |
| 5 | **A wrong statement about compatibility.** "Every valid 1.1 package becomes valid 1.2 with one exception" was false: `True`, `0x1F`, and `0o17` change from boolean or number to string. | 2: second exception. 36.1: such scalars are quoted on the way back. |
| 6 | **Undefined feedback cases.** A case with the answer `1/0` has no usable point, so "correct at every usable point" is true for any response, and the feedback would be shown to everyone. | 14.15: such a case is invalid. Two cases. |
| 7 | **Rules that cannot be met.** A circuit of 100 columns or a flow of 100 nodes does not fit on 320 pixels legibly. A contour plot has no sensible complete table. `diagram` and `space` had no data alternative and no word about it. | 34, items 5 and 12: scrolling inside the view's own region, a selection of values, and what `diagram` and `space` rely on. |
| 8 | **MUSTs nobody can test.** A description "MUST make sense"; a range "MUST" avoid breaks of the domain, which sampling cannot find. | Now advice (28.1, 14.10). The other untestable MUSTs (never use a host evaluator, reader behaviour) are design and accessibility requirements; 24.7 is checked by hand. |
| 9 | **The reference checker disagreed with its own text** in nine places: fences in comments, HTML blocks, and list items; missing files in rich content; the cursor at a half step (Python rounds to even); question IDs; `!!binary`; integers beyond binary64; local names over datasets and functions; `language: "c#"` of a code question taken for a language tag; stopping after the schema. All three implementations were right in the first two. | Checker corrected, one case each. CommonMark now decides what a fence is (new development dependency `markdown-it-py`). |
| 10 | "Nobody can claim conformance", but a capability document may list classes. | Status: a class there is a claim about this candidate only. |
| 11 | `aspect: equal` with a log axis, circles on unequal axes, characters of label text (UTF-16 or code points), numbers beyond binary64, what `round` is in 30.1, nesting of YAML, core tags such as `!!str`: not said. | One sentence each (29.1, 28.8, 4, 30.1). A nesting of 32 must be accepted. |
| 12 | Partial scoring of a `manipulative` gives credit for a check that holds before the learner does anything. Three questions of the showcase did. | Advice in 14.12; showcase corrected. |

**Considered and left alone.** *Section 36* (conversion to 1.1) is long for something optional. It stays, because it is the only way for a 1.1 reader to show 1.2 courses and all implementations agree on it almost
byte for byte; it could become a separate document in a stable release. *`fallback.table`* overlaps with tables in `fallback.text`, but tables in Markdown are only recommended.
*A `table` view needs a `repeat`* even for one row: observations serve that purpose. *The sign of zero* follows IEEE 754 and shows only in `atan2`. *Nothing was added as a feature.*

## Questions of the implementers

| Question | Settled as |
|---|---|
| go 1, python 1: `.inf` | Not a number and invalid. Cases for `.inf`, `+.INF`, `.NaN`, `1e999` |
| go 2, 3, 4, 5, 9; python 9, 10, 11, 12, 16: conversion to 1.1 | 36.1 and 36.4 say each. New lesson `odd.mcf` in the fixture. An empty test string is `(empty)`: the implementations wrote two different things that both read as nothing |
| go 6: what is tested when the figure has a fault | Shape faults: nothing. Later faults: names and values, not expressions (37.1). Five cases |
| go 7: zero with a relative tolerance alone | Shape in `numeric`; last stage in `matrix`, for numbers too (three of four agreed). Three cases |
| go 8, python 8: arithmetic of tolerances | Exact in decimal, for every type (32.3). 1.01 is within 1% of 1. mcf-npm did it already. Four cases |
| go 10: pending questions | 17: their points count as available, and nothing is passed while a needed evaluation is pending |
| go 11, python 17: static pages | 34.5: need no list form. 31: they show answers of checks at once |
| go 12, npm 2: order and repeated text | 33.2 SHOULD use the order of 36.2. The showcase no longer repeats descriptions in fallbacks |
| python 2: an invalid question ID | `MCF_ID_INVALID` if it is a string, otherwise a fault of fields. In figures and steps a fault of shape. Four cases |
| python 3: several faults | Rules that compare fields run on every part that the schema accepts. Two cases |
| python 4, 5, 6, 7 | `model` and `datasets` themselves count as inside; `drag` is shape; no report for a reference to a figure without a readable ID; an empty `type` is unknown, a missing one a fault of fields. Eight cases |
| python 13: banks that are not at hand | Count as giving a score (36.5) |
| python 14, 15: the report | `lost` is free text and names lost extensions; tests compare file, object, and type |
| runtime 1: cost of definitions | Naming one costs 1; it is an evaluation of its own (27.7). Two cases |
| runtime 2: last settable value | A multiple within the tolerance of the maximum is the maximum (28.2) |
| runtime 3: cursor after a shorter run | The requested number is kept (30.4) |
| runtime 4: a local name like a dataset | Hides it (27.4). Cases for datasets, functions, and columns |
| npm 1: values set by a host | Any value in range (28.2) |
| npm 3: formulas under a strict policy | 22 asks for safe TeX. The output form (MathML or other) is the reader's choice |
| npm 4: `µ`, `Ω` in formulas | Showcase corrected; it compiles without warnings |
| COMPARISON, last digits | Allowed by 27.6; no change |

A CSV file with only a header: all three accepted it and the checker did not. It has no rows (28.5).

## The showcase, read as a teacher

All claims with numbers were recomputed. Corrected: the best throwing angle for strong drag (36°, not 35°, and the values are flat there); a sentence that suggested that plants take carbon from the soil; three questions that
gave half the points without an action; "read from the bottom up" and "the lower half", which depend on a layout that is the reader's; the dates in the description of the timeline;
a titration curve that ended before the axis; pH = p$K_a$ at the half-way point stated without its limit (it fails below about p$K_a$ 3, and the figure now shows it); a flat repetition of descriptions in fallbacks.
Physics, chemistry, and mathematics are otherwise right, and the feedback answers real mistakes. Every view type and every new question type occurs in a lesson that needs it. `area` and `arc` were missing and now mark the exact area and the turn of an arrow;
the marks `polyline` and `image` occur only in the cases, because no lesson needs them.

## Second round (2026-12-30): eleven open points

Found while the three implementations followed the corrected text. Every point has one reading now. "Case" names are in `conformance/1.2`; downlevel means the lesson `adjacent.mcf` of the fixture.

| # | Point | Settled as | Tested by | Changed |
|---|---|---|---|---|
| 1 | Code for a wrong option, premise, or item ID, and a wrong `figure` | 37.1: fault of fields; `MCF_ID_INVALID` is for the question's own ID | 4 question cases | nothing |
| 2 | Faults beside a wrong question ID or a list over its limit | 37.1: rules that compare fields still run; repeated IDs are a later stage | 4 question cases | checker |
| 3 | `time` beside a refused state | 37.1: `time` is a part of its own, if the schema accepts it | 2 figure cases | checker, mcf-go |
| 4 | Missing file, unknown name, and impossible value in `answer` | 37.1: files and names are one stage, values the next | 2 lesson cases | checker, mcf-go |
| 5 | Observation of a boolean or repeated definition | 28.6, 37.1: unresolved reference of stage 4; not tested for definitions while a name is repeated or the definition is at fault | 5 figure cases | checker, mcf-go, mcf-npm |
| 6 | Prompt that leaves a fence open before added blocks | 36.1: closed, and markers written `&#58;`, as in inserted content | downlevel | checker |
| 7 | Text in an HTML comment that looks like a question fence | 36.1: kept, because CommonMark sees no code block there | downlevel | checker, mcf-go |
| 8 | "Enough backticks" | 36.4: one more than the longest run | downlevel | nothing |
| 9 | Spaces at the ends of plain text | 36.1: dropped | downlevel | mcf-go, mcf-npm |
| 10 | YAML nested deeper than 32 | 4: the reader's own policy; 64 and 100 both conform | not testable as one result | nothing |
| 11 | Bound of one drawing | 35: for all views of a figure together | not in the suite | nothing |

The fixture also found a defect in mcf-python (an MCF fence without a blank line beside it lost its opening line in 1.1 output) and that the checker reported lessons by file name instead of package order. Both are fixed.

One consequence of point 7: a 1.1 reader that works line by line (mcf-npm 1.1.0, mcf-go for 1.1 packages) shows a question that an author commented out, as it does in a package written as 1.1.

## Verdict

2026-12-30, text and cases at `ce1e649`. **It stays a candidate. Not ready for a stable 1.2.**

What holds: `make check` passes with 808 candidate cases. mcf-go, mcf-npm, and mcf-python were written from the text and give the expected result in all 704 results that can be compared
through one interface. On 2 x 5,262 packages, most of them damaged at random, they agree on validity, features, error codes, 11,575 judged answers, and the converted 1.1 files. Of 24,000 random expressions, 4 differ, in badly conditioned
values that Section 27.6 leaves open (`docs/COMPARISON.md` in mcf-go). A reader for learners opens 1.2 courses: Theoria, hosted and for Sol, on its branch `feature/mcf-1.2`, not deployed. It uses the same figure runtime.

What is missing for a stable 1.2, all of it:

1. **The interactive reader class rests on one runtime** (mcf-npm's, which mcf-go, mcf-python, and Theoria reuse). It needs a second, independent interactive reader, or a written test procedure for Sections 33 and 34 that somebody has carried out.
2. **A check of the figures with a screen reader by a person.** None is recorded.
3. **A course by an author who did not write the format.** All 1.2 courses so far come from the people who wrote it.
4. **The owner's decision** to make it stable, including whether Section 36 stays in the text.
5. **Release work:** the version string `1.2`, the text in `spec/`, TeX and PDF, and the website.
