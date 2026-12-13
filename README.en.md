# BidDocument_Generator_Agent

**An AI agent that automatically recognizes tender/bidding documents and generates deliverable bid documents.** It turns a set of "tender/procurement documents + enterprise credit data + project decision values" into a **commercial bid (docx) + technical bid (docx) + missing-items & filling guide (docx)**.

## Overview

This project is built on portable **Agent Skills** and covers the whole bidding workflow, from reading tender documents to delivering two independent bid volumes:

- **Multi-format parsing**: docx / xlsx / text PDF / scanned documents (OCR);
- **Procurement type detection**: automatically identifies Engineering / Goods / Services and applies the matching writing style;
- **Template-driven + format-faithful**: generate chapter by chapter from a "Bid Writing Requirements Template", or fill the buyer's original format faithfully;
- **Two independent volumes**: the commercial bid and technical bid each have their own cover, table of contents, page footer and signature pages — never bound together;
- **Missing-items & filling guide**: fill-in-and-round-trip mode, one field per cell, format validation, destroyed after use;
- **Quality closed loop**: consistency self-check, pre-opening checklist, missing-item list and closure.

Core principle: **the format belongs to the buyer, the facts belong to the enterprise data and the tender documents, and every gap is explicitly marked.** Never fabricate references, certificates, parameters, prices, or personnel.

## Core Skills

| Skill | Purpose |
|---|---|
| **`bid-writing-suite`** | **End-to-end bid skill (recommended entry)**: five-stage pipeline — analyze → pick the writing style → prepare data → generate bid → quality closed loop |
| `skills_a` | Bid generation framework: three deliverables, type detection → template selection, missing-items guide (SDT content controls + validation) |
| `bid-writing-guide` | Writing methods and quality rules: layout spec, chapter writing guides, disqualification pitfalls, volume/catalog numbering |
| `bid-document-generator` | Bid generation component |
| `bid-response-format-parser` | Tender response format parser component |

## Five-Stage Pipeline

```text
①Analyze           ②Pick style          ③Prepare data        ④Generate bid       ⑤Quality loop
run_analyze.py  →  tender-types.md  →  make_form.py /   →  generate_bid.py  →  check_bid.py /
(analysis+template) (three-question)   run_generate.py      or run_generate.py    evaluate_bid.py /
                                       (enterprise data)    (two paths)           finalize_navigation.py
```

- Stages ①③④⑤ are script-backed; stage ② is a writing decision — pick the right style before writing.
- Each stage's output is the next stage's input contract; when information is insufficient, **stop and ask** rather than invent.

## Deliverables

1. **Commercial bid** (docx) — commercial chapters required by the tender document;
2. **Technical bid** (docx) — technical chapters required by the tender document;
3. **Missing-items & filling guide** (docx, fill-in mode) — one field per cell, red ★ for required items, format validation, destroyed after round trip.

## Directory Structure

```text
.skills/                      # Skill set (self-contained, portable)
  bid-writing-suite/          # End-to-end skill (main), 19 scripts + 12 references
  skills_a/                   # Framework: two-volume generation / filling guide / validation
  bid-writing-guide/          # Writing methods and quality rules
  bid-document-generator/     # Bid generation component
  bid-response-format-parser/ # Format parsing component
  README.md
data_workspace/               # Data
  project_bidding_data/       #   Tender documents (read-only)
  enterprise_credit_data/     #   Enterprise credit library
  project_work_data/          #   Per-project workspace (analysis / template / output)
tools/                        # Helper scripts
```

## Environment & Installation

- **Python 3.9+** (OCR is an optional dependency)
- Install dependencies:

```bash
cd .skills/bid-writing-suite
python -m pip install -r requirements.txt
# Run the self-test (uses fictional data, does not touch real assets)
python scripts/self_test.py
```

## Quick Start

```bash
# ① Analyze: multi-format extraction + document analysis + format analysis
python .skills/bid-writing-suite/scripts/run_analyze.py --dir <tender-docs-dir> --out <project-output-dir>

# ② Pick the writing style: read references/tender-types.md, decide Engineering/Goods/Services
# ③ Prepare data: generate the missing-items guide; the user fills it and exports "已填数据.json"
python .skills/bid-writing-suite/scripts/make_form.py --template <bid-template.json> --out missing-items-guide.html

# ④ Generate: fill in and produce the commercial + technical bids
python .skills/bid-writing-suite/scripts/run_generate.py --template <bid-template.json> --project filled-data.json --out <project-output-dir> --type Goods --destroy-input

# ⑤ Quality check: consistency self-check + pre-opening checklist
python .skills/bid-writing-suite/scripts/check_bid.py --template <bid-template.json> --project filled-data.json --out <project-output-dir>/generated
```

## Data Storage & Privacy

| Information | Location | Lifecycle |
|---|---|---|
| Tender/procurement documents (raw) | `data_workspace/project_bidding_data/` | Read-only |
| Enterprise credit data | `data_workspace/enterprise_credit_data/` | Long-term |
| Project workspace | `data_workspace/project_work_data/<project>/` | Long-term |
| **Temporary filled data (sensitive)** | temp dir / filled-data.json | **Destroyed after round trip**, never stored |

## Contributing

1. Fork this repository;
2. Create a `Feat_xxx` branch;
3. Commit your code;
4. Create a Pull Request.

## Notes

- This project is for learning / competition (Huawei ICT) and may later be migrated to the Huawei ecosystem.
- The `SKILL.md` inside each skill directory is the authoritative reference for that skill.
