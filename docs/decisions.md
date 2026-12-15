
# Engineering Decisions and Trade-offs

## 1. Technology Selection

### Python and Pandas
Python was selected because it provides a straightforward approach to extracting, cleaning, validating, transforming, and analyzing CSV datasets.

Pandas was used for:
- Loading CSV files.
- Standardizing text and date fields.
- Validating records.
- Identifying duplicate records.
- Aggregating activity scores.
- Generating lifecycle routing and team queues.

### SQLite
SQLite was selected as the warehouse database because:
- It requires no separate database server.
- It supports relational tables and foreign keys.
- It is sufficient for the assignment's data volume.
- It allows SQL-based analytical queries.

### Pytest
Pytest is used to automate validation and routing tests.

---

## 2. Reference Date and Reproducibility

The assignment specifies 2026-11-16 as the reference date.

All date-dependent logic uses this fixed date instead of the system clock.

This ensures:
- Reproducible lifecycle routing.
- Consistent renewal-window calculations.
- Consistent activity scoring.
- Repeatable test results.

---

## 3. Lead Deduplication Strategy

### Decision

Duplicate leads are identified using:
- Normalized email address.
- Normalized first and last name.
- Normalized company name.

The earliest-created record is selected as the canonical record.

### Reason

Email alone may not be sufficient to distinguish shared or reused email addresses. Combining email with normalized name and company reduces accidental merges.

### Child Record Handling

After identifying duplicates, child records are mapped to the canonical lead ID.

This preserves the relationship between leads and their:
- Activities.
- Opportunities.
- Orders.
- Support tickets.

The original-to-canonical mapping is stored in `lead_id_map`.

Records without valid email addresses are not automatically merged.

---

## 4. Data Validation and Quarantine

### Decision

Unusable records are captured in `rejects.csv`, while non-fatal quality problems are captured in `quality_issues.csv`.

### Rejected Records

Examples include:
- Exact duplicate activity records.
- Activities referencing unknown lead IDs.
- Orders referencing unknown lead IDs.
- Tickets referencing unknown lead IDs.

### Quality Issues

Examples include:
- Missing email addresses.
- Invalid email addresses.
- Placeholder phone numbers.

### Reason

Separating rejected records from quality issues prevents potentially useful records from being unnecessarily discarded.

It also provides an audit trail for future data correction.

---

## 5. Lead Scoring Strategy

### Decision

Activity-based scoring uses fixed weights.

| Activity | Weight |
|---|---:|
| Web Visit | 2 |
| Email Open | 3 |
| Form Submit | 10 |
| Call | 8 |
| Meeting | 12 |
| Demo Request | 15 |

### Reason

Higher-intent actions such as demo requests and meetings receive more points than passive engagement such as web visits and email opens.

Activities after the reference date are excluded.

Leads without activities receive a score of zero.

The SQL qualification threshold is 60.

These weights are initial business assumptions and should be calibrated against historical conversion data.

---

## 6. Lifecycle Routing Strategy

### Decision

Routing rules are evaluated in a fixed priority order.

### Reason

A customer with an urgent support issue should be handled by Service before general account management or sales teams.

Similarly, customers approaching contract expiration should be routed to Renewals.

The routing engine assigns exactly one lifecycle stage, team, and priority to each canonical lead.

Every routing decision includes a readable reason.

---

## 7. Warehouse Loading and Idempotency

### Decision

The warehouse is rebuilt using a transactional delete-and-reload approach.

### Reason

The assignment uses a snapshot-style nightly ETL process.

Deleting existing warehouse records and inserting the current validated snapshot ensures repeated runs do not create duplicate records.

The process uses:
- Explicit SQLite foreign-key enforcement.
- Parent-before-child insertion order.
- Foreign-key integrity validation.
- Transaction commit after successful validation.
- Transaction rollback if loading fails.

The score table is also checked to ensure every canonical lead has a corresponding score.

---

## 8. Analytics Definitions

### Customer Lifetime Value

Customer lifetime value is calculated as the sum of all recorded order amounts for a customer.

The renewal analysis includes customers with at least one contract ending within 90 days of the reference date.

### SQL-or-Better Leads

For source-performance analysis, SQL-or-better is defined as a lead in one of these lifecycle stages:
- Qualified
- Sales Qualified
- Proposal
- Negotiation

Source conversion percentage is calculated as:

SQL-or-better leads from source / Total leads from source * 100

### High-Severity Open Tickets

Customers are included when they have at least one High-severity ticket with status:
- Open
- Pending
- Escalated

They are ranked by total recorded order value.

---

## 9. Limitations and Future Improvements

1. Lead scoring weights are rule-based and not yet trained using historical conversion outcomes.
2. SQLite is appropriate for this assignment but a production deployment may use PostgreSQL.
3. Email-based deduplication cannot identify every duplicate when email addresses are missing or incorrect.
4. The current lifecycle rules do not implement a separate Reactivation stage because no sufficiently reliable reactivation signal has been defined.
5. The current warehouse is a replaceable snapshot rather than a full historical slowly changing dimension model.
6. Future improvements could include configurable routing rules, monitoring dashboards, automated alerts, and incremental loading.
