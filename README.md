# CRM Lifecycle ETL Pipeline

## Overview

A Python-based ETL pipeline that processes CRM data, improves data quality, identifies customer lifecycle stages, assigns team ownership, and loads the results into a relational SQLite warehouse.

The pipeline processes five CRM datasets and generates actionable work queues for eight business teams.

**Reference date:** `2026-11-16`

The reference date is configurable through a command-line argument to ensure reproducible results.

## Technology Stack

- Python 3.13
- Pandas
- SQLite
- SQL
- Pytest

## Project Structure

```text
crm-lifecycle-etl/
├── config/
│   └── routing_rules.json
├── data/
│   └── raw/
│       ├── leads.csv
│       ├── activities.csv
│       ├── opportunities.csv
│       ├── orders.csv
│       └── tickets.csv
├── docs/
│   ├── lifecycle_design.md
│   └── decisions.md
├── output/
│   ├── clean/
│   ├── queues/
│   ├── logs/
│   ├── crm_warehouse.db
│   ├── rejects.csv
│   ├── quality_issues.csv
│   ├── lead_scores.csv
│   └── lifecycle_routing.csv
├── sql/
│   └── analytics.sql
├── src/
│   ├── clean_data.py
│   ├── validate_data.py
│   ├── score_and_route.py
│   ├── build_warehouse.py
│   ├── run_analytics.py
│   └── run_pipeline.py
├── tests/
│   ├── test_cleaning.py
│   └── test_routing.py
├── requirements.txt
└── README.md
```

## Setup

Clone the repository and navigate to the project directory.

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

## Run the Pipeline

Execute the complete pipeline:

```powershell
python src/run_pipeline.py --as-of-date 2026-11-16
```

The reference date can be changed using the `--as-of-date` argument.

The pipeline executes five stages:

1. **Extract and standardize:** Loads the five raw CSV files, normalizes fields, and standardizes dates and amounts.
2. **Validate and deduplicate:** Validates records, identifies duplicate leads, remaps child records, and quarantines unusable records.
3. **Score and route:** Calculates activity-based lead scores, determines lifecycle stages, assigns teams and priorities, and generates work queues.
4. **Build warehouse:** Loads validated data into SQLite relational tables and checks foreign-key integrity and score coverage.
5. **Run analytics:** Executes the five business SQL queries and displays their results.

## Data Quality

The pipeline implements:

- Email normalization and validation.
- Phone number quality checks.
- Country and status standardization.
- Date and numeric amount validation.
- Lead deduplication using normalized email, name, and company.
- Canonical lead ID mapping.
- Child-record remapping.
- Duplicate and orphan-record detection.
- Rejection reasons and quality issue tracking.

Invalid records are not silently discarded. Rejected records and quality issues are exported separately.

## Lead Scoring

Activity weights are configurable in `config/routing_rules.json`.

| Activity | Points |
|---|---:|
| Web visit | 2 |
| Email open | 3 |
| Form submission | 10 |
| Call | 8 |
| Meeting | 12 |
| Demo request | 15 |

Activities after the reference date are excluded from scoring.

## Lifecycle Routing

Each canonical lead receives exactly one lifecycle stage, assigned team, priority, and routing reason.

Routing considers support severity, contract renewal dates, recent orders, customer status, open opportunities, lost status, and engagement score.

The routing rules are evaluated in priority order. The SQL qualification threshold and rule version are configurable.

## Warehouse

The SQLite database is stored at:

`output/crm_warehouse.db`

Tables:

- leads
- activities
- opportunities
- orders
- tickets
- lead_scores
- lifecycle_routing
- lead_id_map

The warehouse is rebuilt transactionally on each successful run. Foreign-key integrity and score coverage are checked before commit.

## Generated Outputs

- `output/clean/` – standardized source datasets.
- `output/validated_leads.csv` and related validated datasets – cleaned and validated records.
- `output/rejects.csv` – rejected records and reasons.
- `output/quality_issues.csv` – non-fatal data quality issues.
- `output/lead_scores.csv` – activity-based scores.
- `output/lifecycle_routing.csv` – lifecycle assignments and rule version.
- `output/queues/` – separate CSV work queues for eight teams.
- `output/logs/` – pipeline execution logs.
- `output/crm_warehouse.db` – SQLite warehouse.

## Analytics

The SQL analytics answer five business questions:

1. How many leads are in each lifecycle stage?
2. What is the workload per team and priority?
3. Which customers have contracts ending within the next 90 days, and what is their lifetime order value?
4. Which lead source produces the highest percentage of SQL-or-better leads?
5. Which customers have high-severity open support tickets, ranked by lifetime value?

Run the analytics independently:

```powershell
python src/run_analytics.py
```

## Testing

Run all automated tests:

```powershell
python -m pytest -v --basetemp=./pytest_temp
```

The test suite covers:

- Valid and invalid email handling.
- Rejection record preservation.
- Lead deduplication and child-record remapping.
- Activity scoring and future activity exclusion.
- Lifecycle routing conditions.
- Routing priority precedence.

**Latest verification:** 18 tests passed.

## Operational Considerations

The pipeline can be scheduled as a nightly Windows Task Scheduler job using:

```powershell
python C:\path\to\crm-lifecycle-etl\src\run_pipeline.py --as-of-date 2026-11-16
```

The orchestrator captures stage output in timestamped logs and stops execution when a stage fails. A non-zero process exit code can be used by the scheduler to identify failed runs.

Rule changes should use a new rule version and effective date. The routing output records the rule version used for each assignment.

## Assumptions and Limitations

- Email, normalized name, and company are used together for safe lead deduplication.
- Records without reliable email identifiers are not automatically merged.
- Leads with at least one valid order are treated as customers.
- High-severity open, pending, or escalated tickets take precedence over other routing conditions.
- Reactivation is not implemented because the available source data does not provide a sufficiently reliable reactivation signal.
- The current SQLite warehouse represents the latest successful pipeline state; it is not a full historical warehouse.

## Documentation

Additional design and implementation decisions are documented in:

- `docs/lifecycle_design.md`
- `docs/decisions.md`
