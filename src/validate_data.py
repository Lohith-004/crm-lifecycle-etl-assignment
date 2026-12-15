
from pathlib import Path
import json
import re
import pandas as pd

AS_OF_DATE = pd.Timestamp("2026-11-16")

BASE_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = BASE_DIR / "output" / "clean"
OUTPUT_DIR = BASE_DIR / "output"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_clean_file(filename):
    path = CLEAN_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing cleaned file: {path}")

    return pd.read_csv(path)


def valid_email(value):
    if pd.isna(value):
        return False

    value = str(value).strip()

    return bool(
        re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", value)
    )


def add_reject(rejects, source, record_id, lead_id, reason, row):
    rejects.append({
        "source_file": source,
        "record_id": record_id,
        "lead_id": lead_id,
        "reason": reason,
        "record_json": json.dumps(
            row.to_dict(),
            default=str
        )
    })


def main():

    # Load standardized datasets
    leads = load_clean_file("leads.csv")
    activities = load_clean_file("activities.csv")
    opportunities = load_clean_file("opportunities.csv")
    orders = load_clean_file("orders.csv")
    tickets = load_clean_file("tickets.csv")

    rejects = []
    quality_issues = []

    # -------------------------------------------------
    # 1. Validate leads
    # -------------------------------------------------

    valid_leads = leads.copy()

    for _, row in valid_leads.iterrows():

        if not valid_email(row["email"]):
            quality_issues.append({
                "source_file": "leads.csv",
                "record_id": row["lead_id"],
                "field": "email",
                "issue": "Missing or invalid email",
                "severity": "Medium"
            })

        phone = row["phone"]

        if pd.notna(phone):
            phone_digits = re.sub(r"\D", "", str(phone))

            if phone_digits in ["12345", "00000"]:
                quality_issues.append({
                    "source_file": "leads.csv",
                    "record_id": row["lead_id"],
                    "field": "phone",
                    "issue": "Placeholder phone number",
                    "severity": "Low"
                })

                valid_leads.loc[
                    valid_leads["lead_id"] == row["lead_id"],
                    "phone"
                ] = pd.NA

        if pd.isna(row["created_date"]):
            add_reject(
                rejects,
                "leads.csv",
                row["lead_id"],
                row["lead_id"],
                "Invalid created_date",
                row
            )

    # Keep leads with valid creation dates.
    valid_leads = valid_leads[
        valid_leads["created_date"].notna()
    ].copy()

    # -------------------------------------------------
    # 2. Create duplicate lead mapping
    # -------------------------------------------------

    valid_leads["email_normalized"] = (
        valid_leads["email"]
        .fillna("")
        .str.strip()
        .str.lower()
    )

    valid_leads["name_normalized"] = (
        valid_leads["first_name"].fillna("").str.strip().str.lower()
        + " "
        + valid_leads["last_name"].fillna("").str.strip().str.lower()
    )

    valid_leads["company_normalized"] = (
        valid_leads["company"].fillna("").str.strip().str.lower()
    )

    mergeable = valid_leads[
        valid_leads["email_normalized"].apply(valid_email)
    ]

    duplicate_groups = mergeable.groupby(
        "email_normalized"
    )

    lead_mapping = []

    for email, group in duplicate_groups:

        # Only merge when email, name and company match.
        identities = group[
            ["name_normalized", "company_normalized"]
        ].drop_duplicates()

        if len(group) > 1 and len(identities) == 1:

            group = group.sort_values(
                ["created_date", "lead_id"]
            )

            canonical_id = group.iloc[0]["lead_id"]

            for _, row in group.iterrows():
                lead_mapping.append({
                    "source_lead_id": row["lead_id"],
                    "canonical_lead_id": canonical_id,
                    "email_normalized": email,
                    "merge_reason": "Same email, name and company; earliest record retained"
                })

    mapping_df = pd.DataFrame(lead_mapping)

    if not mapping_df.empty:
        mapping_dict = dict(zip(
            mapping_df["source_lead_id"],
            mapping_df["canonical_lead_id"]
        ))
    else:
        mapping_dict = {}

    # -------------------------------------------------
    # 3. Validate child records
    # -------------------------------------------------

    parent_ids = set(leads["lead_id"].dropna())

    def validate_child(df, filename, id_column, date_column):

        accepted = df.copy()

        # Remove exact duplicate rows, but record them.
        duplicate_rows = accepted[
            accepted.duplicated(keep="first")
        ]

        for _, row in duplicate_rows.iterrows():
            add_reject(
                rejects,
                filename,
                row[id_column],
                row["lead_id"],
                "Exact duplicate record",
                row
            )

        accepted = accepted.drop_duplicates(keep="first")

        # Conflicting duplicate IDs: quarantine all records
        # that share the duplicated ID.
        duplicated_ids = accepted[
            accepted.duplicated(subset=[id_column], keep=False)
        ]

        conflicting_ids = set(duplicated_ids[id_column])

        for _, row in duplicated_ids.iterrows():
            add_reject(
                rejects,
                filename,
                row[id_column],
                row["lead_id"],
                "Conflicting duplicate record ID",
                row
            )

        accepted = accepted[
            ~accepted[id_column].isin(conflicting_ids)
        ].copy()

        # Check parent relationship.
        orphan_rows = accepted[
            ~accepted["lead_id"].isin(parent_ids)
        ]

        for _, row in orphan_rows.iterrows():
            add_reject(
                rejects,
                filename,
                row[id_column],
                row["lead_id"],
                "Orphan record: lead_id does not exist",
                row
            )

        accepted = accepted[
            accepted["lead_id"].isin(parent_ids)
        ].copy()

        # Check required date.
        invalid_dates = accepted[
            accepted[date_column].isna()
        ]

        for _, row in invalid_dates.iterrows():
            add_reject(
                rejects,
                filename,
                row[id_column],
                row["lead_id"],
                f"Invalid {date_column}",
                row
            )

        accepted = accepted[
            accepted[date_column].notna()
        ].copy()

        # Remap duplicate leads to canonical IDs.
        accepted["lead_id"] = accepted["lead_id"].replace(
            mapping_dict
        )

        return accepted

    activities_clean = validate_child(
        activities, "activities.csv", "activity_id", "activity_date"
    )

    opportunities_clean = validate_child(
        opportunities, "opportunities.csv", "opp_id", "close_date"
    )

    orders_clean = validate_child(
        orders, "orders.csv", "order_id", "order_date"
    )

    tickets_clean = validate_child(
        tickets, "tickets.csv", "ticket_id", "opened_date"
    )

    # -------------------------------------------------
    # 4. Validate amounts
    # -------------------------------------------------

    for filename, df, id_column in [
        ("opportunities.csv", opportunities_clean, "opp_id"),
        ("orders.csv", orders_clean, "order_id")
    ]:

        invalid_amounts = df[
            df["amount"].isna() | (df["amount"] < 0)
        ]

        for _, row in invalid_amounts.iterrows():
            add_reject(
                rejects,
                filename,
                row[id_column],
                row["lead_id"],
                "Missing or negative amount",
                row
            )

    opportunities_clean = opportunities_clean[
        opportunities_clean["amount"].notna()
        & (opportunities_clean["amount"] >= 0)
    ].copy()

    orders_clean = orders_clean[
        orders_clean["amount"].notna()
        & (orders_clean["amount"] >= 0)
    ].copy()

    # -------------------------------------------------
    # 5. Save outputs
    # -------------------------------------------------

    valid_leads.to_csv(
        OUTPUT_DIR / "validated_leads.csv",
        index=False
    )

    activities_clean.to_csv(
        OUTPUT_DIR / "validated_activities.csv",
        index=False
    )

    opportunities_clean.to_csv(
        OUTPUT_DIR / "validated_opportunities.csv",
        index=False
    )

    orders_clean.to_csv(
        OUTPUT_DIR / "validated_orders.csv",
        index=False
    )

    tickets_clean.to_csv(
        OUTPUT_DIR / "validated_tickets.csv",
        index=False
    )

    mapping_df.to_csv(
        OUTPUT_DIR / "lead_id_map.csv",
        index=False
    )

    pd.DataFrame(rejects).to_csv(
        OUTPUT_DIR / "rejects.csv",
        index=False
    )

    pd.DataFrame(quality_issues).to_csv(
        OUTPUT_DIR / "quality_issues.csv",
        index=False
    )

    print("\nVALIDATION SUMMARY")
    print("------------------")

    print("Original leads:", len(leads))
    print("Validated leads:", len(valid_leads))
    print("Lead mappings:", len(mapping_df))

    print("Original activities:", len(activities))
    print("Validated activities:", len(activities_clean))

    print("Validated opportunities:", len(opportunities_clean))
    print("Validated orders:", len(orders_clean))
    print("Validated tickets:", len(tickets_clean))

    print("Rejected records:", len(rejects))
    print("Quality issues:", len(quality_issues))

    print("\nValidation outputs saved in:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
