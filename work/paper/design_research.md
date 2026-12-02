# Research-page design review

Reviewed during preparation on November 30 and December 2, 2026. These notes record sources and judgments; they do not certify a separate timed reading exercise or a human usability test.

## Sources and decisions

| Source inspected | What was useful | Application here |
|---|---|---|
| [Mensh & Kording, Ten simple rules for structuring papers](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005619) | The abstract should communicate the complete contribution; sections should support the central claim logically. | Five sentences cover question, data, method, result, and limits. The manuscript follows the assignment's nine sections. |
| [Distill authoring guide](https://distill.pub/guide/) | Scholarly metadata, narrow text with room for figures, direct references, and a clear appendix structure. | Restrained typography, visible authorship/date, short sections, linked sources, and figures placed beside their interpretation. No dependency on Distill's runtime. |
| [Olah et al., The Building Blocks of Interpretability](https://distill.pub/2018/building-blocks/) | The article connects explanations to concrete displays and gives reliability concerns their own discussion. | Readers encounter fold failures and limitations alongside the measured result. The page makes no causal interpretation of model scores. |
| [Quarto manuscripts overview](https://quarto.org/docs/manuscripts/) | A paper can provide a reading view plus direct routes to the computations and other artifacts. | The page links the capstone, original validation notebook, action playbook, aggregate receipts, and source repo. |
| [Quarto manuscript authoring](https://quarto.org/docs/manuscripts/authoring/vscode.html) | Reusing computed output and giving figures captions and alternative text supports inspectable results. | One manuscript source; regenerated tables and Matplotlib figures; text alternatives and exact tables. |
| [W3C complex images guidance](https://www.w3.org/WAI/tutorials/images/complex/) | Dense graphics need short identification plus access to the information they convey. | Each chart has descriptive alt text, a visible interpretation, and adjacent values in a table. |
| [W3C headings guidance](https://www.w3.org/WAI/tutorials/page-structure/headings/) | Heading hierarchy supports navigation and assistive technology. | One h1, ordered h2 sections, h3 subsections, skip link, contents links, and visible keyboard focus. |
| [Ehrhart & Evelo, Ten simple rules to make your publication look better](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008938) | Consistent formatting and terminology reduce distractions from the science. | Stable metric names, explicit percentage-point differences, consistent figure colors and units, and a print stylesheet. |

## Format comparison

| Option | Strength for this paper | Tradeoff |
|---|---|---|
| Direct notebook HTML export | Very quick and retains computations | Long cell output can obscure the argument; the paper still needs deliberate reading structure. |
| Full Quarto manuscript project | Strong scholarly tools and multiple formats | Additional CLI and configuration for a single static page. |
| Static HTML generated from a manuscript and saved aggregates | Small publication artifact, direct control of mobile and print layouts, and inspectable computations | Requires explicit source, link, accessibility, and provenance checks. |

Selected: static HTML with a Python build. The existing project is already Python/notebook based. The publication adds no account, database, framework service, paid dependency, or raw-data export.

## Figure choices

1. Mean Precision@50: horizontal bars on a 0–100% scale for selected model, rule, and logistic regression; mean held-out prevalence is labeled separately.
2. Fold Precision@50: paired points with distinct shapes for selected model and rule, exposing the 26-point loss in fold 1.

Neither chart depicts confidence intervals. The five-fold range is descriptive; no significance claim is made. Separate mobile SVG layouts use the same input values. Exact values remain available in tables.

## Reader review

A reader using only the abstract, chart captions, and limitations should understand:

- The question concerns an editorial inspection queue and a future-impression-decline proxy.
- The selected model's average was 54.4%, versus 50.4% for the rule.
- There was one March cohort of 75,526 pages and 37 clients, not a full-warehouse evaluation.
- Performance varied by fold, including a substantial loss for one held-out client.
- Refresh benefit, editorial usefulness, calibrated probabilities, and new-month performance remain unmeasured.

This is an editorial self-review, not a claim that an independent reader or reviewer tested the page.

## Publication and checks

[GitHub's Pages workflow guidance](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) supports publishing an explicit static artifact directory. Only the paper's generated directory is uploaded. The deployed URL is recorded after a public HTTPS response matches the checked artifact.

Programmatic checks cover section order, five abstract sentences, source hashes, same-fold comparisons, required credit, relative assets, links to internal sections, and restricted publication contents. Actual desktop/phone visual review and portal submission must be recorded separately; they are never inferred from a passing build.
