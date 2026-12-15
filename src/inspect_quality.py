
from pathlib import Path
import pandas as pd

DATA_DIR = Path("data/raw")
AS_OF_DATE = pd.Timestamp("2026-11-16")

leads = pd.read_csv(DATA_DIR / "leads.csv", dtype=str)
activities = pd.read_csv(DATA_DIR / "activities.csv", dtype=str)

# ---------------------------------------
# 1. LEAD DATA QUALITY
# ---------------------------------------

print("\n========== LEAD QUALITY CHECKS ==========")

# Normalize email for duplicate detection
leads["email_normalized"] = (
    leads["email"]
    .fillna("")
    .str.strip()
    .str.lower()
)

# Find missing emails
missing_email = leads["email_normalized"].eq("").sum()
print("Missing emails:", missing_email)

# Find invalid emails
email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

invalid_email = (
    leads["email_normalized"].ne("")
    & ~leads["email_normalized"].str.match(email_pattern)
)

print("Invalid emails:", invalid_email.sum())

# Find duplicate email groups
duplicate_emails = leads[
    leads["email_normalized"].ne("")
    & leads["email_normalized"].duplicated(keep=False)
].sort_values("email_normalized")

print("\nDuplicate email records:")
print(
    duplicate_emails[
        ["lead_id", "email_normalized"]
    ].to_string(index=False)
)

# Check invalid phone placeholders
phone = leads["phone"].fillna("").str.strip()
invalid_phone = phone.isin(["12345", "00000", "N/A", "NA"])

print("\nPlaceholder phone numbers:", invalid_phone.sum())

# Check company size
company_size = pd.to_numeric(
    leads["company_size"], errors="coerce"
)

print("Missing/invalid company size:", company_size.isna().sum())
print("Non-positive company size:", (company_size <= 0).sum())

# Check created dates
created_dates = pd.to_datetime(
    leads["created_date"],
    format="mixed",
    errors="coerce",
    dayfirst=True
)

print("Invalid created dates:", created_dates.isna().sum())
print(
    "Future created dates:",
    (created_dates > AS_OF_DATE).sum()
)

# ---------------------------------------
# 2. ACTIVITY DATA QUALITY
# ---------------------------------------

print("\n========== ACTIVITY QUALITY CHECKS ==========")

# Duplicate activity IDs
duplicate_activity_ids = activities[
    activities["activity_id"].duplicated(keep=False)
]

print(
    "Records with duplicate activity IDs:",
    len(duplicate_activity_ids)
)

# Exact duplicate records
print(
    "Exact duplicate activity rows:",
    activities.duplicated().sum()
)

# Future activities
activity_dates = pd.to_datetime(
    activities["activity_date"],
    format="mixed",
    errors="coerce",
    dayfirst=True
)

print("Invalid activity dates:", activity_dates.isna().sum())
print(
    "Future activities:",
    (activity_dates > AS_OF_DATE).sum()
)

# Unexpected activity types
valid_types = {
    "web_visit",
    "email_open",
    "form_submit",
    "call",
    "meeting",
    "demo_request"
}

actual_types = set(
    activities["activity_type"].dropna().str.strip().str.lower()
)

print("Unexpected activity types:", actual_types - valid_types)

# Activities referring to unknown leads
known_leads = set(leads["lead_id"].dropna())
activity_leads = set(activities["lead_id"].dropna())

orphan_activities = activity_leads - known_leads

print("Activities with unknown lead IDs:", len(orphan_activities))
print("Unknown lead IDs:", sorted(orphan_activities))

print("\n========== QUALITY CHECK COMPLETE ==========")

print("\n========== DUPLICATE ACTIVITY INVESTIGATION ==========")

duplicate_activity_details = activities[
    activities["activity_id"].duplicated(keep=False)
].sort_values("activity_id")

print(duplicate_activity_details.to_string(index=False))


print("\n========== DUPLICATE LEAD INVESTIGATION ==========")

duplicate_lead_details = leads[
    leads["email_normalized"].ne("")
    & leads["email_normalized"].duplicated(keep=False)
].sort_values("email_normalized")

print(
    duplicate_lead_details[
        [
            "lead_id",
            "first_name",
            "last_name",
            "email_normalized",
            "company",
            "created_date",
            "lead_status"
        ]
    ].to_string(index=False)
)