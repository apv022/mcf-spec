# Review of the candidate 1.2-rc.1

2026-12-29. The reviewer did not write the candidate. Basis: the text, schemas, cases, and showcase at `5ff3dd5`; the questions of three independent implementations
(mcf-go, mcf-npm, mcf-python); about 110 probe lessons run through all three and the reference checker; and the suite, before and after. Not normative.

Cases: 701 before, 791 after. Every row below says what was done; "case" names are in `conformance/1.2`.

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

## Verdict

The candidate is implementable: three implementations were written from the text, and on 686 comparable results of the corrected suite each differs only in the 10 to 14 that this review changed or found.
**Not ready for a stable 1.2.** What is missing, in this order:

1. The three implementations follow the corrections (list: `changes-for-implementers.md`, handed over with this review) and pass all 791 cases, mcf-npm without the endless loop. Then the comparison with damaged packages is run again.
2. The interactive reader class rests on one runtime, which mcf-go and mcf-python reuse. Section 34 has no second, independent implementation and no written test procedure. Either gets one, or the class stays marked as provisional.
3. One course by an author who did not write the format, and one check of the figures with a screen reader by a person. Nothing in the repositories records either.
4. Theoria opens a 1.2 course, hosted or for Sol. A format that no reader for learners opens should not be frozen.
5. Release work: the version string `1.2`, the text in `spec/`, TeX and PDF, the website, and the decision whether Section 36 stays in the text.
