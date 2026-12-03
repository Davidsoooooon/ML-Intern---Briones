# Research paper

The manuscript is `manuscript.json`. Its nine sections render to `site/index.html`; all metrics and charts use verified saved Week-6 aggregate evidence. The build performs no warehouse download or model fitting.

## Rebuild and inspect

From the repository root:

```bash
python -m pip install -r work/requirements-paper.txt
python work/scripts/run_capstone.py
```

This generates and executes `work/notebooks/capstone.ipynb` top to bottom, writes the page and four SVGs (desktop and mobile versions of two charts), and saves aggregate build/check receipts under `work/outputs/`. GitHub Actions separately checks Chromium at desktop and two mobile viewport sizes and retains screenshots in its review artifact. This is an emulated browser check, not a physical-phone test.

For **Tell the Story**, the notebook closes with a timed five-minute demo outline, followed immediately by a social post and a three-sentence employer summary. Their source is the `showcase` object in `manuscript.json`; the generator preserves these final two markdown cells on every rebuild. The case-study framing remains in the paper's Abstract and Introduction.

For a page-only rebuild:

```bash
python work/scripts/build_paper.py
python work/scripts/check_paper.py
```

Open `work/paper/site/index.html` locally. All page assets are relative and no external scripts or fonts are required. A standard browser's Print command uses the print stylesheet.

## Evidence and honest scope

- Source experiment: saved Week-6 execution, November 21, 2026.
- Analysis: 75,526 eligible pages, 37 clients, one March 2026 partition.
- Headline: 54.4% mean P@50 versus 50.4% for the rule, across five separate queues.
- The full daily warehouse has about 79 million rows; that is not this study's analyzed cohort.
- The receipt is checked against the source notebook hash and saved fold table before rendering.
- No new-month performance, calibrated probability, causal refresh benefit, or editorial value is claimed.
- The December 2 Week-7 export records a completed regeneration: 250 rows, all nine notebook checks passed, and human review still pending. The build verifies its action counts against the saved notebook and its ten Precision@50 values against the original audit. It does not inspect or publish the private queue CSV.
- The original model notebooks and data-use rules remain unchanged.

## Publish with GitHub Pages

The workflow is `.github/workflows/paper.yml`. It first executes the capstone, validates the page, and commits only the listed public artifacts. On `main`, it then uploads **only** `work/paper/site/` to Pages.

One-time repository setup, if Pages is not enabled:

1. Open [Settings → Pages](https://github.com/Davidsoooooon/ML-Intern---Briones/settings/pages).
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. Open the [research-paper workflow](https://github.com/Davidsoooooon/ML-Intern---Briones/actions/workflows/paper.yml) and run it on `main`, or rerun the failed deployment job.

After successful deployment, the workflow fetches the unauthenticated HTTPS page and checks it matches the validated artifact. Only then does it write the actual returned URL to `submission/paper_url.txt`, exactly one line, and commit that file. The build does not fill that file with a guessed URL.

Check the live page in a private browser window and on a physical phone, including both charts and notebook links. Automated source checks are not a substitute for those visual checks.

## Submission

Submit the repository URL on the **Ship the Paper** card:

https://github.com/Davidsoooooon/ML-Intern---Briones

Before describing the assignment as complete, verify the public page, the one-line URL file, the updated Week-7 evidence, and the device checks. Portal submission is a separate user action.

## Editing

Edit manuscript text in `manuscript.json` and styles in `style.css`. Use the existing replacement tokens for measured headline values and result tables. Run the capstone again; do not hand-edit rendered metrics or the generated notebook. Design rationale and sources are in [design_research.md](design_research.md).
