"""Generate the capstone notebook from the manuscript and execute every cell."""
import json
from pathlib import Path

import nbformat
from nbclient import NotebookClient

import build_paper as paper

ROOT = paper.ROOT
doc = paper.manuscript()
evidence = paper.load_evidence()
cells = [
    nbformat.v4.new_markdown_cell(
        "# " + doc["title"] + "\n\n**Davidson C. Briones · FlyRank ML Internship**\n\n"
        "This notebook mirrors the paper and rebuilds it from saved Week-6 aggregate evidence. "
        "It does not retrain the underlying models. The original validation and approved-data "
        "rerun instructions are linked in Reproducibility.\n\n"
        "[Open in Colab](https://colab.research.google.com/github/"
        "Davidsoooooon/ML-Intern---Briones/blob/main/work/notebooks/capstone.ipynb)"
    ),
    nbformat.v4.new_code_cell(
        "from pathlib import Path\n"
        "import importlib.util\n"
        "import json\n"
        "import subprocess\n"
        "import sys\n"
        "from IPython.display import display, Markdown\n\n"
        "candidates = [Path.cwd(), *Path.cwd().parents]\n"
        "ROOT = next((p for p in candidates if (p / 'work/paper/manuscript.json').is_file()), None)\n"
        "if ROOT is None:\n"
        "    ROOT = Path.cwd() / 'ML-Intern---Briones'\n"
        "    if not ROOT.exists():\n"
        "        subprocess.run(['git', 'clone', 'https://github.com/Davidsoooooon/ML-Intern---Briones.git', str(ROOT)], check=True)\n"
        "    if not (ROOT / 'work/paper/manuscript.json').is_file():\n"
        "        raise RuntimeError('Open a current clone of the capstone repository.')\n"
        "if any(importlib.util.find_spec(p) is None for p in ['matplotlib', 'markdown']):\n"
        "    subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(ROOT / 'work/requirements-paper.txt')], check=True)\n"
        "sys.path.insert(0, str(ROOT / 'work/scripts'))\n"
        "import build_paper as paper\n"
        "import check_paper\n"
        "evidence = paper.load_evidence()\n"
        "print('Verified saved Week-6 notebook hash and all 20 fold-table rows.')\n"
        "print('No model fitting or warehouse download is performed by this paper notebook.')"
    ),
]
for section in doc["sections"]:
    content = paper.section_markdown(section["id"], evidence)
    content = content.replace('src="assets/precision_mean.svg"', 'src="../figures/paper_precision_mean.svg"')
    content = content.replace('src="assets/precision_folds.svg"', 'src="../figures/paper_precision_folds.svg"')
    cells.append(nbformat.v4.new_markdown_cell("## " + section["title"] + "\n\n" + content))
    if section["id"] == "data":
        cells.append(nbformat.v4.new_code_cell(
            "receipt = evidence['receipt']\n"
            "print('Eligible pages:', receipt['cohort_pages'])\n"
            "print('Eligible clients:', receipt['cohort_clients'])\n"
            "print('Feature window:', ' to '.join(receipt['feature_window']))\n"
            "print('Proxy window:', ' to '.join(receipt['proxy_window']))\n"
            "print('Evidence execution date:', receipt['source_execution_date'])"
        ))
    if section["id"] == "results":
        cells.append(nbformat.v4.new_code_cell(
            "build_receipt = paper.build()\n"
            "display(Markdown(paper.summary_table(evidence)))\n"
            "print('Charts and page written under work/.')\n"
            "print('Model fitting performed:', build_receipt['model_fit_performed_by_paper_build'])"
        ))
    if section["id"] == "recommendations":
        cells.append(nbformat.v4.new_code_cell(
            "print('Committed playbook status:', evidence['playbook']['status'])\n"
            "print('Rows recorded by that run:', evidence['playbook']['queue_rows_generated_this_run'])\n"
            "print('All editorial actions require human review; no CMS changes are performed.')"
        ))
cells.append(nbformat.v4.new_markdown_cell(
    "## Artifact verification\n\n"
    "The following code cell verifies source provenance, paper sections, figures, relative assets, "
    "credit, and publication-directory contents. It does not assert a physical phone test, "
    "warehouse rerun, completed human review, or portal submission."
))
cells.append(nbformat.v4.new_code_cell(
    "checks = check_paper.check()\n"
    "(ROOT / 'work/outputs/paper_checks.json').write_text(json.dumps(checks, indent=2) + '\\n')\n"
    "display(Markdown('\\n'.join('- **' + key + ':** ' + str(value) for key, value in checks.items())))\n"
    "print('PAPER ARTIFACT CHECKS PASSED — publication is verified separately after deployment.')\n"
    "if checks['playbook_status'] == 'pending_approved_data_run':\n"
    "    print('The committed Week-7 export evidence still needs updating before claiming complete assignment readiness.')"
))
# Keep the showcase material last, including when CI regenerates this notebook.
for key in ("demo_outline", "shareable_cuts"):
    content = doc["showcase"][key]
    for token, value in paper.replacements(evidence).items():
        content = content.replace("{{" + token + "}}", value)
    if "{{" in content or "}}" in content:
        raise ValueError("Unresolved showcase token.")
    cells.append(nbformat.v4.new_markdown_cell(content))

notebook = nbformat.v4.new_notebook(cells=cells, metadata={
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
})
destination = ROOT / "work/notebooks/capstone.ipynb"
NotebookClient(notebook, timeout=240, startup_timeout=30, kernel_name="python3",
               resources={"metadata": {"path": str(ROOT)}}).execute()
if any(o.get("output_type") == "error" for c in notebook.cells for o in c.get("outputs", [])):
    raise RuntimeError("Capstone execution recorded an error.")
nbformat.write(notebook, destination)
print("Capstone notebook executed top to bottom and saved.")
