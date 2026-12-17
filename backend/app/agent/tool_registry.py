"""
Declares every tool the agent is allowed to call, with a JSON-schema-style
argument spec (used both to build the LLM's system prompt and to validate
arguments before execution) and whether the tool requires the student to
confirm first (per spec section 14).
"""
from app.agent import tools as t

TOOL_REGISTRY = {
    "create_grievance": {
        "fn": t.create_grievance,
        "description": "File a new grievance for the current student.",
        "arguments": {
            "subject": "string, short title",
            "description": "string, full details of the complaint",
            "category": "one of Examination, Academics, Fees, Scholarship, Hostel, Library, Infrastructure, Faculty, Administration, Accessibility, Other",
            "priority": "one of LOW, MEDIUM, HIGH, URGENT",
        },
        "requires_confirmation": True,
    },
    "get_my_grievances": {
        "fn": t.get_my_grievances,
        "description": "List all grievances filed by the current student.",
        "arguments": {"status": "optional status filter"},
        "requires_confirmation": False,
    },
    "get_pending_grievances": {
        "fn": t.get_pending_grievances,
        "description": "List grievances that are not yet resolved/closed.",
        "arguments": {},
        "requires_confirmation": False,
    },
    "get_grievance_by_id": {
        "fn": t.get_grievance_by_id,
        "description": "Get full details of one grievance by its ID (e.g. G1024).",
        "arguments": {"grievance_id": "string like G1024"},
        "requires_confirmation": False,
    },
    "get_grievance_status": {
        "fn": t.get_grievance_status,
        "description": "Get just the status (and plain-language explanation) of one grievance.",
        "arguments": {"grievance_id": "string like G1024"},
        "requires_confirmation": False,
    },
    "add_grievance_response": {
        "fn": t.add_grievance_response,
        "description": "Add more information / a reply to an existing grievance.",
        "arguments": {"grievance_id": "string like G1024", "text": "string, the message to add"},
        "requires_confirmation": True,
    },
    "update_grievance": {
        "fn": t.update_grievance,
        "description": "Officer/admin only: update fields of a grievance (status, priority, assignment, etc).",
        "arguments": {"grievance_id": "string", "status": "optional", "priority": "optional", "assignedOfficer": "optional"},
        "requires_confirmation": True,
    },
    "close_grievance": {
        "fn": t.close_grievance,
        "description": "Close a grievance.",
        "arguments": {"grievance_id": "string like G1024"},
        "requires_confirmation": True,
    },
    "reopen_grievance": {
        "fn": t.reopen_grievance,
        "description": "Reopen a previously closed grievance.",
        "arguments": {"grievance_id": "string like G1024"},
        "requires_confirmation": True,
    },
    "get_notifications": {
        "fn": t.get_notifications,
        "description": "List the student's notifications.",
        "arguments": {"unread_only": "optional boolean"},
        "requires_confirmation": False,
    },
    "mark_notification_read": {
        "fn": t.mark_notification_read,
        "description": "Mark one notification as read.",
        "arguments": {"notification_id": "string like N1234567"},
        "requires_confirmation": False,
    },
    "get_student_profile": {
        "fn": t.get_student_profile,
        "description": "Get the current student's profile information.",
        "arguments": {},
        "requires_confirmation": False,
    },
    "get_dashboard_summary": {
        "fn": t.get_dashboard_summary,
        "description": "Get a count summary of grievances by status for the current user.",
        "arguments": {},
        "requires_confirmation": False,
    },
}


def get_tool(name: str) -> dict | None:
    return TOOL_REGISTRY.get(name)


def tools_prompt_description() -> str:
    lines = []
    for name, spec in TOOL_REGISTRY.items():
        args = ", ".join(f"{k} ({v})" for k, v in spec["arguments"].items()) or "no arguments"
        lines.append(f"- {name}: {spec['description']} Arguments: {args}.")
    return "\n".join(lines)
