from enum import Enum


class GrievanceCategory(str, Enum):
    EXAMINATION = "Examination"
    ACADEMICS = "Academics"
    FEES = "Fees"
    SCHOLARSHIP = "Scholarship"
    HOSTEL = "Hostel"
    LIBRARY = "Library"
    INFRASTRUCTURE = "Infrastructure"
    FACULTY = "Faculty"
    ADMINISTRATION = "Administration"
    ACCESSIBILITY = "Accessibility"
    OTHER = "Other"


class GrievancePriority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"


class GrievanceStatus(str, Enum):
    SUBMITTED = "SUBMITTED"
    FORWARDED_TO_OFFICER = "FORWARDED_TO_OFFICER"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    UNDER_REVIEW = "UNDER_REVIEW"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"


STATUS_EXPLANATIONS = {
    GrievanceStatus.SUBMITTED: "Your grievance has been received and is waiting for admin approval.",
    GrievanceStatus.FORWARDED_TO_OFFICER: "Your grievance was approved and forwarded to an officer.",
    GrievanceStatus.ACKNOWLEDGED: "A grievance officer has seen your complaint and confirmed it.",
    GrievanceStatus.UNDER_REVIEW: "The grievance officer is currently examining your complaint.",
    GrievanceStatus.IN_PROGRESS: "Action is actively being taken to resolve your complaint.",
    GrievanceStatus.RESOLVED: "Your complaint has been resolved.",
    GrievanceStatus.REJECTED: "The grievance was reviewed and could not be acted on. Check the response for the reason.",
    GrievanceStatus.CLOSED: "This grievance is closed and no further action is being taken.",
    GrievanceStatus.REOPENED: "This grievance was closed but has been reopened for further review.",
}

# Grievance document shape:
# {
#   "_id": ObjectId, "grievanceId": "G1024", "studentId": "U1001",
#   "isAnonymous": bool (studentId remains private for ownership and tracking),
#   "subject": str, "description": str, "category": GrievanceCategory,
#   "department": str | None, "priority": GrievancePriority,
#   "status": GrievanceStatus, "assignedOfficer": str | None,
#   "attachments": [str], "responses": [ {responderId, responderRole, text, createdAt} ],
#   "createdAt": datetime, "updatedAt": datetime,
#   "resolvedAt": datetime | None, "closedAt": datetime | None
# }
