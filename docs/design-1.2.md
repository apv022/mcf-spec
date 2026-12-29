# Design of MCF 1.2 (candidate 1.2-rc.1)

Why the candidate looks as it does. The text to implement is `versions/1.2-rc.1/spec/MCF.md`; this file is not normative.

## Goal and test

Interactive engineering, science, mathematics, and humanities courses in portable source: no code, no network, no learner data in a
package, and something useful on paper. For every feature the question was: *can three teams write it from the text and get the same numbers?* A feature that needed a
page of special cases was simplified or dropped.

The result is two blocks (`mcf-figure`, `mcf-steps`), five question types, one expression language, and one integration method.

## Prior art

| Source | What it does | Taken | Left |
|---|---|---|---|
| [QTI 3](https://www.imsglobal.org/node/196951) with portable custom interactions | Interactions beyond the standard set are JavaScript modules in the package | Separation of response, evaluation, and presentation; a defined JSON form for responses | Code in packages. It moves trust, accessibility, and lifetime to every author |
| [H5P](https://h5p.org/semantics) | Content types are JavaScript libraries whose parameters follow a semantics file | Content as plain parameters that an editor can show as a form | The library that gives the parameters their meaning |
| [Numbas](https://docs.numbas.org.uk/en/latest/question/parts/mathematical-expression.html), [Open edX](https://docs.openedx.org/en/ulmo/educators/references/course_development/exercise_tools/math_expression_input_xml.html) | Compare formulas at sample points in an authored range, with a tolerance | The method and the authored range | Random points: two readers could disagree about one answer. Ours are fixed |
| [STACK](https://docs.stack-assessment.org/en/Authoring/Answer_Tests/Calculus/) | A computer algebra system; a special test for antiderivatives | Equality up to a constant; feedback for typical errors | Algebraic form ("is it factored?"). It needs a CAS |
| [Vega](https://vega.github.io/vega/usage/interpreter) | A small expression language, normally compiled to JavaScript functions; an interpreter was added for sites with a content security policy. [CVE-2025-26619](https://access.redhat.com/security/cve/CVE-2025-26619) let expressions reach functions they should not | Named definitions that all marks share | Compilation by the host. Names are looked up in fixed tables only, and the text says so |
| [JSXGraph](https://jsxgraph.uni-bayreuth.de/home/docs/accessibility) | Geometry with draggable points, focus, and arrow keys | A point as a control, always with an ordinary control as well | Free construction by script |
| [PreTeXt](https://pretextbook.org/doc/guide/html/overview-interactive.html) | One element for interactives, and a static version for print | A fallback in the source, not made at build time | Embedding of other systems |
| [Mermaid](https://mermaid.js.org/config/accessibility.html) | Text to flowcharts, with an accessible title and description | Meaning is the graph, layout is the reader's; the description is required here | A second syntax inside the block, and click handlers |
| [CircuiTikZ](https://github.com/Rmano/circuitikz) | Circuits as components between grid coordinates | Exactly that | Free drawing |
| [CSV on the Web](https://www.w3.org/TR/tabular-data-model/) | Metadata that makes CSV unambiguous | Declared columns | Dialects. One small profile is enough for numbers |
| [SBML test suite](https://sbml.org/software/sbml-test-suite/docs/evaluating-outputs) | Accepts a simulator's output when `abs(C - U) <= Ta + Tr*abs(C)` | This form of comparison | A free choice of solver: we fix the solver, so the tolerance can be small |
| [WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/dragging.html), [ARIA slider pattern](https://www.w3.org/WAI/ARIA/apg/patterns/slider/) | Dragging needs an alternative with a single pointer, and a keyboard alternative alone is not one | Section 34: every parameter has a control that works without dragging | |

GeoGebra, Desmos, PhET, TikZ, MyST, FMI, and Modelica were considered from general knowledge, without a source checked for this document. The first three confirmed that sliders bound to named
quantities are what teachers use. FMI and Modelica allow much richer models (events, algebraic loops) at a cost far above this format.

## Main decisions

**Declarative figures instead of embedded code.** Alternatives: sandboxed JavaScript, WebAssembly, or a reference to an external tool. Code is more powerful, but it
ages, cannot be checked for accessibility, cannot be printed, and makes every package a security question. The price is real: authors cannot build a new kind of widget. Extensions remain for that.

**An own expression language.** Alternatives: TeX input, MathJSON, a subset of JavaScript or Python. TeX is ambiguous; MathJSON is not pleasant to write; a subset of a host language invites `eval`, and its edge cases
(`%`, `**`, rounding) differ. The own grammar has twelve rules.

**`undefined` as one value.** NaN, infinities, and errors are merged. Comparisons with it are false, so conditions are always decided and booleans are never undefined. `x != 1/0` is false, which surprises programmers, but one rule is easier than two.

**A fixed solver.** The normative result of a simulation is the result of classical Runge-Kutta on the authored grid, not the exact solution. An adaptive solver would be more accurate and not reproducible. Consequence: the author chooses the step, and the text says how to
check it.

**Time cursor, not animation.** A run is computed first and then looked at. So it can be scrubbed with a keyboard, printed, and shown without motion.

**One code per fault, limits as data.** Limits are not in the JSON schemas, because then one fault would have two codes. They are in `limits.yaml`.

**Tolerances are exact in decimal.** A learner who types 1.01 for "1 within 1%" is right on paper, and binary64 says otherwise. Comparing the shortest decimals is a few lines in every language and gives the same result everywhere.

**CommonMark decides what a fence is.** A line-based rule would be easier for implementers, but a question in an HTML comment would then be live. All three implementations had a Markdown parser at hand.

**`mcf: "1.2-rc.1"`.** An exact string that a stable 1.2 will not accept, so that candidate packages cannot be misread later.

## Differences from the lead's design file

| Design | Candidate | Reason |
|---|---|---|
| `drag: {x: param, y: param}` | `drag: [x, y]`, and the coordinate must be the bare parameter name | The mapping repeated the coordinate and could contradict it |
| `manipulative`: `checks` | also a required `answer` | It proves that a solution exists, can be shown to the learner, and gives 1.1 output an answer |
| `manipulative` evaluated in "the figure" | in the *end state* of the run | "Land at 40 m" needs a defined time |
| `expression.form: any` | dropped | It had one value |
| `variables` always real | optional `integer: true` | Formulas such as $(-1)^n$ are undefined at almost all real points |
| `space` with `extent` | `x`, `y`, `z` as axes | Same form as in `plot`, and labels need a place |
| `line` through/angle | through/slope | Tangents are given by slopes; `tan` converts an angle |
| `contour`, `space` marks | `trajectory` in space added; `ticks` may be a list | Phase curves in space, and ticks at multiples of pi, cost nothing |
| `value` readouts on circuits | on every mark with a label | Same need in diagrams ("c^2 = 6.25") |
| Dataset access open | `count(d)` and `cell(d, column, i)` | Regression needs it; no new syntax |
| `columns` only for inline rows | required for CSV files too | Expressions can be checked without the file |
| `step()` | dropped | `if(x >= 0, 1, 0)`; and `step` is a natural name for a parameter |
| `sec`, `csc`, `cot` | added | Learners type them |
| `question.expression` as a feature ID | question types stay in `question_types`; `features` has the rest | The capability document already has both lists |
| `mcf_capabilities: "1.2"` | `"1.2-rc.1"` | Same reason as for packages |
| Fallback image (alt) *and* description in 1.1 output | the description is the alternative text, and a paragraph only without an image | Otherwise a screen reader reads it twice |
| Separate `scoring` for `manipulative` not mentioned | `exact` or `partial` | Same as for the other types |

## Simplified or rejected

- **Expressions for axis ranges and `time.end`.** A moving axis hides the effect of a parameter, which is what the learner should see. Limits could no longer be checked in advance.
- **`log` as a function.** Its base differs between fields. The error message suggests the two alternatives.
- **Splitting `xy` into `x*y`** in learner input. It cannot be told from an unknown name. A message is better than a guess.
- **Higher precedence for juxtaposition** (`1/2x` as `1/(2x)`). Textbooks disagree. The reader shows its reading instead.
- **Highlighting nodes of a flowchart while an algorithm runs.** Attractive, but a second model of time.
- **Solving circuits.** The author's definitions give the values. A solver would need component models and error cases.
- **Schema rules for limits**, see above.

## Deferred

- Random numbers for statistics. A seeded generator with a normative algorithm would fit; it needs a decision about when to draw again.
- Events and delays in models, implicit methods for stiff equations, partial differential equations.
- Checking the form of an answer; equality up to a factor (eigenvectors); sets and intervals as answers.
- Figures in question banks. They would need a scope of their own.
- Localized interpolation of numbers, and number formats chosen by the author.
- Interactive maps and hotspots on photographs beyond `image` with shapes on top.
