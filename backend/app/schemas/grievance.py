from pydantic import BaseModel, Field
from app.models.grievance import GrievanceCategory, GrievancePriority, GrievanceStatus


class GrievanceCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=5000)
    category: GrievanceCategory
    priority: GrievancePriority = GrievancePriority.MEDIUM
    department: str | None = None
    attachments: list[str] = Field(default_factory=list)
    isAnonymous: bool = False

    model_config = {"extra": "forbid"}


class GrievanceUpdate(BaseModel):
    status: GrievanceStatus | None = None
    resolutionNotes: str | None = Field(default=None, max_length=5000)

    model_config = {"extra": "forbid"}


class GrievanceApproval(BaseModel):
    officer_id: str = Field(min_length=1, max_length=80)


class GrievanceRejection(BaseModel):
    reason: str = Field(min_length=3, max_length=5000)


class ResponseCreate(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class GrievanceOut(BaseModel):
    grievanceId: str
    subject: str
    description: str
    category: str
    department: str | None = None
    priority: str
    status: str
    assignedOfficer: str | None = None
    attachments: list[str] = Field(default_factory=list)
    responses: list[dict] = Field(default_factory=list)
    createdAt: str
    updatedAt: str
    resolvedAt: str | None = None
    closedAt: str | None = None
    resolutionNotes: str | None = None
    rejectionReason: str | None = None
    statusHistory: list[dict] = Field(default_factory=list)
    isAnonymous: bool = False
