# BidDocument Generator Agent

A lightweight AI **Agent Skill** that turns a tender document + an enterprise's real materials + project decisions into a review-ready bid document.

It is not a SaaS platform: no database, no message queue, no frontend service.

## Capabilities

1. Tender parsing (docx / xlsx / text PDF; optional OCR with graceful degradation)
2. Procurement type detection (works / goods / services)
3. Scoring matrix (score item → points → chapter → evidence → strategy)
4. Competitive advantage report (real materials only, gaps marked as pending)
5. Enterprise data backfill (confirmed fields only, conflicts recorded)
6. Chapter generation (template-driven two-volume bid, or format-faithful)
7. Quality & compliance checks (residual slots, scoring coverage, rejection risk level)
8. DOCX assembly with source trace (`00_取材清单.json`)

## Quick start

```bash
cd .skills/bid-writing-suite
python -m pip install -r requirements.txt
python scripts/self_test.py
```

See [docs/USAGE.md](docs/USAGE.md) for the full workflow.

## Data layout

```text
data_workspace/
├── enterprise_credit_data/   # real enterprise materials (read-only, never committed)
├── project_bidding_data/     # tender files (read-only)
└── project_work_data/        # generated output (never committed)
```

## Tests

```bash
python tests/run_tests.py
```

All fixtures are synthetic. Optional-dependency tests skip explicitly instead of faking success.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/COMPETITOR_ANALYSIS.md](docs/COMPETITOR_ANALYSIS.md)
- [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md)
- [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md)
- [docs/UNATTENDED_PROTOCOL.md](docs/UNATTENDED_PROTOCOL.md)
- [CHANGELOG.md](CHANGELOG.md)
