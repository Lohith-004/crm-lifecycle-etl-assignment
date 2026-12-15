
from pathlib import Path
import pandas as pd

DATA_DIR = Path("data/raw")

FILES = [
    "leads.csv",
    "activities.csv",
    "opportunities.csv",
    "orders.csv",
    "tickets.csv",
]

# Load master leads
leads = pd.read_csv(DATA_DIR / "leads.csv", dtype=str)
known_lead_ids = set(leads["lead_id"].dropna().str.strip())

print("=" * 65)
print("CRM LIFECYCLE ETL - CONSOLIDATED DATA PROFILE")
print("=" * 65)

for filename in FILES:
    path = DATA_DIR / filename

    df = pd.read_csv(path, dtype=str)

    print(f"\n{'=' * 55}")
    print(f"FILE: {filename}")
    print(f"{'=' * 55}")

    print("Rows:", len(df))
    print("Columns:", len(df.columns))
    print("Column names:", df.columns.tolist())

    print("\nMissing values:")
    print(df.isna().sum().to_string())

    print("\nExact duplicate rows:", df.duplicated().sum())

    # Check duplicate primary IDs
    id_column = {
        "leads.csv": "lead_id",
        "activities.csv": "activity_id",
        "opportunities.csv": "opp_id",
        "orders.csv": "order_id",
        "tickets.csv": "ticket_id",
    }[filename]

    print(
        f"Duplicate {id_column}:",
        df[id_column].duplicated().sum()
    )

    # Check child records referencing unknown leads
    if id_column != "lead_id":
        referenced_ids = set(df["lead_id"].dropna().str.strip())
        orphan_ids = referenced_ids - known_lead_ids

        print("Unknown lead IDs:", sorted(orphan_ids))
        print("Number of unknown lead IDs:", len(orphan_ids))

    # Show categorical values
    for column in [
        "lead_status",
        "activity_type",
        "stage",
        "status",
        "severity",
        "country",
    ]:
        if column in df.columns:
            print(f"\nUnique values in {column}:")
            print(sorted(df[column].dropna().unique().tolist()))

    print("\nSample records:")
    print(df.head(3).to_string(index=False))

print("\n" + "=" * 65)
print("CONSOLIDATED PROFILE COMPLETED")
print("=" * 65)
