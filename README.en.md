<div align="center">

# RS Paper Audit

**Research integrity checks and publication tracking for remote sensing**

[Install the skill](#quick-start) · [User guide](docs/guide.en.md) · [中文](README.md)

</div>

[![Find publications or provide local PDFs, compare numerical claims and figures, then review evidence on the original pages](https://raw.githubusercontent.com/han949/rs-paper-audit/main/docs/tracking.jpg)](https://raw.githubusercontent.com/han949/rs-paper-audit/main/docs/workflow.png)

RS Paper Audit is a **Codex skill** for remote sensing papers in English and Chinese. Check local PDFs or use a title, DOI, or author and affiliation to find related publications and retrieve open full texts.

Each report pairs **page references and reported values with recalculations**. With raw observations or supplementary tables, the skill can also check sensor scaling, locate random functions in Excel and identify missing evidence.

## Quick start

Paste this request into Codex or [install manually](docs/guide.en.md#manual-installation). Start a new conversation after installation.

```text
Use $skill-installer to install RS Paper Audit from the link below.
https://github.com/han949/rs-paper-audit/tree/v0.4.0/skills/rs-paper-audit
Ensure PyMuPDF>=1.24 and requests>=2.32 are available in Python 3.10 or later.
For Excel formula checks, also install openpyxl>=3.1.
```

## Prompts

**Check a paper**

```text
$rs-paper-audit Check satellite products against observation dates in this PDF.
Recalculate accuracy from the confusion matrix and compare it with the abstract.
```

**Check data provenance**

```text
$rs-paper-audit Check whether the validation sample size permits the reported accuracy.
Locate random functions in the supplement. Distinguish sampling and simulation from reported observations.
```

**Trace an author's publications**

```text
$rs-paper-audit Find papers by [name] at [institution]. Ask me about ambiguous matches.
Review available open PDFs and list the papers I need to provide.
```

**Compare papers**

```text
$rs-paper-audit Compare studies of different places or years in this folder.
Look for similar maps and numerical sequences. Check for shared data sources.
```

Author searches run on demand through OpenAlex and may miss publications. Discrepancies, random functions and similarities need human review and cannot establish misconduct on their own.
