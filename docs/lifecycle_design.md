
# CRM Lifecycle Design

## 1. Objective

The objective of this CRM lifecycle pipeline is to convert raw CRM extracts into clean, validated, and actionable customer data.

Every canonical lead is assigned exactly one lifecycle stage, one responsible team, and a priority. The pipeline uses lead information, marketing and sales activities, opportunities, orders, and support tickets to determine the appropriate lifecycle stage.

The reference date for all date-based decisions is **2026-11-16**. The pipeline does not depend on the machine's current date.

## 2. Lifecycle Stages and Routing Rules

Routing rules are evaluated in priority order. The first matching rule determines the lead's lifecycle stage and team.

| Order | Lifecycle Stage | Entry Condition | Assigned Team | Priority |
|---|---|---|---|---|
| 1 | Service | Customer has a High-severity ticket with Open, Pending, or Escalated status | Service | High |
| 2 | Renewal | Customer has a contract ending within the next 90 days | Renewals | High |
| 3 | Onboarding | Customer has placed an order within the last 30 days | Customer Success | High |
| 4 | Active Customer | Customer has at least one order but does not match the previous customer rules | Account Management | Medium |
| 5 | Negotiation | Lead has an open opportunity in Negotiation stage | Enterprise Sales | High |
| 6 | Proposal | Lead has an open opportunity in Proposal stage | Enterprise Sales | High |
| 7 | Qualified | Lead has an open opportunity in Qualification stage | Inside Sales | Medium |
| 8 | Lost | Lead status is Lost | Win-back | Low |
| 9 | Sales Qualified | Activity-based lead score is 60 or higher | Inside Sales | High |
| 10 | Nurture | Lead does not match any previous condition | Marketing Nurture | Low |

## 3. Lead Scoring Model

Activity engagement is used to calculate a lead score.

| Activity Type | Score |
|---|---:|
| Web Visit | 2 |
| Email Open | 3 |
| Form Submit | 10 |
| Call | 8 |
| Meeting | 12 |
| Demo Request | 15 |

The total score is calculated by adding the weights of all valid activities associated with a canonical lead.

Activities dated after the reference date are excluded from scoring.

A lead with no recorded activities receives a score of zero.

The Sales Qualified threshold is 60 points.

## 4. Routing Priority

The routing engine follows a deterministic rule order.

Customer service issues take precedence over commercial routing because high-severity support problems require immediate attention.

Renewals take precedence over onboarding and general account management because upcoming contract expirations require timely action.

Recent orders are assigned to Customer Success for onboarding. Other existing customers are assigned to Account Management.

Open sales opportunities take precedence over general lead qualification.

The final fallback is Marketing Nurture.

## 5. Data Quality and Deduplication

- Email addresses are trimmed and normalized to lowercase.
- Invalid or missing email addresses are retained with quality flags.
- Placeholder phone numbers are flagged rather than treated as valid contact information.
- Country names and codes are standardized.
- Dates are parsed into a consistent format.
- Currency values are converted into numeric amounts.
- Duplicate leads are identified using normalized email, name, and company.
- The earliest-created record is selected as the canonical lead.
- Child records are remapped to canonical lead IDs.
- Invalid duplicate records and orphan child records are captured in the rejects output.
- No rejected record is silently discarded.

## 6. Warehouse Design

The SQLite warehouse contains the following relational tables:

- `leads`: Canonical lead records.
- `activities`: Marketing and sales engagement records.
- `opportunities`: Sales opportunity information.
- `orders`: Customer order and contract information.
- `tickets`: Customer support tickets.
- `lead_scores`: Activity-based scores for all canonical leads.
- `lifecycle_routing`: Lifecycle stage, assigned team, priority, and routing reason.
- `lead_id_map`: Original-to-canonical lead ID mappings.

Child tables reference the canonical lead ID through foreign keys.

## 7. Assumptions

1. Email address combined with normalized name and company is sufficient to identify duplicate lead records. Records without a usable email are not automatically merged.
2. The earliest valid created date determines the canonical record when duplicate leads are identified.
3. High-severity tickets with Open, Pending, or Escalated status require Service team ownership.
4. The renewal window is defined as the next 90 calendar days from 2026-11-16.
5. An order placed within the previous 30 days indicates a recent customer onboarding requirement.
6. Future-dated activities are excluded from lead scoring.
7. SQL-or-better leads for source analytics are defined as leads in Qualified, Sales Qualified, Proposal, or Negotiation lifecycle stages.

## 8. Business Questions for Stakeholders

1. Should high-value customers receive a dedicated priority tier even when they have no open support ticket?
2. Should leads with missing or invalid email addresses be enriched through another trusted source?
3. Should the lead scoring weights and SQL threshold be reviewed periodically using actual conversion data?
4. Should the 90-day renewal window vary based on contract value or customer segment?
5. Should a separate Reactivation stage be introduced when a previously inactive lead shows new engagement?

## 9. Operational Considerations

- The pipeline uses a fixed reference date for reproducible results.
- Warehouse loads replace existing snapshots rather than append duplicate records.
- Foreign key checks validate relationships after loading.
- Score coverage checks ensure every canonical lead has a score.
- Rejected records and quality issues are retained for investigation.
- Lifecycle routing reasons provide an explanation for each assignment.
