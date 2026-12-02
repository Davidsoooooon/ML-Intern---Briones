"""Rebuild the public paper from saved aggregate evidence; never retrain a model."""
from __future__ import annotations

import hashlib
import html
import json
import math
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "work/paper"
SITE = PAPER / "site"
RECEIPT = ROOT / "work/outputs/w06_saved_audit_metrics.json"
AUDIT = ROOT / "work/notebooks/w06_validation_audit.ipynb"
PLAYBOOK = ROOT / "work/outputs/w07_metrics.json"
SELECTED = "Inner-selected model"
BASELINE = "Week-4 baseline rule"
LR = "Logistic Regression"


def source_text(value):
    return "".join(value) if isinstance(value, list) else value or ""


class SavedTables(HTMLParser):
    """Extract plain cells from pandas HTML saved in a notebook."""
    def __init__(self):
        super().__init__()
        self.tables = []
        self.depth = 0
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.depth += 1
            if self.depth == 1:
                self.rows = []
        elif self.depth and tag == "tr":
            self.row = []
        elif self.depth and tag in {"th", "td"}:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.depth and tag in {"th", "td"} and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif self.depth and tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        elif tag == "table":
            if self.depth == 1:
                self.tables.append(self.rows)
            self.depth -= 1


def recover_completed_playbook():
    """Read aggregate action counts from a saved, fully checked Week-7 execution."""
    path = ROOT / "work/notebooks/w07_action_playbook.ipynb"
    payload = path.read_bytes()
    notebook = json.loads(payload)
    outputs = [o for c in notebook["cells"] for o in c.get("outputs", [])]
    if any(o.get("output_type") == "error" for o in outputs):
        return None
    parser = SavedTables()
    for output in outputs:
        parser.feed(source_text(output.get("data", {}).get("text/html")))
    checks = [rows for rows in parser.tables if rows and {"Check", "Status"} <= set(rows[0])]
    if len(checks) != 1:
        return None
    header = checks[0][0]
    records = [dict(zip(header, row)) for row in checks[0][1:]]
    if len(records) != 9 or not all(r.get("Status") == "PASS" for r in records):
        return None
    allowed = {"HOLD_VERIFY_DATA", "REVIEW_VISIBILITY_AND_TRACKING",
               "PRIORITIZE_DIAGNOSTIC_REVIEW", "REVIEW_INTENT_AND_COMPETITION",
               "REVIEW_SEARCH_INSTABILITY", "MONITOR_AND_VERIFY_NEED"}
    candidates = []
    for table in parser.tables:
        counts = {}
        for row in table:
            if len(row) == 2 and row[0] in allowed and row[1].isdigit():
                counts[row[0]] = int(row[1])
        if counts and sum(counts.values()) == 250:
            candidates.append(counts)
    if len(candidates) != 1:
        return None
    return {
        "evidence_type": "aggregates_recovered_from_saved_completed_w07_notebook",
        "source_notebook": str(path.relative_to(ROOT)),
        "source_notebook_sha256": hashlib.sha256(payload).hexdigest(),
        "status": "computed_pending_human_review",
        "queue_rows_generated_this_run": 250,
        "action_counts": candidates[0],
        "checks_passed": 9,
        "new_model_run_performed_by_paper_build": False,
        "local_queue_bytes_inspected_by_paper_build": False,
    }


def load_evidence():
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    notebook_bytes = AUDIT.read_bytes()
    digest = hashlib.sha256(notebook_bytes).hexdigest()
    if digest != receipt["source_notebook_sha256"]:
        raise ValueError("Audit notebook hash differs from its receipt. Review provenance first.")
    notebook = json.loads(notebook_bytes)
    outputs = [o for c in notebook["cells"] for o in c.get("outputs", [])]
    if any(o.get("output_type") == "error" for o in outputs):
        raise ValueError("Saved source audit contains an execution error.")
    parser = SavedTables()
    for output in outputs:
        parser.feed(source_text(output.get("data", {}).get("text/html")))
    candidates = [
        rows for rows in parser.tables
        if rows and {"Fold", "Method", "Precision@50", "Test pages"} <= set(rows[0])
    ]
    if len(candidates) != 1:
        raise ValueError("Saved fold table is missing or ambiguous.")
    headers = candidates[0][0]
    saved = [
        {key: value for key, value in zip(headers, row) if key}
        for row in candidates[0][1:]
    ]
    rows = receipt["fold_results"]
    if len(saved) != len(rows) or len(rows) != 20:
        raise ValueError("Expected the complete 20-row fold comparison.")
    saved_by_key = {(int(r["Fold"]), r["Method"]): r for r in saved}
    for row in rows:
        match = saved_by_key[(row["Fold"], row["Method"])]
        for key, value in row.items():
            if isinstance(value, (float, int)):
                if not math.isclose(float(match[key]), value, abs_tol=1e-9):
                    raise ValueError(f"Receipt mismatch: fold {row['Fold']} / {key}")
            elif match[key] != value:
                raise ValueError("Receipt method label differs from saved evidence.")
    methods = {row["Method"] for row in rows}
    if methods != {SELECTED, BASELINE, LR, "Random Forest"}:
        raise ValueError("Unexpected model methods.")
    by_method = {}
    for method in methods:
        part = sorted((r for r in rows if r["Method"] == method), key=lambda r: r["Fold"])
        if [r["Fold"] for r in part] != [1, 2, 3, 4, 5]:
            raise ValueError("Every method must have the same five folds.")
        by_method[method] = part
    selected = by_method[SELECTED]
    baseline = by_method[BASELINE]
    if sum(r["Test pages"] for r in selected) != receipt["cohort_pages"]:
        raise ValueError("Outer folds do not cover the recorded cohort.")
    if sum(r["Test clients"] for r in selected) != receipt["cohort_clients"]:
        raise ValueError("Outer client counts do not match the recorded cohort.")
    for fold in range(5):
        for method in methods:
            a, b = by_method[method][fold], selected[fold]
            for key in ("Test pages", "Test clients", "Test base rate"):
                if a[key] != b[key]:
                    raise ValueError("Methods were not evaluated on the same fold population.")
        if selected[fold]["Precision@50"] != by_method["Random Forest"][fold]["Precision@50"]:
            raise ValueError("Selected-model identity changed; review the manuscript.")
    if not all(r["Selected model"] == "Random Forest" for r in receipt["inner_selection"]):
        raise ValueError("Inner selection changed; review the manuscript.")
    if [round(r["Precision@50"] * 50) for r in selected] != [26, 37, 23, 30, 20]:
        raise ValueError("Saved queue counts changed; review the manuscript.")
    playbook = json.loads(PLAYBOOK.read_text(encoding="utf-8"))
    if playbook["source_audit_notebook_sha256"] != digest:
        raise ValueError("Playbook refers to a different source audit.")
    recovered = recover_completed_playbook()
    if playbook["status"] == "computed_pending_human_review":
        if recovered is None or recovered["action_counts"] != playbook["action_counts"]:
            raise ValueError("Completed Week-7 receipt and notebook action counts differ.")
        for key in ("precision_figure", "action_mix_figure"):
            artifact = playbook["artifacts"][key]
            source = ROOT / artifact["path"]
            if hashlib.sha256(source.read_bytes()).hexdigest() != artifact["sha256"]:
                raise ValueError("A Week-7 figure differs from the original Colab export.")
        current = playbook["current_fold_metrics"]
        if len(current) != 10:
            raise ValueError("Expected both methods on all five regenerated folds.")
        for row in current:
            reference = by_method[row["Method"]][row["Fold"] - 1]
            for key in ("Precision@50", "Test pages"):
                if row[key] != reference[key]:
                    raise ValueError("Week-7 regeneration changed the headline comparison; review the paper.")
        playbook = {**playbook, "source_notebook": recovered["source_notebook"],
                    "source_notebook_sha256": recovered["source_notebook_sha256"],
                    "checks_passed": recovered["checks_passed"]}
    if recovered is not None and playbook["status"] == "pending_approved_data_run":
        playbook = {**playbook, **recovered}
    return {"receipt": receipt, "rows": rows, "by_method": by_method,
            "playbook": playbook, "audit_sha256": digest}


def markdown_table(headers, rows):
    def cell(value):
        return str(value).replace("|", "/").replace("\n", " ")
    return "\n".join([
        "| " + " | ".join(map(cell, headers)) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
        *("| " + " | ".join(map(cell, row)) + " |" for row in rows),
    ])


def summary_table(evidence):
    rows = []
    for method, label in [(SELECTED, "Inner-selected model (random forest)"),
                          (BASELINE, "Week-4 rule"), (LR, "Logistic regression")]:
        part = evidence["by_method"][method]
        p50 = [r["Precision@50"] for r in part]
        rows.append([label, f"{mean(p50):.1%}", f"{min(p50):.0%}–{max(p50):.0%}",
                     f"{mean(r['Average precision'] for r in part):.3f}",
                     f"{mean(r['ROC-AUC'] for r in part):.3f}"])
    return markdown_table(
        ["Method", "Mean P@50", "Fold P@50 range", "Mean average precision", "Mean ROC-AUC"], rows)


def fold_table(evidence):
    rows = []
    for selected, baseline in zip(evidence["by_method"][SELECTED], evidence["by_method"][BASELINE]):
        rows.append([selected["Fold"], selected["Test clients"], f"{selected['Test pages']:,}",
                     f"{selected['Test base rate']:.2%}",
                     f"{selected['Precision@50']:.0%}", f"{baseline['Precision@50']:.0%}",
                     f"{(selected['Precision@50']-baseline['Precision@50'])*100:+.0f} pp"])
    return markdown_table(
        ["Fold", "Test clients", "Test pages", "Prevalence", "Model P@50", "Rule P@50", "Difference"], rows)


def playbook_status(evidence):
    play = evidence["playbook"]
    if play["status"] == "computed_pending_human_review":
        counts = play.get("action_counts")
        if play["queue_rows_generated_this_run"] != 250 or not counts or sum(counts.values()) != 250:
            raise ValueError("Completed playbook status lacks matching aggregate counts.")
        source = ("saved completed Week-7 notebook" if play.get("evidence_type") ==
                  "aggregates_recovered_from_saved_completed_w07_notebook" else "committed playbook receipt")
        text = ("**Export evidence.** The " + source + " records 250 generated rows "
                "across five separate historical queues. All proposed actions remain pending human review; "
                "this is not evidence that an edit was accepted or beneficial. "
                "The paper uses aggregate counts; the underlying local queue bytes are not published.\n\n")
        text += markdown_table(["Proposed action", "Pages"], [
            [key.replace("_", " ").lower(), counts[key]] for key in sorted(counts)])
        return text
    if play["status"] != "pending_approved_data_run":
        raise ValueError("Unknown playbook status; inspect the evidence before publication.")
    return ("**Export evidence still needs updating.** The committed Week-7 receipt records a "
            "pending approved-data run and zero newly exported rows. This paper presents the "
            "specified review policy and saved Week-6 results; it does not claim that the "
            "Week-7 queue export or human review has been verified in this repository snapshot.")


def replacements(evidence):
    selected = [r["Precision@50"] for r in evidence["by_method"][SELECTED]]
    baseline = [r["Precision@50"] for r in evidence["by_method"][BASELINE]]
    return {
        "selected_p50": f"{mean(selected):.1%}",
        "baseline_p50": f"{mean(baseline):.1%}",
        "delta_pp": f"{100*(mean(selected)-mean(baseline)):.1f}",
        "selected_range": f"{min(selected):.0%} to {max(selected):.0%}",
        "base_rate": f"{mean(r['Test base rate'] for r in evidence['by_method'][SELECTED]):.2%}",
        "summary_table": summary_table(evidence),
        "fold_table": fold_table(evidence),
        "playbook_status": playbook_status(evidence),
    }


def manuscript():
    return json.loads((PAPER / "manuscript.json").read_text(encoding="utf-8"))


def section_markdown(section_id, evidence):
    section = next(s for s in manuscript()["sections"] if s["id"] == section_id)
    text = section["text"]
    for key, value in replacements(evidence).items():
        text = text.replace("{{" + key + "}}", value)
    if re.search(r"\{\{[^}]+\}\}", text):
        raise ValueError("Unresolved manuscript token.")
    return text


def make_charts(evidence):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    assets = SITE / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    figures = ROOT / "work/figures"
    figures.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11,
        "text.color": "#263442", "axes.labelcolor": "#263442",
        "xtick.color": "#52616c", "ytick.color": "#263442",
        "axes.edgecolor": "#c7d0d6", "svg.fonttype": "none",
        "svg.hashsalt": "briones-capstone-2026", "savefig.facecolor": "white",
    })
    teal, slate = "#12665a", "#637587"
    selected = evidence["by_method"][SELECTED]
    baseline = evidence["by_method"][BASELINE]
    means = [mean(r["Precision@50"] for r in evidence["by_method"][method])
             for method in (SELECTED, BASELINE, LR)]
    prevalence = mean(r["Test base rate"] for r in selected)
    for mobile in (False, True):
        suffix = "_mobile" if mobile else ""
        fig, ax = plt.subplots(figsize=(4.2, 4.1) if mobile else (8.4, 3.8), layout="constrained")
        labels = ["Selected\nmodel", "Week-4\nrule", "Logistic\nregression"] if mobile else [
            "Inner-selected model", "Week-4 rule", "Logistic regression"]
        ax.barh([0, 1, 2], means, color=[teal, slate, "#a1acb4"], height=.48)
        ax.axvline(prevalence, color="#777777", linestyle=(0, (4, 3)), linewidth=1.2,
                   label=f"Mean prevalence: {prevalence:.2%}")
        for y, value in enumerate(means):
            ax.text(value+.02, y, f"{value:.1%}", va="center", fontsize=12, fontweight="bold")
        ax.set(yticks=[0, 1, 2], yticklabels=labels, xlim=(0, 1),
               xlabel="Mean Precision@50", ylim=(2.65, -.55))
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xticks([0, .2, .4, .6, .8, 1])
        ax.tick_params(axis="y", length=0, pad=10)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, 1.19),
                  fontsize=10 if mobile else 11)
        name = f"precision_mean{suffix}.svg"
        fig.savefig(assets / name, metadata={"Date": None})
        plt.close(fig)
        shutil.copyfile(assets / name, figures / ("paper_" + name))

        fig, ax = plt.subplots(figsize=(4.2, 4.8) if mobile else (8.4, 5.1), layout="constrained")
        for i, (a, b) in enumerate(zip(selected, baseline)):
            model, rule = a["Precision@50"], b["Precision@50"]
            ax.plot([model, rule], [i, i], color="#c9d1d6", linewidth=3, zorder=1)
            ax.scatter([model], [i], color=teal, s=65, marker="o", zorder=3,
                       label="Selected model" if i == 0 else None)
            ax.scatter([rule], [i], color=slate, s=55, marker="s", zorder=3,
                       label="Week-4 rule" if i == 0 else None)
            ax.annotate(f"{model:.0%}", (model, i), xytext=(0, 12), textcoords="offset points",
                        ha="center", color=teal, fontsize=11, fontweight="bold")
            ax.annotate(f"{rule:.0%}", (rule, i), xytext=(0, -20), textcoords="offset points",
                        ha="center", color=slate, fontsize=11)
        ax.set(yticks=range(5), yticklabels=[f"Fold {i}" for i in range(1, 6)],
               xlim=(0, 1), ylim=(4.6, -.65), xlabel="Precision@50 in each held-out fold")
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xticks([0, .2, .4, .6, .8, 1])
        ax.tick_params(axis="y", length=0, pad=10)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.grid(axis="x", color="#edf0f2", linewidth=.8)
        ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, 1.12),
                  ncol=2, fontsize=9 if mobile else 11, columnspacing=1)
        name = f"precision_folds{suffix}.svg"
        fig.savefig(assets / name, metadata={"Date": None})
        plt.close(fig)
        shutil.copyfile(assets / name, figures / ("paper_" + name))


def build():
    import markdown
    evidence = load_evidence()
    doc = manuscript()
    make_charts(evidence)
    body = []
    for section in doc["sections"]:
        content = markdown.markdown(section_markdown(section["id"], evidence),
                                    extensions=["tables", "fenced_code"])
        # Ensure chart alternatives optimized for narrow screens share identical data.
        content = content.replace(
            '<img src="assets/precision_mean.svg"',
            '<picture><source media="(max-width: 600px)" srcset="assets/precision_mean_mobile.svg">'
            '<img src="assets/precision_mean.svg"'
        ).replace(
            '<img src="assets/precision_folds.svg"',
            '<picture><source media="(max-width: 600px)" srcset="assets/precision_folds_mobile.svg">'
            '<img src="assets/precision_folds.svg"'
        )
        content = re.sub(r'(<img[^>]+>)\s*(<figcaption>)', r'\1</picture>\2', content)
        # Scope header cells and make tables keyboard-scrollable on small screens.
        content = content.replace("<th>", '<th scope="col">')
        def wrap_table(match):
            inner = match.group(1)
            wide = inner.count('<th scope="col">') > 2
            table_class = ' class="wide-table"' if wide else ""
            hint = '<p class="table-hint">Scroll sideways to read all columns.</p>' if wide else ""
            return (hint + '<div class="table-scroll" role="region" aria-label="Research table" tabindex="0">'
                    + '<table' + table_class + '>' + inner + '</table></div>')
        content = re.sub(r"<table>(.*?)</table>", wrap_table, content, flags=re.S)
        body.append(f'<section id="{section["id"]}" aria-labelledby="heading-{section["id"]}">'
                    f'<h2 id="heading-{section["id"]}">{html.escape(section["title"])}</h2>{content}</section>')
    navigation = "".join(
        f'<li><a href="#{s["id"]}">{html.escape(s["title"].split(" / ")[0])}</a></li>'
        for s in doc["sections"])
    title = html.escape(doc["title"])
    description = ("A retrospective client-grouped audit of editorial review prioritization: "
                   "54.4% mean Precision@50 versus 50.4% for a transparent rule.")
    page = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Davidson C. Briones</title>
<meta name="description" content="{description}">
<meta name="author" content="Davidson C. Briones">
<meta name="color-scheme" content="light">
<meta property="og:type" content="article"><meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<link rel="stylesheet" href="style.css">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
</head><body id="top">
<a class="skip-link" href="#paper">Skip to the paper</a>
<header class="site-header"><span class="wordmark">DAVIDSON C. BRIONES <span>/ RESEARCH</span></span>
<a href="{doc['repo']}">Repository</a></header>
<div class="layout">
<aside class="desktop-contents"><nav aria-label="Paper contents"><p class="nav-label">IN THIS PAPER</p><ol>{navigation}</ol></nav></aside>
<main id="paper">
<article>
<header class="paper-header">
<p class="eyebrow">FLYRANK ML INTERNSHIP · STUDENT CAPSTONE</p>
<h1>{title}</h1>
<p class="subtitle">A client-grouped audit of short-window impression decline.</p>
<div class="byline"><span>Davidson C. Briones</span><time datetime="{doc['date']}">{doc['display_date']}</time></div>
<p class="scope">75,526 eligible pages · 37 clients · March 2026</p>
</header>
<details class="mobile-contents"><summary>Contents</summary><nav aria-label="Paper contents on mobile"><ol>{navigation}</ol></nav></details>
{''.join(body)}
<footer class="paper-footer"><a href="#top">Back to top</a><span>Aggregate evidence · Human review required</span></footer>
</article>
</main></div></body></html>
"""
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / "index.html").write_text(page, encoding="utf-8")
    shutil.copyfile(PAPER / "style.css", SITE / "style.css")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    (SITE / "favicon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="8" fill="#12665a"/>'
        '<text x="32" y="43" text-anchor="middle" fill="white" '
        'font-family="Georgia,serif" font-size="36">D</text></svg>', encoding="utf-8")
    aggregates = {
        "evidence_type": "saved_executed_w06_outputs_not_a_new_model_run",
        "source_notebook": "work/notebooks/w06_validation_audit.ipynb",
        "source_notebook_sha256": evidence["audit_sha256"],
        "source_receipt_sha256": hashlib.sha256(RECEIPT.read_bytes()).hexdigest(),
        "cohort_pages": evidence["receipt"]["cohort_pages"],
        "cohort_clients": evidence["receipt"]["cohort_clients"],
        "playbook_status": evidence["playbook"]["status"],
        "week7_receipt_sha256": hashlib.sha256(PLAYBOOK.read_bytes()).hexdigest(),
        "week7_generated_at_utc": evidence["playbook"].get("generated_at_utc"),
        "page_source": "work/paper/manuscript.json",
        "source_snapshot": doc["source_snapshot"],
        "mean_precision_at_50": {
            method: mean(r["Precision@50"] for r in evidence["by_method"][method])
            for method in (SELECTED, BASELINE, LR)
        },
        "model_fit_performed_by_paper_build": False,
        "public_files": sorted(str(p.relative_to(SITE)) for p in SITE.rglob("*") if p.is_file()),
    }
    action_evidence = {key: evidence["playbook"].get(key) for key in
        ("status", "evidence_label", "source_notebook", "source_notebook_sha256",
         "queue_rows_generated_this_run", "action_counts", "checks_passed")}
    (ROOT / "work/outputs/paper_action_evidence.json").write_text(
        json.dumps(action_evidence, indent=2) + "\n", encoding="utf-8")
    out = ROOT / "work/outputs/paper_build.json"
    out.write_text(json.dumps(aggregates, indent=2) + "\n", encoding="utf-8")
    return aggregates


if __name__ == "__main__":
    result = build()
    print("Paper rebuilt from verified saved aggregate evidence.")
    print("Model fitting performed:", result["model_fit_performed_by_paper_build"])
    print("Action-playbook receipt:", result["playbook_status"])
    print("Output: work/paper/site/index.html")
