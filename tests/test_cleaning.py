
import json
import pandas as pd

from src import validate_data


def test_valid_email():
    assert validate_data.valid_email("user@example.com") is True
    assert validate_data.valid_email(" USER@example.com ") is True


def test_invalid_email():
    assert validate_data.valid_email(None) is False
    assert validate_data.valid_email("invalid-email") is False
    assert validate_data.valid_email("user@") is False
    assert validate_data.valid_email("user@example") is False


def test_add_reject_preserves_record():
    rejects = []

    row = pd.Series({
        "lead_id": "L001",
        "email": "invalid-email"
    })

    validate_data.add_reject(
        rejects,
        "leads.csv",
        "L001",
        "L001",
        "Invalid email",
        row
    )

    assert len(rejects) == 1
    assert rejects[0]["record_id"] == "L001"
    assert rejects[0]["reason"] == "Invalid email"

    original_record = json.loads(rejects[0]["record_json"])
    assert original_record["email"] == "invalid-email"


def test_validation_deduplicates_and_remaps_child_records(
    tmp_path, monkeypatch
):
    leads = pd.DataFrame([
        {
            "lead_id": "L001",
            "first_name": "John",
            "last_name": "Smith",
            "email": "john@example.com",
            "phone": "9876543210",
            "company": "ABC Ltd",
            "created_date": pd.Timestamp("2026-01-01")
        },
        {
            "lead_id": "L002",
            "first_name": "John",
            "last_name": "Smith",
            "email": " JOHN@example.com ",
            "phone": "9876543210",
            "company": "ABC Ltd",
            "created_date": pd.Timestamp("2026-02-01")
        },
        {
            "lead_id": "L003",
            "first_name": "Jane",
            "last_name": "Doe",
            "email": "invalid-email",
            "phone": "12345",
            "company": "XYZ Ltd",
            "created_date": pd.Timestamp("2026-03-01")
        }
    ])

    activities = pd.DataFrame([
        {
            "activity_id": "A001",
            "lead_id": "L002",
            "activity_type": "call",
            "activity_date": pd.Timestamp("2026-11-10")
        },
        {
            "activity_id": "A001",
            "lead_id": "L002",
            "activity_type": "call",
            "activity_date": pd.Timestamp("2026-11-10")
        },
        {
            "activity_id": "A002",
            "lead_id": "L999",
            "activity_type": "web_visit",
            "activity_date": pd.Timestamp("2026-11-11")
        }
    ])

    opportunities = pd.DataFrame(columns=[
        "opp_id", "lead_id", "stage", "amount", "close_date"
    ])

    orders = pd.DataFrame(columns=[
        "order_id", "lead_id", "order_date", "amount",
        "contract_end_date"
    ])

    tickets = pd.DataFrame(columns=[
        "ticket_id", "lead_id", "opened_date", "status", "severity"
    ])

    # Give empty amount columns numeric types.
    opportunities["amount"] = pd.Series(dtype="float64")
    orders["amount"] = pd.Series(dtype="float64")

    datasets = {
        "leads.csv": leads,
        "activities.csv": activities,
        "opportunities.csv": opportunities,
        "orders.csv": orders,
        "tickets.csv": tickets
    }

    monkeypatch.setattr(
        validate_data,
        "load_clean_file",
        lambda filename: datasets[filename].copy()
    )

    monkeypatch.setattr(validate_data, "OUTPUT_DIR", tmp_path)

    validate_data.main()

    # Check duplicate lead mapping.
    mapping = pd.read_csv(tmp_path / "lead_id_map.csv")

    assert len(mapping) == 2
    assert set(mapping["source_lead_id"]) == {"L001", "L002"}
    assert set(mapping["canonical_lead_id"]) == {"L001"}

    # Check child record remapping.
    clean_activities = pd.read_csv(
        tmp_path / "validated_activities.csv"
    )

    assert len(clean_activities) == 1
    assert clean_activities.iloc[0]["lead_id"] == "L001"

    # Check that duplicate and orphan activities were quarantined.
    rejects = pd.read_csv(tmp_path / "rejects.csv")

    assert "Exact duplicate record" in rejects["reason"].values
    assert "Orphan record: lead_id does not exist" in rejects["reason"].values

    # Check email and phone quality issues.
    issues = pd.read_csv(tmp_path / "quality_issues.csv")

    assert "Missing or invalid email" in issues["issue"].values
    assert "Placeholder phone number" in issues["issue"].values

    # Check placeholder phone was cleared.
    clean_leads = pd.read_csv(tmp_path / "validated_leads.csv")
    jane = clean_leads[clean_leads["lead_id"] == "L003"].iloc[0]

    assert pd.isna(jane["phone"])
