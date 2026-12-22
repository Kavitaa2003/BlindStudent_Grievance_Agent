"""Fail-closed validation for every agent tool, independent of the LLM.

Authorization still belongs to the authenticated database service layer.
"""
import re

CATEGORIES = {"Examination", "Academics", "Fees", "Scholarship", "Hostel", "Library", "Infrastructure", "Faculty", "Administration", "Accessibility", "Other"}
PRIORITIES = {"LOW", "MEDIUM", "HIGH", "URGENT"}
STATUSES = {"SUBMITTED", "FORWARDED_TO_OFFICER", "ACKNOWLEDGED", "UNDER_REVIEW", "IN_PROGRESS", "RESOLVED", "REJECTED", "CLOSED", "REOPENED"}
ID_RE = re.compile(r"G\d{3,6}", re.IGNORECASE)
NOTIFICATION_RE = re.compile(r"N[A-Za-z0-9_-]{1,79}")
SPECS = {
    "create_grievance": ({"subject", "description", "category", "priority", "isAnonymous"}, {"department", "attachments"}),
    "get_my_grievances": (set(), {"status"}),
    "get_pending_grievances": (set(), set()),
    "get_grievance_by_id": ({"grievance_id"}, set()),
    "get_grievance_status": ({"grievance_id"}, set()),
    "add_grievance_response": ({"grievance_id", "text"}, set()),
    "update_grievance": ({"grievance_id"}, {"status", "resolutionNotes"}),
    "close_grievance": ({"grievance_id"}, set()),
    "reopen_grievance": ({"grievance_id"}, set()),
    "get_notifications": (set(), {"unread_only"}),
    "mark_notification_read": ({"notification_id"}, set()),
    "get_student_profile": (set(), set()),
    "get_dashboard_summary": (set(), set()),
}
def _string(value, key, maximum, minimum=1):
    if not isinstance(value,str) or not minimum <= len(value.strip()) <= maximum:
        raise ValueError(f"Invalid {key}.")
    return value.strip()

def validate_arguments(name, arguments, draft=False):
    if not isinstance(name,str) or name not in SPECS or not isinstance(arguments,dict):
        raise ValueError("Invalid action or argument object.")
    required, optional = SPECS[name]
    if name=="create_grievance" and draft:
        # Anonymity must be asked of the user, never assumed by the model.
        required=required-{"isAnonymous"};optional=optional|{"isAnonymous"}
    if set(arguments)-required-optional or required-set(arguments):
        raise ValueError("Unknown or missing tool fields.")
    out=dict(arguments)
    for key,value in out.items():
        if key in {"subject","description","text","resolutionNotes","department"}:
            out[key]=_string(value,key,200 if key=="subject" else 5000,3 if key in {"subject","description"} else 1)
        elif key=="grievance_id":
            if not isinstance(value,str) or not ID_RE.fullmatch(value):
                raise ValueError("Invalid grievance ID.")
            out[key]=value.upper()
        elif key=="notification_id":
            if not isinstance(value,str) or not NOTIFICATION_RE.fullmatch(value):
                raise ValueError("Invalid notification ID.")
        elif key in {"isAnonymous","unread_only"}:
            if type(value) is not bool:raise ValueError("Boolean values must be true or false.")
        elif key in {"category","priority","status"}:
            accepted={"category":CATEGORIES,"priority":PRIORITIES,"status":STATUSES}[key]
            if not isinstance(value,str) or value not in accepted:raise ValueError(f"Invalid {key}.")
        elif key=="attachments":
            if not isinstance(value,list) or len(value)>5 or not all(isinstance(x,str) and 1<=len(x)<=200 for x in value):
                raise ValueError("Invalid attachments.")
    if name=="update_grievance" and not ({"status","resolutionNotes"} & out.keys()):
        raise ValueError("No update specified.")
    return out

def describe_pending_action(name, arguments):
    """Server-generated confirmation, never model-generated claims."""
    details=", ".join(f"{k}: {v}" for k,v in arguments.items())
    return f"Confirm {name.replace('_',' ')}"+(f" ({details})" if details else "")+"? Please answer yes or no."
