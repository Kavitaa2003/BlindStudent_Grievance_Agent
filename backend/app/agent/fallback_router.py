"""
Rule-based intent router used whenever the local LLM is unavailable
(spec section 8). Pure string matching, zero external calls, so it works
fully offline and even if Ollama was never installed.

This is intentionally simple pattern matching, not a fake LLM: it maps
recognizable phrasings to real tool calls, same as the LLM path.
"""
import re

CONFIRM_WORDS = {"yes", "yeah", "yep", "confirm", "sure", "go ahead", "please do", "correct", "submit", "submit it", "submit grievance"}
DENY_WORDS = {"no", "nope", "cancel", "stop", "don't", "do not"}

GRIEVANCE_ID_RE = re.compile(r"\bG\d{3,6}\b", re.IGNORECASE)

PRIORITY_WORDS = {"low": "LOW", "medium": "MEDIUM", "normal": "MEDIUM", "high": "HIGH", "urgent": "URGENT", "emergency": "URGENT"}

CATEGORY_KEYWORDS = {
    "exam": "Examination", "timetable": "Examination", "test": "Examination",
    "academic": "Academics", "course": "Academics", "class": "Academics",
    "fee": "Fees", "payment": "Fees",
    "scholarship": "Scholarship", "stipend": "Scholarship",
    "hostel": "Hostel", "room": "Hostel",
    "library": "Library", "book": "Library",
    "infrastructure": "Infrastructure", "building": "Infrastructure", "ramp": "Infrastructure",
    "faculty": "Faculty", "teacher": "Faculty", "professor": "Faculty",
    "administration": "Administration", "admin office": "Administration",
    "accessib": "Accessibility", "screen reader": "Accessibility", "braille": "Accessibility",
}


def is_confirmation(text: str) -> bool | None:
    """Only an unambiguous affirmative may approve a pending action."""
    t = re.sub(r"\s+", " ", text.strip().lower().replace("’", "'")).strip(" .!?")
    positive = CONFIRM_WORDS | {"yes please", "yes go ahead", "yes submit it",
        "हाँ", "हां", "जी हाँ", "ठीक है", "कर दो", "हो", "होय", "बरं", "करा", "होय करा"}
    negative = DENY_WORDS | {"no thanks", "please cancel", "not now",
        "नहीं", "नही", "रद्द करो", "नको", "नाही", "थांबा", "रद्द"}
    if t in negative or re.search(r"\b(no|not|never|cancel|stop|don't|do not)\b", t):
        return False
    return True if t in positive else None


def extract_grievance_id(text: str) -> str | None:
    match = GRIEVANCE_ID_RE.search(text)
    if match:
        return match.group(0).upper()
    # Speech recognition commonly omits the letter in an ID when the agent
    # has just asked for it, e.g. it transcribes "G 2320" as "2320".
    digits_only = text.strip().rstrip(".!?")
    if re.fullmatch(r"\d{3,6}", digits_only):
        return f"G{digits_only}"
    return None


def extract_priority(text: str) -> str | None:
    t = text.lower()
    for word, value in PRIORITY_WORDS.items():
        if word in t:
            return value
    return None


def guess_category(text: str) -> str | None:
    t = text.lower()
    for keyword, category in CATEGORY_KEYWORDS.items():
        if keyword in t:
            return category
    return None


def parse_anonymity_choice(text: str) -> bool | None:
    """Return True for anonymous, False for identified, or None if unclear."""
    t = re.sub(r"[^a-z ]+", " ", text.strip().lower())
    t = re.sub(r"\s+", " ", t).strip()
    words = set(t.split())
    if any(word in text for word in ("गुमनाम", "गोपनीय", "अनामिक", "गुप्त")):
        return True
    if any(word in text for word in ("पहचान सहित", "नाम सहित", "ओळखीसह", "नावासहित")):
        return False
    if t in {"no", "no thanks", "not anonymous", "share my identity", "show my identity"}:
        return False
    if words.intersection({"anonymous", "anonymously", "private"}):
        return True
    if words.intersection({"identified", "identify", "identifiable"}):
        return False
    if t in {"yes", "yes please", "please do", "submit anonymously"}:
        return True
    return None


def route(text: str) -> dict | None:
    """
    Returns {"action": tool_name, "arguments": {...}} for clearly-matched
    commands, or None if nothing matched (caller should ask a clarifying
    question / fall through to slot-filling).
    """
    t = text.strip().lower()
    localized_phrases = {
        "मेरी शिकायतें दिखाओ": "show my grievances",
        "मेरी शिकायत दिखाओ": "show my grievance",
        "मेरी शिकायतों की स्थिति": "status of my grievances",
        "लंबित शिकायतें दिखाओ": "show pending grievances",
        "शिकायत दर्ज करनी है": "submit a grievance",
        "शिकायत दर्ज करो": "submit grievance",
        "मेरी शिकायत की स्थिति": "status of my grievance",
        "सूचनाएं पढ़ो": "read my notifications",
        "माझ्या तक्रारी दाखवा": "show my grievances",
        "माझी तक्रार दाखवा": "show my grievance",
        "माझ्या तक्रारींची स्थिती": "status of my grievances",
        "प्रलंबित तक्रारी दाखवा": "show pending grievances",
        "तक्रार नोंदवायची आहे": "submit a grievance",
        "तक्रार नोंदवा": "submit grievance",
        "माझ्या तक्रारीची स्थिती": "status of my grievance",
        "माझ्या सूचना वाचा": "read my notifications",
    }
    for phrase, english_phrase in localized_phrases.items():
        if phrase in t:
            t = t.replace(phrase, english_phrase)
    if any(phrase in text for phrase in ("स्थिति बताओ", "हाल बताओ", "स्थिती सांगा", "काय स्थिती")):
        t += " status check update on"

    # Decline explicitly negated mutations instead of interpreting them as commands.
    if re.search(r"\b(?:do not|don\x27t|never)\s+(?:close|reopen|delete|submit|file|create|add|raise)\b", t):
        return None

    # Handle the student's own grievance-list intent deterministically,
    # before generic status/ID matching and independently of Ollama output.
    normalized = re.sub(r"[^a-z0-9' ]+", " ", t)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    own_list_request = bool(re.search(
        r"\b(show|list|display|view)\s+my\s+(grievances?|complaints?)\b|"
        r"\bwhat(?:'s| is)\s+the\s+status\s+of\s+my\s+(grievances?|complaints?)\b|"
        r"\bstatus\s+of\s+my\s+(grievances?|complaints?)\b|"
        r"\bwhat\s+(?:grievances?|complaints?)\s+have\s+i\b",
        normalized,
    ))
    if own_list_request:
        return {"action": "get_my_grievances", "arguments": {}}

    grievance_id = extract_grievance_id(text)

    if any(p in t for p in ["pending grievance", "pending complaint", "which grievances are pending", "what's pending"]):
        return {"action": "get_pending_grievances", "arguments": {}}

    if grievance_id and any(p in t for p in ["status", "what happened", "check", "update on"]):
        return {"action": "get_grievance_status", "arguments": {"grievance_id": grievance_id}}

    if not grievance_id and any(p in t for p in ["status of my grievance", "status of my complaint", "my grievance status", "my complaint status"]):
        return {"action": "ASK_FOR_GRIEVANCE_ID", "arguments": {}}

    if grievance_id and re.search(r"\breopen\b", t):
        return {"action": "reopen_grievance", "arguments": {"grievance_id": grievance_id}}

    if grievance_id and re.search(r"\bclose\b", t):
        return {"action": "close_grievance", "arguments": {"grievance_id": grievance_id}}

    if grievance_id and any(p in t for p in ["delete", "remove"]):
        return {"action": "delete_not_supported", "arguments": {"grievance_id": grievance_id}}

    if grievance_id and ("add" in t or "more information" in t or "reply" in t):
        return {"action": "add_grievance_response", "arguments": {"grievance_id": grievance_id}}

    if grievance_id:
        return {"action": "get_grievance_by_id", "arguments": {"grievance_id": grievance_id}}

    if any(p in t for p in ["my grievances", "my complaints", "show my complaint", "what complaints do i have", "show my grievance"]):
        return {"action": "get_my_grievances", "arguments": {}}

    if any(p in t for p in ["notification", "read my latest", "any updates"]):
        return {"action": "get_notifications", "arguments": {}}

    if any(p in t for p in ["my profile", "my details", "who am i", "my account"]):
        return {"action": "get_student_profile", "arguments": {}}

    if any(p in t for p in ["summary", "dashboard", "how many grievances", "overview"]):
        return {"action": "get_dashboard_summary", "arguments": {}}

    starts_grievance_flow = any(p in t for p in [
        "submit grievance", "submit a grievance", "file a grievance", "file a complaint",
        "want to complain", "want to report", "raise a complaint", "new grievance",
    ]) or t.rstrip(".!?") in {"complaint", "grievance"} or bool(
        re.search(r"\b(submit|file|raise|create)\b.*\b(grievance|complaint)\b", t)
    )

    if starts_grievance_flow:
        return {"action": "START_GRIEVANCE_FLOW", "arguments": {}}

    return None
