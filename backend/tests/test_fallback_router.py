"""
Tests for the offline rule-based fallback intent router — the part of the
system that must work with zero local AI installed at all.
"""
from app.agent import fallback_router


def test_extract_grievance_id():
    assert fallback_router.extract_grievance_id("check G1024 please") == "G1024"
    assert fallback_router.extract_grievance_id("no id here") is None


def test_extract_priority():
    assert fallback_router.extract_priority("make it high priority") == "HIGH"
    assert fallback_router.extract_priority("urgent please") == "URGENT"
    assert fallback_router.extract_priority("nothing here") is None


def test_guess_category():
    assert fallback_router.guess_category("my exam timetable is wrong") == "Examination"
    assert fallback_router.guess_category("scholarship money missing") == "Scholarship"
    assert fallback_router.guess_category("totally unrelated text") is None


def test_route_pending_grievances():
    result = fallback_router.route("show pending complaints")
    assert result == {"action": "get_pending_grievances", "arguments": {}}


def test_route_grievance_status():
    result = fallback_router.route("what is the status of G1024")
    assert result == {"action": "get_grievance_status", "arguments": {"grievance_id": "G1024"}}


def test_route_my_grievances_phrasings():
    for phrase in (
        "show my grievances",
        "show my complaints",
        "list my grievances",
        "what is the status of my grievances?",
    ):
        assert fallback_router.route(phrase) == {"action": "get_my_grievances", "arguments": {}}


def test_route_start_grievance_flow():
    result = fallback_router.route("I want to submit a grievance")
    assert result["action"] == "START_GRIEVANCE_FLOW"


def test_is_confirmation():
    assert fallback_router.is_confirmation("yes") is True
    assert fallback_router.is_confirmation("no thanks") is False
    assert fallback_router.is_confirmation("banana") is None
