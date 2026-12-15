
from pathlib import Path
import pandas as pd
import argparse

# Assignment reference date
AS_OF_DATE = pd.Timestamp("2026-11-16")

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "output" / "clean"

CLEAN_DIR.mkdir(parents=True, exist_ok=True)


def load_csv(filename):
    """Load a CSV while preserving original values as strings."""
    path = RAW_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing input file: {path}")

    return pd.read_csv(path, dtype=str)


def normalize_text(df, columns):
    """Trim whitespace and convert empty strings to null."""
    for column in columns:
        if column in df.columns:
            df[column] = df[column].str.strip()
            df[column] = df[column].replace("", pd.NA)

    return df


def normalize_country(value):
    """Standardize country names."""
    if pd.isna(value):
        return pd.NA

    country = str(value).strip().lower()

    country_mapping = {
        "in": "India",
        "india": "India",
        "us": "United States",
        "usa": "United States",
        "united states": "United States",
        "uk": "United Kingdom",
        "united kingdom": "United Kingdom",
        "germany": "Germany",
        "uae": "United Arab Emirates",
    }

    return country_mapping.get(country, str(value).strip())


def parse_dates(df, columns):
    """Parse mixed date formats without using the system clock."""
    for column in columns:
        df[column] = pd.to_datetime(
            df[column],
            format="mixed",
            errors="coerce",
            dayfirst=True
        )

    return df


def main(as_of_date=AS_OF_DATE):
    files = {
        "leads": "leads.csv",
        "activities": "activities.csv",
        "opportunities": "opportunities.csv",
        "orders": "orders.csv",
        "tickets": "tickets.csv",
    }

    data = {}

    # STEP 1: EXTRACT
    print("\n========== EXTRACTING DATA ==========")

    for name, filename in files.items():
        data[name] = load_csv(filename)
        print(f"{name}: {len(data[name])} rows loaded")

    # STEP 2: STANDARDIZE LEADS
    print("\n========== STANDARDIZING LEADS ==========")

    leads = data["leads"]

    normalize_text(
        leads,
        [
            "first_name", "last_name", "email", "phone",
            "company", "industry", "country", "source",
            "lead_status", "owner"
        ]
    )

    leads["email"] = leads["email"].str.lower()
    leads["lead_status"] = leads["lead_status"].str.lower().str.title()
    leads["country"] = leads["country"].apply(normalize_country)

    leads["company_size"] = pd.to_numeric(
        leads["company_size"],
        errors="coerce"
    )

    parse_dates(leads, ["created_date"])

    # STEP 3: STANDARDIZE ACTIVITIES
    print("\n========== STANDARDIZING ACTIVITIES ==========")

    activities = data["activities"]

    normalize_text(
        activities,
        ["activity_id", "lead_id", "activity_type"]
    )

    activities["activity_type"] = (
        activities["activity_type"].str.lower()
    )

    parse_dates(activities, ["activity_date"])

    # STEP 4: STANDARDIZE OPPORTUNITIES
    print("\n========== STANDARDIZING OPPORTUNITIES ==========")

    opportunities = data["opportunities"]

    normalize_text(
        opportunities,
        ["opp_id", "lead_id", "stage", "amount"]
    )

    opportunities["stage"] = opportunities["stage"].str.title()

    opportunities["amount"] = pd.to_numeric(
        opportunities["amount"]
        .str.replace(r"[$,]", "", regex=True),
        errors="coerce"
    )

    parse_dates(opportunities, ["close_date"])

    # STEP 5: STANDARDIZE ORDERS
    print("\n========== STANDARDIZING ORDERS ==========")

    orders = data["orders"]

    normalize_text(
        orders,
        ["order_id", "lead_id", "amount"]
    )

    orders["amount"] = pd.to_numeric(
        orders["amount"].str.replace(r"[$,]", "", regex=True),
        errors="coerce"
    )

    parse_dates(
        orders,
        ["order_date", "contract_end_date"]
    )

    # STEP 6: STANDARDIZE TICKETS
    print("\n========== STANDARDIZING TICKETS ==========")

    tickets = data["tickets"]

    normalize_text(
        tickets,
        ["ticket_id", "lead_id", "status", "severity"]
    )

    tickets["status"] = tickets["status"].str.title()
    tickets["severity"] = tickets["severity"].str.title()

    parse_dates(tickets, ["opened_date"])

    # STEP 7: SAVE STANDARDIZED DATA
    print("\n========== SAVING STANDARDIZED DATA ==========")

    for name, df in data.items():
        output_path = CLEAN_DIR / f"{name}.csv"
        df.to_csv(output_path, index=False)
        print(f"Saved {name}: {len(df)} rows -> {output_path}")

    print("\n========== EXTRACTION AND STANDARDIZATION COMPLETE ==========")
    print("Reference date:", as_of_date.date())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--as-of-date",
        default="2026-11-16",
        help="Reference date in YYYY-MM-DD format"
    )

    args = parser.parse_args()
    reference_date = pd.Timestamp(args.as_of_date)

    main(as_of_date=reference_date)
