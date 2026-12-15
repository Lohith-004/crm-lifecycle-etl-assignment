
import pandas as pd
import pytest

from src.score_and_route import (
    calculate_activity_scores,
    assign_lifecycle_stage
)


# --------------------------------------------------
# TEST 1: Activity scoring
# --------------------------------------------------

def test_activity_weights():
    activities = pd.DataFrame({
        "lead_id": ["L001", "L001", "L001", "L001", "L001", "L001"],
        "activity_type": [
            "web_visit",
            "email_open",
            "form_submit",
            "call",
            "meeting",
            "demo_request"
        ],
        "activity_date": [
            "2026-11-10",
            "2026-11-10",
            "2026-11-10",
            "2026-11-10",
            "2026-11-10",
            "2026-11-10"
        ]
    })

    result = calculate_activity_scores(activities)

    # 2 + 3 + 10 + 8 + 12 + 15 = 50
    assert result.iloc[0]["lead_score"] == 50


# --------------------------------------------------
# TEST 2: Future activities are excluded
# --------------------------------------------------

def test_future_activities_excluded():
    activities = pd.DataFrame({
        "lead_id": ["L001", "L001"],
        "activity_type": ["web_visit", "demo_request"],
        "activity_date": [
            "2026-11-10",
            "2026-11-20"
        ]
    })

    result = calculate_activity_scores(activities)

    assert result.iloc[0]["lead_score"] == 2


# --------------------------------------------------
# TEST 3: Empty activities
# --------------------------------------------------

def test_empty_activities():
    activities = pd.DataFrame(
        columns=[
            "lead_id",
            "activity_type",
            "activity_date"
        ]
    )

    result = calculate_activity_scores(activities)

    assert result.empty


# --------------------------------------------------
# Shared test data
# --------------------------------------------------

def make_lead(lead_id="L001", status="New"):
    return pd.Series({
        "lead_id": lead_id,
        "lead_status": status
    })


def empty_opportunities():
    return pd.DataFrame(
        columns=["lead_id", "stage"]
    )


def empty_orders():
    return pd.DataFrame(
        columns=[
            "lead_id",
            "order_date",
            "contract_end_date"
        ]
    )


def empty_tickets():
    return pd.DataFrame(
        columns=[
            "lead_id",
            "severity",
            "status"
        ]
    )


# --------------------------------------------------
# TEST 4: High-severity ticket gets Service routing
# --------------------------------------------------

def test_high_severity_ticket_routes_to_service():
    lead = make_lead()

    tickets = pd.DataFrame({
        "lead_id": ["L001"],
        "severity": ["High"],
        "status": ["Open"]
    })

    result = assign_lifecycle_stage(
        lead,
        80,
        empty_opportunities(),
        empty_orders(),
        tickets
    )

    assert result[0] == "Service"
    assert result[1] == "Service"
    assert result[2] == "High"


# --------------------------------------------------
# TEST 5: Upcoming renewal gets Renewals routing
# --------------------------------------------------

def test_upcoming_contract_routes_to_renewals():
    lead = make_lead()

    orders = pd.DataFrame({
        "lead_id": ["L001"],
        "order_date": ["2026-01-01"],
        "contract_end_date": ["2026-12-15"]
    })

    result = assign_lifecycle_stage(
        lead,
        20,
        empty_opportunities(),
        orders,
        empty_tickets()
    )

    assert result[0] == "Renewal"
    assert result[1] == "Renewals"
    assert result[2] == "High"


# --------------------------------------------------
# TEST 6: Recent order gets Customer Success routing
# --------------------------------------------------

def test_recent_order_routes_to_onboarding():
    lead = make_lead()

    orders = pd.DataFrame({
        "lead_id": ["L001"],
        "order_date": ["2026-11-05"],
        "contract_end_date": ["2027-11-05"]
    })

    result = assign_lifecycle_stage(
        lead,
        20,
        empty_opportunities(),
        orders,
        empty_tickets()
    )

    assert result[0] == "Onboarding"
    assert result[1] == "Customer Success"
    assert result[2] == "High"


# --------------------------------------------------
# TEST 7: Existing customer gets Account Management
# --------------------------------------------------

def test_existing_customer_routes_to_account_management():
    lead = make_lead()

    orders = pd.DataFrame({
        "lead_id": ["L001"],
        "order_date": ["2026-01-01"],
        "contract_end_date": ["2027-12-01"]
    })

    result = assign_lifecycle_stage(
        lead,
        10,
        empty_opportunities(),
        orders,
        empty_tickets()
    )

    assert result[0] == "Active Customer"
    assert result[1] == "Account Management"


# --------------------------------------------------
# TEST 8: Negotiation opportunity gets Enterprise Sales
# --------------------------------------------------

def test_negotiation_routes_to_enterprise_sales():
    lead = make_lead()

    opportunities = pd.DataFrame({
        "lead_id": ["L001"],
        "stage": ["Negotiation"]
    })

    result = assign_lifecycle_stage(
        lead,
        20,
        opportunities,
        empty_orders(),
        empty_tickets()
    )

    assert result[0] == "Negotiation"
    assert result[1] == "Enterprise Sales"
    assert result[2] == "High"


# --------------------------------------------------
# TEST 9: Qualification opportunity gets Inside Sales
# --------------------------------------------------

def test_qualification_routes_to_inside_sales():
    lead = make_lead()

    opportunities = pd.DataFrame({
        "lead_id": ["L001"],
        "stage": ["Qualification"]
    })

    result = assign_lifecycle_stage(
        lead,
        10,
        opportunities,
        empty_orders(),
        empty_tickets()
    )

    assert result[0] == "Qualified"
    assert result[1] == "Inside Sales"
    assert result[2] == "Medium"


# --------------------------------------------------
# TEST 10: Lost lead gets Win-back
# --------------------------------------------------

def test_lost_lead_routes_to_winback():
    lead = make_lead(status="Lost")

    result = assign_lifecycle_stage(
        lead,
        10,
        empty_opportunities(),
        empty_orders(),
        empty_tickets()
    )

    assert result[0] == "Lost"
    assert result[1] == "Win-back"
    assert result[2] == "Low"


# --------------------------------------------------
# TEST 11: Score >= 60 gets Sales Qualified
# --------------------------------------------------

def test_high_score_routes_to_sales_qualified():
    lead = make_lead()

    result = assign_lifecycle_stage(
        lead,
        60,
        empty_opportunities(),
        empty_orders(),
        empty_tickets()
    )

    assert result[0] == "Sales Qualified"
    assert result[1] == "Inside Sales"
    assert result[2] == "High"


# --------------------------------------------------
# TEST 12: Default lead gets Marketing Nurture
# --------------------------------------------------

def test_default_lead_routes_to_nurture():
    lead = make_lead()

    result = assign_lifecycle_stage(
        lead,
        20,
        empty_opportunities(),
        empty_orders(),
        empty_tickets()
    )

    assert result[0] == "Nurture"
    assert result[1] == "Marketing Nurture"
    assert result[2] == "Low"


# --------------------------------------------------
# TEST 13: Service takes priority over renewal
# --------------------------------------------------

def test_service_takes_priority_over_renewal():
    lead = make_lead()

    tickets = pd.DataFrame({
        "lead_id": ["L001"],
        "severity": ["High"],
        "status": ["Escalated"]
    })

    orders = pd.DataFrame({
        "lead_id": ["L001"],
        "order_date": ["2026-01-01"],
        "contract_end_date": ["2026-12-15"]
    })

    result = assign_lifecycle_stage(
        lead,
        80,
        empty_opportunities(),
        orders,
        tickets
    )

    assert result[0] == "Service"
    assert result[1] == "Service"


# --------------------------------------------------
# TEST 14: Every routing result has four fields
# --------------------------------------------------

def test_routing_returns_complete_assignment():
    lead = make_lead()

    result = assign_lifecycle_stage(
        lead,
        0,
        empty_opportunities(),
        empty_orders(),
        empty_tickets()
    )

    assert len(result) == 4

    stage, team, priority, reason = result

    assert stage
    assert team
    assert priority in ["High", "Medium", "Low"]
    assert reason
