
from pathlib import Path
import sqlite3
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
DB_PATH = OUTPUT_DIR / "crm_warehouse.db"


def load_data(filename):
    path = OUTPUT_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    return pd.read_csv(path)


def create_tables(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS leads (
            lead_id TEXT PRIMARY KEY,
            first_name TEXT,
            last_name TEXT,
            email TEXT,
            phone TEXT,
            company TEXT,
            company_size REAL,
            industry TEXT,
            country TEXT,
            source TEXT,
            lead_status TEXT,
            created_date TEXT,
            owner TEXT
        );

        CREATE TABLE IF NOT EXISTS activities (
            activity_id TEXT PRIMARY KEY,
            lead_id TEXT NOT NULL,
            activity_type TEXT,
            activity_date TEXT,
            FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
        );

        CREATE TABLE IF NOT EXISTS opportunities (
            opp_id TEXT PRIMARY KEY,
            lead_id TEXT NOT NULL,
            stage TEXT,
            amount REAL,
            close_date TEXT,
            FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            lead_id TEXT NOT NULL,
            order_date TEXT,
            amount REAL,
            contract_end_date TEXT,
            FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
        );

        CREATE TABLE IF NOT EXISTS tickets (
            ticket_id TEXT PRIMARY KEY,
            lead_id TEXT NOT NULL,
            opened_date TEXT,
            status TEXT,
            severity TEXT,
            FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
        );

        CREATE TABLE IF NOT EXISTS lead_scores (
            lead_id TEXT PRIMARY KEY,
            lead_score REAL,
            FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
        );

        CREATE TABLE IF NOT EXISTS lifecycle_routing (
            lead_id TEXT PRIMARY KEY,
            email TEXT,
            company TEXT,
            lead_score REAL,
            lifecycle_stage TEXT,
            assigned_team TEXT,
            priority TEXT,
            routing_reason TEXT,
            FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
        );

        CREATE TABLE IF NOT EXISTS lead_id_map (
            source_lead_id TEXT PRIMARY KEY,
            canonical_lead_id TEXT NOT NULL,
            email_normalized TEXT,
            merge_reason TEXT,
            FOREIGN KEY (canonical_lead_id) REFERENCES leads(lead_id)
        );
    """)


def main():
    print("\nLOADING WAREHOUSE DATA")
    print("----------------------")

    # Load validated datasets.
    leads = load_data("validated_leads.csv")
    activities = load_data("validated_activities.csv")
    opportunities = load_data("validated_opportunities.csv")
    orders = load_data("validated_orders.csv")
    tickets = load_data("validated_tickets.csv")

    scores = load_data("lead_scores.csv")
    routing = load_data("lifecycle_routing.csv")
    lead_map = load_data("lead_id_map.csv")

    # Keep the existing warehouse schema unchanged.
    # Rule version is preserved in routing CSV and history snapshots.
    routing = routing.drop(
        columns=["rule_version"],
        errors="ignore"
    )

    # Build duplicate-to-canonical ID mapping.
    mapping_dict = dict(zip(
        lead_map["source_lead_id"],
        lead_map["canonical_lead_id"]
    ))

    # Assign canonical IDs to leads.
    leads["canonical_id"] = leads["lead_id"].replace(mapping_dict)

    # Keep one record per canonical lead.
    leads = (
        leads.sort_values("created_date")
        .drop_duplicates(subset="canonical_id", keep="first")
        .copy()
    )

    leads["lead_id"] = leads["canonical_id"]

    # Remove helper columns not required in warehouse.
    leads = leads.drop(
        columns=[
            "canonical_id",
            "email_normalized",
            "name_normalized",
            "company_normalized"
        ],
        errors="ignore"
    )

    # Keep only warehouse lead columns.
    leads = leads[
        [
            "lead_id",
            "first_name",
            "last_name",
            "email",
            "phone",
            "company",
            "company_size",
            "industry",
            "country",
            "source",
            "lead_status",
            "created_date",
            "owner"
        ]
    ]

    # Remap child records to canonical lead IDs.
    for df in [activities, opportunities, orders, tickets]:
        df["lead_id"] = df["lead_id"].replace(mapping_dict)

    # Remap score IDs to canonical lead IDs.
    scores["lead_id"] = scores["lead_id"].replace(mapping_dict)

    # Ensure every canonical lead has a score.
    # Leads without recorded activities receive score 0.
    scores = leads[["lead_id"]].merge(
        scores,
        on="lead_id",
        how="left"
    )

    scores["lead_score"] = (
        scores["lead_score"]
        .fillna(0)
        .astype(int)
    )

    # Prepare SQLite warehouse.
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        create_tables(conn)

        # Clear existing records in dependency order.
        tables = [
            "lead_scores",
            "lifecycle_routing",
            "activities",
            "opportunities",
            "orders",
            "tickets",
            "lead_id_map",
            "leads"
        ]

        for table in tables:
            conn.execute(f"DELETE FROM {table}")

        # Insert parent records before child records.
        datasets = [
            ("leads", leads),
            ("activities", activities),
            ("opportunities", opportunities),
            ("orders", orders),
            ("tickets", tickets),
            ("lead_scores", scores),
            ("lifecycle_routing", routing),
            ("lead_id_map", lead_map)
        ]

        for table_name, dataframe in datasets:
            dataframe.to_sql(
                table_name,
                conn,
                if_exists="append",
                index=False
            )

            print(
                f"{table_name}: {len(dataframe)} rows loaded"
            )

        # Verify foreign key relationships.
        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if violations:
            raise RuntimeError(
                f"Foreign key violations detected: {violations}"
            )

        # Verify score coverage.
        lead_count = conn.execute(
            "SELECT COUNT(*) FROM leads"
        ).fetchone()[0]

        score_count = conn.execute(
            "SELECT COUNT(*) FROM lead_scores"
        ).fetchone()[0]

        if lead_count != score_count:
            raise RuntimeError(
                f"Score coverage mismatch: "
                f"{score_count} scores for {lead_count} leads"
            )

        print("\nFOREIGN KEY CHECK: PASSED")
        print("SCORE COVERAGE CHECK: PASSED")

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    print("\nWAREHOUSE CREATED SUCCESSFULLY")
    print("Database:", DB_PATH)


if __name__ == "__main__":
    main()
