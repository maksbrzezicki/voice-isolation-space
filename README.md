# Voice acoustics during a short-term analog space mission

Nine analog astronauts recorded spoken video diaries every other day during two 14-day missions at the LunAres Research Station (62 recordings). This repository reproduces every number, table and figure reported in the article from the per-recording eGeMAPS feature table.

## Contents

| File | Purpose |
|---|---|
| `voice_isolation_analysis.ipynb` | Main analysis: mission-day index and cohort; greedy correlation filter (\|r\| > 0.80) with audit and two reinstated features (53 features); random-intercept mixed-effects model of each feature on mission day with Benjamini-Hochberg correction; variance decomposition with a 200-sample cluster bootstrap; leave-one-subject-out prediction of mission day with SVR, random forest, extra trees, XGBoost and MERF, filtering and scaling inside each fold. Writes `results_manifest.json`. |
| `r2_revision_analyses.ipynb` | Analyses added in the second revision: influence analysis (Supplementary Table S3), recording length as a covariate (Supplementary Table S4), cluster-bootstrap confidence intervals (Table 1), leave-one-crew-out validation, a within-participant permutation baseline, held-out extra-trees importances, Supplementary Tables S1 and S2, and Figures 1 to 3 and Supplementary Figure S1 of the article. Writes `results_manifest_r2.json`. |
| `r2_common.py` | Functions used by the revision notebook; data loading, the correlation filter, the mixed model and the cross-validation are copied unchanged from the main notebook. |
| `*_executed.ipynb` | Both notebooks with their outputs, as run for the article. |
| `expected_results/` | The two manifests produced for the article. |
| `verify_results.py` | Compares freshly written manifests with `expected_results/`, at the precision reported in the article. |
| `requirements.txt` | Pinned environment (Python 3.11). |

## Running

The data are not included (see `data/README.md`). With the two data files in `data/`:

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -c "import nbformat; from nbclient import NotebookClient; nb = nbformat.read('voice_isolation_analysis.ipynb', 4); NotebookClient(nb, timeout=1800, kernel_name='python3').execute(); nbformat.write(nb, 'voice_isolation_analysis_executed.ipynb')"
python -c "import nbformat; from nbclient import NotebookClient; nb = nbformat.read('r2_revision_analyses.ipynb', 4); NotebookClient(nb, timeout=7200, kernel_name='python3').execute(); nbformat.write(nb, 'r2_revision_analyses_executed.ipynb')"
python verify_results.py
```

The main notebook must run first, because the revision notebook reads `analysis_outputs/variance_decomposition.csv`. The permutation step of the revision notebook takes about 30 minutes on a laptop. `verify_results.py` checks every reported number; figures are compared by eye, because image files differ at byte level between machines.
