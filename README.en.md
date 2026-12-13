# BidDocument Generator Agent

**An AI agent that recognizes tender documents and generates review-ready bid documents** from "tender documents + real enterprise materials + project decision values": a commercial bid, a technical bid, and a missing-items filling guide.

This repository is a lightweight, portable **Agent Skill** (`SKILL.md` + `scripts/` + `references/` + `examples`) — not a SaaS platform. No database, message queue, or frontend service.

## Capabilities

- **Multi-format parsing**: docx / xlsx / text PDF / scanned PDFs (OCR optional, degrades to `needs_ocr`);
- **Procurement type detection**: engineering / goods / services with matching writing style;
- **Template-driven or format-faithful** generation;
- **Two independent volumes**: commercial and technical bids with their own cover, TOC, footer and signature pages;
- **Missing-items filling guide**: fill-in-round-trip with validation, destroyed after use;
- **Quality & compliance loop**: residual slots, scoring coverage, rejection risk level, pre-opening checklist.

Core principle: **the format belongs to the buyer, the facts belong to the enterprise data and tender documents, and every gap is explicitly marked.** Never fabricate references, certificates, parameters, prices, or personnel.

## Pipeline

| Stage | Capability | Output |
|---|---|---|
| 1 Tender parsing | multi-format extraction, body & format analysis | body analysis, writing-requirements template |
| 2 Type detection | works / goods / services, procurement methods | writing style and TOC mapping |
| 3 Scoring matrix | score item → points → condition → chapter → evidence → strategy | `评分矩阵.json`, `竞争优势.json` |
| 4 Data preparation | enterprise data backfill (confirmed fields only), missing-item form | filling guide, gap list |
| 5 Generation | template-driven two volumes or format-faithful | chapter md, commercial/technical docx, source trace |
| 6 QA | residual slots, chapter completeness, scoring coverage, rejection risk | check report, docx, gap list |

## Quick start

```bash
cd .skills/bid-writing-suite
python -m pip install -r requirements.txt   # Python 3.9+
python scripts/self_test.py                 # synthetic fixtures, never reads real materials
```

See [docs/USAGE.md](docs/USAGE.md) for the full workflow.

## Layout

```text
.skills/bid-writing-suite/   # the single canonical skill
├── SKILL.md                 # entry point (progressive loading)
├── scripts/                 # 20 tools (stdlib first)
├── references/              # methods and rules
├── examples/                # synthetic sample data
└── requirements.txt
docs/                        # architecture, usage, competitor research, audit, security, protocol
tests/                       # synthetic tests and end-to-end sample
tools/check_git_safety.py    # enterprise-data leak check (pre-commit / pre-push)
data_workspace/              # workspace (enterprise data and outputs are never committed)
```

## Data layout

```text
data_workspace/
├── enterprise_credit_data/   # real enterprise materials (read-only, never committed)
├── project_bidding_data/     # tender files (read-only)
└── project_work_data/        # generated output (never committed)
```

Real enterprise materials must never be committed. See [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md).

## Tests

```bash
python tests/run_tests.py
```

All fixtures are synthetic. Tests needing optional dependencies skip explicitly instead of faking success.

## Notes

- For learning / competition use; `SKILL.md` in each skill is the authoritative description.
- A successful run means the program checks passed, not that the bid is compliant. Pricing, signing and final decisions remain the user's responsibility.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/USAGE.md](docs/USAGE.md)
- [docs/COMPETITOR_ANALYSIS.md](docs/COMPETITOR_ANALYSIS.md)
- [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md)
- [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md)
- [docs/UNATTENDED_PROTOCOL.md](docs/UNATTENDED_PROTOCOL.md)
- [CHANGELOG.md](CHANGELOG.md)
