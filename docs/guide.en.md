# RS Paper Audit user guide

[Back to the project](../README.en.md) · [中文](guide.md)

## Manual installation

1. [Download the release archive](https://github.com/han949/rs-paper-audit/releases/download/v0.4.0/rs-paper-audit-v0.4.0.zip) and extract it. Copy the entire `skills/rs-paper-audit` directory into `~/.codex/skills/`, or `$CODEX_HOME/skills/` if you set `CODEX_HOME`.
2. Install the dependencies in the Python 3.10 or later environment used by Codex.

```sh
python -m pip install "pymupdf>=1.24" "requests>=2.32"
```

3. To inspect XLSX formulas, also run `python -m pip install "openpyxl>=3.1"`.
4. Start a new conversation, attach a PDF you have permission to use, and enter `$rs-paper-audit Check this paper. Cite the pages and show your calculations.`

## Choose the scope

| Available material | What to give the skill |
|---|---|
| One paper | A PDF, DOI or exact title. To find related work by a specific author, identify them on the paper. |
| A researcher and affiliation | Use the published name and institution. Resolve ambiguity with an ORCID, a known work or an OpenAlex author ID. |
| Several papers | Point to the PDF folder and specify sites, years or models to compare. Local PDFs skip online discovery by default. |
| Training and validation records | Supply authorized sample IDs, sites or coordinates to check for overlap. Shared imagery alone cannot establish leakage. |
| Raw data or supplements | Supply an authorized CSV or XLSX file. Identify measured and simulated columns, units, scaling and the corresponding paper table. |

Discovery runs on demand. OpenAlex can miss works or merge profiles. The skill tries public open-access links and lists missing or uncertain files. Review legally obtained PDFs in a new local batch. Track indexed records, readable PDFs and completed reviews separately.

## Read the results

**Coverage.** Check `library.csv` for each paper's status. A nonempty `listing_error` in `summary.json` indicates an incomplete search. Look in `manual.csv` for missing or uncertain files.

**Individual findings.** The agent writes `review.md`. The calculations are in `report.md` and `findings.json`. Check headers, units, samples and weights on the original pages. An untested claim remains unresolved.

**Cross-paper leads.** Open `links.md` or `links.json` to compare papers in pairs. Check captions, versions, citations and common data sources before interpreting a match.

| Subject | What to check |
|---|---|
| Imagery | Observation dates, processing levels and native resolution for selected Sentinel-2 and Landsat products. Local scene availability requires separate verification. |
| Classification and regression | Recalculate OA, Kappa, PA, UA, F1 and IoU from unweighted counts. Compare RMSE, MAE, bias and R² for the same evaluation set. |
| Area changes | Check endpoints, net changes, denominators and transition matrix margins using matching dates, footprints and masks. |
| Related claims | Compare results and range endpoints across sections and tables. Screen for similar images, text, parameter sequences and identical or transposed count matrices. |

The [integrity checklist](../skills/rs-paper-audit/references/integrity.md) and [full-text protocol](../skills/rs-paper-audit/references/fulltext.md) give the detailed criteria in Chinese.

## Data provenance

| Available evidence | What the skill can check | What to confirm first |
|---|---|---|
| Sample sizes and statistics | Whether a single accuracy implies a possible integer count and whether a discrete mean and standard deviation can coexist | Effective sample size, equal weights, measurement increments and rounding. A planned split can differ from the realized sample size. |
| Raw observations in CSV | Native coding increments, scaling and NDVI from paired red and near-infrared values | Date, pixel, processing stage and missing values. Resampling and spatial averaging can change these relationships. |
| Independent matched controls | Whether a prespecified association between variables has weakened | Comparable sensors, noise, timing and spatial scales. |
| XLSX with formulas | Direct calls to `RAND`, `RANDBETWEEN` and `RANDARRAY` | Check whether a formula feeds a reported measurement. Sampling, simulation and uncertainty estimation also use random numbers. |

Attach the files and identify the columns to check. The [provenance protocol](../skills/rs-paper-audit/references/origins.md) in Chinese covers assumptions, evidence and limitations. A read-only scan of spreadsheet formulas produces `formulas.md` and `formulas.json`. Pasting values can remove the original formula.

Statistical signals cannot identify how data were generated. Leave checks unresolved when precision or evidence is insufficient. Synthetic data can satisfy every tested condition.

## Command line and calculations

Run one command from the extracted project root. Replace the placeholders and use a fresh output folder outside the repository for each batch.

```sh
python skills/rs-paper-audit/scripts/library.py ../rs-output/by-paper --paper "Article title" --by "Author name"
python skills/rs-paper-audit/scripts/library.py ../rs-output/by-name --name "Full name" --institution "University name"
python skills/rs-paper-audit/scripts/library.py ../rs-output/local --pdf /path/to/papers
```

`library.py` builds the review queue. Open `review-queue.md`. An agent or reviewer uses `triage.json` and `numbers.json` to locate claims on the original pages, prepares `case.json` according to the [input schema](../skills/rs-paper-audit/references/protocol.md), then runs `screen.py` and checks the results using the [batch instructions](../skills/rs-paper-audit/references/library.md). These two references are in Chinese. Indexing alone leaves the review pending.

### Verify the calculations with synthetic data

```sh
python skills/rs-paper-audit/scripts/audit.py skills/rs-paper-audit/references/example.json ../rs-output/demo
```

Open `../rs-output/demo/report.md`. The [synthetic input](../skills/rs-paper-audit/references/example.json) gives an unweighted accuracy of 185/200 = 92.5% and a reported value of 96.0%. Check for area weighting or averaging across folds before interpreting a difference.

## Protect private material

Keep real papers, screenshots, author lists and review records outside Git. Check that the AI environment is suitable for any confidential material. Use only reproducible synthetic data in issues and contributions.
