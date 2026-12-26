# RS Paper Audit

**Research integrity checks and publication tracking for remote sensing**

[Download v0.3.0](https://github.com/han949/rs-paper-audit/releases/download/v0.3.0/rs-paper-audit-v0.3.0.zip) · [中文主页](README.md) · [V0.3 evidence protocol](skills/rs-paper-audit/references/fulltext.md) · [Skill](skills/rs-paper-audit/SKILL.md)

Start with a paper, a researcher’s name and affiliation, or local PDFs. Follow related publications, collect open full texts and trace findings to specific pages, tables and calculations. The skill works with Chinese and English papers.

V0.3 compares repeated values and range endpoints, checks reported denominators and groups similar images, text, matrices and numeric sequences by document pair. Check these leads against the original pages before drawing conclusions.

## One workflow, three entry points

| Start with | What happens |
|---|---|
| A DOI or exact title and an author | Resolve the author, retrieve indexed works and collect available open PDFs. |
| A name and affiliation | Compare OpenAlex profiles. If the match is ambiguous, review the candidates before collecting papers. |
| A PDF or folder | Index the local files and look for similar images, text, numeric sequences and count matrices across papers. |

The workflow runs on demand. OpenAlex can split or merge profiles and miss publications. Verify identity and check the listing status before drawing conclusions about coverage.

## Try the synthetic example

Use Python 3.10 or later. Run these commands from the repository root.

~~~sh
python -m pip install "pymupdf>=1.24" "requests>=2.32"
python skills/rs-paper-audit/scripts/audit.py skills/rs-paper-audit/references/example.json ../rs-output/demo
~~~

Open `../rs-output/demo/report.md`. In the synthetic example, 185 of 200 samples were classified correctly. The unweighted accuracy is 92.5%, while the reported value is 96.0%. Check whether the paper used area weights or fold averages before interpreting the discrepancy.

## Use with Codex

Copy the [skill folder](skills/rs-paper-audit) into `~/.codex/skills/`. Start a new session and attach a PDF or supply a public paper identifier.

> Use $rs-paper-audit to identify the first author of this paper, check the affiliation and list related publications. Collect open PDFs, identify missing full texts and audit the available papers. Include page references and alternative explanations for each finding.

## Build a review queue from the command line

Use a new, empty output directory outside the repository for each run.

~~~sh
python skills/rs-paper-audit/scripts/library.py ../rs-output/by-paper --paper "Article title" --by "Author name"
python skills/rs-paper-audit/scripts/library.py ../rs-output/by-name --name "Full name" --institution "University name"
python skills/rs-paper-audit/scripts/library.py ../rs-output/local --pdf /path/to/papers
~~~

Read `summary.json` and `library.csv` for coverage, `manual.csv` for missing or uncertain files and `review-queue.md` for next steps. A failed download alone cannot establish that a paper is paywalled.

Open `numbers.json` in each indexed paper’s folder for numeric context and candidate ranges or percentages. See `links.md` and `links.json` in the batch folder for cross-paper leads.

The CLI indexes documents and flags leads. An agent or reviewer checks the original pages, prepares structured claims and interprets the calculations. Checks cover selected satellite products, confusion matrices, regression constraints, area changes, sample overlap and consistency across sections. See the [workflow](skills/rs-paper-audit/references/library.md), [evidence protocol](skills/rs-paper-audit/references/protocol.md) and [integrity checklist](skills/rs-paper-audit/references/integrity.md) in Chinese.

## Responsible use

A discrepancy alone cannot establish misconduct. Check source versions, captions, definitions, sampling design and plausible rounding effects. Keep author lists, real papers, screenshots and review records outside Git. Use synthetic examples for issues and contributions. Confirm that your AI environment is appropriate for confidential material.
