
from pathlib import Path
import argparse
import json
import pandas as pd

AS_OF_DATE = pd.Timestamp("2026-11-16")

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
CONFIG_PATH = BASE_DIR / "config" / "routing_rules.json"


def load_rules():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing rules file: {CONFIG_PATH}")

    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        rules = json.load(file)

    required = [
        "rule_version",
        "effective_date",
        "sql_score_threshold",
        "activity_weights"
    ]

    for key in required:
        if key not in rules:
            raise ValueError(f"Missing configuration key: {key}")

    return rules


def load_data(filename):
    path = OUTPUT_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    return pd.read_csv(path)


def calculate_activity_scores(
    activities,
    as_of_date=AS_OF_DATE,
    activity_weights=None
):
    activities = activities.copy()

    if activity_weights is None:
        activity_weights = {
            "web_visit": 2,
            "email_open": 3,
            "form_submit": 10,
            "call": 8,
            "meeting": 12,
            "demo_request": 15
        }

    activities["activity_date"] = pd.to_datetime(
        activities["activity_date"],
        errors="coerce"
    )

    activities = activities[
        activities["activity_date"].notna()
        & (activities["activity_date"] <= as_of_date)
    ].copy()

    activities["points"] = (
        activities["activity_type"]
        .map(activity_weights)
        .fillna(0)
    )

    scores = (
        activities.groupby("lead_id")["points"]
        .sum()
        .reset_index()
    )

    return scores.rename(columns={"points": "lead_score"})


def assign_lifecycle_stage(
    lead,
    score,
    opportunities,
    orders,
    tickets,
    as_of_date=AS_OF_DATE,
    sql_score_threshold=60
):
    lead_id = lead["lead_id"]

    customer_orders = orders[orders["lead_id"] == lead_id]
    customer_tickets = tickets[tickets["lead_id"] == lead_id]
    customer_opportunities = opportunities[
        opportunities["lead_id"] == lead_id
    ]

    urgent_tickets = customer_tickets[
        customer_tickets["severity"].str.lower().eq("high")
        & customer_tickets["status"].str.lower().isin(
            ["open", "pending", "escalated"]
        )
    ]

    if not urgent_tickets.empty:
        return "Service", "Service", "High", "High-severity open support ticket"

    if not customer_orders.empty:
        contract_dates = pd.to_datetime(
            customer_orders["contract_end_date"],
            errors="coerce"
        )

        renewal_window = contract_dates[
            (contract_dates >= as_of_date)
            & (
                contract_dates
                <= as_of_date + pd.Timedelta(days=90)
            )
        ]

        if not renewal_window.empty:
            return "Renewal", "Renewals", "High", "Contract ending within 90 days"

    if not customer_orders.empty:
        order_dates = pd.to_datetime(
            customer_orders["order_date"],
            errors="coerce"
        )

        recent_orders = order_dates[
            (order_dates >= as_of_date - pd.Timedelta(days=30))
            & (order_dates <= as_of_date)
        ]

        if not recent_orders.empty:
            return "Onboarding", "Customer Success", "High", "Recent customer order"

    if not customer_orders.empty:
        return "Active Customer", "Account Management", "Medium", "Existing customer"

    open_opportunities = customer_opportunities[
        ~customer_opportunities["stage"].str.lower().isin(
            ["closed won", "closed lost"]
        )
    ]

    if not open_opportunities.empty:
        stages = open_opportunities["stage"].str.lower()

        if stages.eq("negotiation").any():
            return "Negotiation", "Enterprise Sales", "High", "Opportunity in negotiation"

        if stages.eq("proposal").any():
            return "Proposal", "Enterprise Sales", "High", "Opportunity in proposal"

        if stages.eq("qualification").any():
            return "Qualified", "Inside Sales", "Medium", "Opportunity in qualification"

    if str(lead["lead_status"]).lower() == "lost":
        return "Lost", "Win-back", "Low", "Lead previously marked lost"

    if score >= sql_score_threshold:
        return (
            "Sales Qualified",
            "Inside Sales",
            "High",
            f"Engagement score reached {sql_score_threshold}"
        )

    return (
        "Nurture",
        "Marketing Nurture",
        "Low",
        "No higher-priority lifecycle condition"
    )


def main(as_of_date=AS_OF_DATE):

    rules = load_rules()

    rule_version = rules["rule_version"]
    sql_score_threshold = int(rules["sql_score_threshold"])
    activity_weights = rules["activity_weights"]

    print("Rule version:", rule_version)
    print("SQL score threshold:", sql_score_threshold)
    print("Reference date:", as_of_date.date())

    leads = load_data("validated_leads.csv")
    activities = load_data("validated_activities.csv")
    opportunities = load_data("validated_opportunities.csv")
    orders = load_data("validated_orders.csv")
    tickets = load_data("validated_tickets.csv")
    lead_map = load_data("lead_id_map.csv")

    mapping_dict = dict(zip(
        lead_map["source_lead_id"],
        lead_map["canonical_lead_id"]
    ))

    for df in [activities, opportunities, orders, tickets]:
        df["lead_id"] = df["lead_id"].replace(mapping_dict)

    leads["canonical_id"] = leads["lead_id"].replace(mapping_dict)

    leads = (
        leads.sort_values("created_date")
        .drop_duplicates(subset="canonical_id", keep="first")
        .copy()
    )

    leads["lead_id"] = leads["canonical_id"]
    leads = leads.drop(columns=["canonical_id"])

    scores = calculate_activity_scores(
        activities,
        as_of_date,
        activity_weights
    )

    # Ensure every canonical lead has a score, including zero.
    scores = (
        leads[["lead_id"]]
        .merge(scores, on="lead_id", how="left")
        .fillna({"lead_score": 0})
    )

    scores["lead_score"] = scores["lead_score"].astype(int)

    scores.to_csv(OUTPUT_DIR / "lead_scores.csv", index=False)

    score_dict = dict(zip(scores["lead_id"], scores["lead_score"]))

    routing_results = []

    for _, lead in leads.iterrows():
        lead_id = lead["lead_id"]
        score = score_dict.get(lead_id, 0)

        stage, team, priority, reason = assign_lifecycle_stage(
            lead,
            score,
            opportunities,
            orders,
            tickets,
            as_of_date,
            sql_score_threshold
        )

        routing_results.append({
            "lead_id": lead_id,
            "email": lead["email"],
            "company": lead["company"],
            "lead_score": score,
            "lifecycle_stage": stage,
            "assigned_team": team,
            "priority": priority,
            "routing_reason": reason,
            "rule_version": rule_version
        })

    routing_df = pd.DataFrame(routing_results)

    routing_df.to_csv(
        OUTPUT_DIR / "lifecycle_routing.csv",
        index=False
    )

    queue_dir = OUTPUT_DIR / "queues"
    queue_dir.mkdir(parents=True, exist_ok=True)

    teams = [
        "Inside Sales",
        "Enterprise Sales",
        "Customer Success",
        "Service",
        "Renewals",
        "Win-back",
        "Account Management",
        "Marketing Nurture"
    ]

    priority_order = {"High": 1, "Medium": 2, "Low": 3}

    for team in teams:
        team_queue = routing_df[
            routing_df["assigned_team"] == team
        ].copy()

        team_queue["priority_rank"] = (
            team_queue["priority"].map(priority_order)
        )

        team_queue = team_queue.sort_values(
            ["priority_rank", "lead_score"],
            ascending=[True, False]
        )

        team_queue = team_queue.drop(columns=["priority_rank"])

        filename = (
            team.lower().replace(" ", "_") + "_queue.csv"
        )

        team_queue.to_csv(queue_dir / filename, index=False)

        print(f"{team}: {len(team_queue)} leads -> {filename}")

    print("\nLIFECYCLE ROUTING SUMMARY")
    print("-------------------------")
    print("Canonical leads:", len(leads))
    print("Routed leads:", len(routing_df))
    print("Unique lead IDs:", routing_df["lead_id"].nunique())

    print("\nLeads by lifecycle stage:")
    print(routing_df["lifecycle_stage"].value_counts().to_string())

    print("\nWorkload by team:")
    print(routing_df["assigned_team"].value_counts().to_string())

    print("\nPriority distribution:")
    print(routing_df["priority"].value_counts().to_string())

    print("\nSaved:", OUTPUT_DIR / "lifecycle_routing.csv")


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
