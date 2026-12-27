"""Phase 20: 20 labelled synthetic risk calibration scenarios covering all 5 risk levels."""
import pytest

from backend.services.risk_service import compute_deterministic_risk

SCENARIOS = [
    # 1-4: Insufficient evidence
    ("S01_no_evidence_vague", {"description": "Issue with product", "symptoms": "", "category": "Other"}, [], None, None, 0, "Insufficient evidence", False),
    ("S02_no_evidence_mild_text", {"description": "Taste seemed slightly off", "symptoms": "none", "category": "Packaged Snacks & Biscuits"}, [], None, None, 0, "Insufficient evidence", False),
    ("S03_no_evidence_duplicate_signal", {"description": "Check this packet", "symptoms": "", "category": "Other"}, [], None, None, 3, "Insufficient evidence", False),
    ("S04_unreadable_evidence_vague", {"description": "Packaging query", "symptoms": "", "category": "Other"}, [{"extraction_status": "No Readable Text"}], None, None, 0, "Insufficient evidence", False),

    # 5-8: Low risk
    ("S05_valid_evidence_no_hazard", {"description": "Label print is smudged slightly", "symptoms": "", "category": "Grains & Spices"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": False, "expired_at_evaluation": False}, None, 0, "Low", False),
    ("S06_perishable_minor_mismatch", {"description": "Seller receipt date off by one day", "symptoms": "", "category": "Dairy & Milk"}, [{"extraction_status": "Extracted"}], None, [{"field": "purchase_date"}], 0, "Low", False),
    ("S07_expired_today_only_non_emergency", {"description": "Product past best before date on shelf", "symptoms": "", "category": "Packaged Snacks & Biscuits"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": False, "expired_at_evaluation": True}, None, 0, "Low", False),
    ("S08_duplicate_with_minor_mismatch", {"description": "Minor billing discrepancy", "symptoms": "", "category": "Beverages & Juice"}, [{"extraction_status": "Extracted"}], None, [{"field": "seller_name"}], 2, "Low", False),

    # 9-12: Moderate risk
    ("S09_expired_before_purchase_dairy", {"description": "Milk sold past expiry date", "symptoms": "", "category": "Dairy & Milk"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True, "evaluated_date": "2026-12-05"}, None, 0, "Moderate", False),
    ("S10_spoilage_odor_milk", {"description": "Milk had foul smell and was sour", "symptoms": "", "category": "Dairy & Milk"}, [{"extraction_status": "Extracted"}], None, None, 0, "Moderate", False),
    ("S11_moderate_stomach_pain_only", {"description": "Had stomach pain after eating biscuit", "symptoms": "stomach pain", "category": "Packaged Snacks & Biscuits"}, [{"extraction_status": "Extracted"}], None, None, 0, "Moderate", False),
    ("S12_infant_food_expired", {"description": "Baby cereal expired last week", "symptoms": "", "category": "Baby & Infant Food"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True}, None, 0, "Moderate", False),

    # 13-16: High risk (capped from Critical when no emergency trigger exists)
    ("S13_expired_bread_mold_mild_pain", {"description": "Bread had visible mold", "symptoms": "stomach pain", "category": "Bakery & Bread"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True}, [{"field": "purchase_date"}], 0, "High", False),
    ("S14_dairy_spoilage_nausea_expired", {"description": "Cheese smelled rotten and expired before purchase", "symptoms": "nausea", "category": "Dairy & Milk"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True}, None, 0, "High", False),
    ("S15_infant_food_mold_spoilage", {"description": "Visible fungus inside infant formula", "symptoms": "none", "category": "Baby & Infant Food"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True}, None, 0, "High", False),
    ("S16_moderate_vomiting_expired_milk", {"description": "Milk tasted sour, caused vomiting", "symptoms": "vomiting", "category": "Dairy & Milk"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True}, None, 0, "High", False),

    # 17-20: Critical risk (requires acute severe symptom or sharp/chemical hazard + score >= 75)
    ("S17_hospitalized_expired_dairy", {"description": "Spoiled milk with mold caused hospitalization", "symptoms": "hospitalized after drinking", "category": "Dairy & Milk"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True}, None, 0, "Critical", True),
    ("S18_glass_shard_in_infant_food", {"description": "Found sharp glass piece in baby food", "symptoms": "pain", "category": "Baby & Infant Food"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True}, None, 0, "Critical", True),
    ("S19_chemical_bleach_severe_symptoms", {"description": "Juice smelled like chemical bleach", "symptoms": "breathing difficulty and severe vomiting", "category": "Beverages & Juice"}, [{"extraction_status": "Extracted"}], None, None, 0, "Critical", True),
    ("S20_metal_blade_expired_prepared_meal", {"description": "Found metal blade inside rotten meal", "symptoms": "severe diarrhea", "category": "Prepared Meal"}, [{"extraction_status": "Extracted"}], {"expired_before_purchase": True}, None, 0, "Critical", True),
]


@pytest.mark.parametrize("name,case,evs,expiry,mismatches,dups,expected_level,expected_urgent", SCENARIOS)
def test_risk_calibration_scenarios(name, case, evs, expiry, mismatches, dups, expected_level, expected_urgent):
    res = compute_deterministic_risk(case, evs, expiry_eval=expiry, mismatches=mismatches, duplicate_hits=dups)
    assert res["risk_level"] == expected_level, f"{name}: expected {expected_level}, got {res['risk_level']} (score={res['score']})"
    assert res["requires_urgent_review"] is expected_urgent, f"{name}: urgent mismatch"


def test_duplicate_adds_zero_points_and_symptom_disclaimer():
    case = {"description": "Mold in bread", "symptoms": "stomach pain", "category": "Bakery & Bread"}
    r_no_dup = compute_deterministic_risk(case, [{"extraction_status": "Extracted"}], duplicate_hits=0)
    r_dup = compute_deterministic_risk(case, [{"extraction_status": "Extracted"}], duplicate_hits=5)
    assert r_no_dup["score"] == r_dup["score"]
    assert "not verified medical diagnoses" in r_dup["disclaimer"].lower()
