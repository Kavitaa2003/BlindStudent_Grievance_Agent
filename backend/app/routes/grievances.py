from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database.mongodb import get_db
from app.middleware.auth import get_current_user, require_role
from app.models.user import UserRole
from app.schemas.grievance import GrievanceApproval, GrievanceCreate, GrievanceRejection, GrievanceUpdate, ResponseCreate
from app.services import grievance_service

router = APIRouter(prefix="/api/grievances", tags=["grievances"])


@router.get("")
async def list_grievances(status: str | None = None, user: dict = Depends(get_current_user),
                           db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.list_grievances_for_user(db, user, status)


@router.get("/officers")
async def officers(user: dict = Depends(require_role(UserRole.ADMIN)), db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.list_officers(db)


@router.post("")
async def create(payload: GrievanceCreate, user: dict = Depends(get_current_user),
                  db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.create_grievance(db, user, payload)


@router.post("/{grievance_id}/approve")
async def approve(grievance_id: str, payload: GrievanceApproval,
                  user: dict = Depends(get_current_user), db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.approve_grievance(db, grievance_id, user, payload.officer_id)


@router.post("/{grievance_id}/reject")
async def reject(grievance_id: str, payload: GrievanceRejection,
                 user: dict = Depends(get_current_user), db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.reject_grievance(db, grievance_id, user, payload.reason)


@router.get("/{grievance_id}")
async def get_one(grievance_id: str, user: dict = Depends(get_current_user),
                   db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.get_grievance_by_id(db, grievance_id, user)


@router.put("/{grievance_id}")
async def update(grievance_id: str, payload: GrievanceUpdate, user: dict = Depends(get_current_user),
                  db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.update_grievance(db, grievance_id, user, payload)


@router.post("/{grievance_id}/responses")
async def add_response(grievance_id: str, payload: ResponseCreate, user: dict = Depends(get_current_user),
                        db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.add_grievance_response(db, grievance_id, user, payload)


@router.post("/{grievance_id}/close")
async def close(grievance_id: str, user: dict = Depends(get_current_user),
                 db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.close_grievance(db, grievance_id, user)


@router.post("/{grievance_id}/reopen")
async def reopen(grievance_id: str, user: dict = Depends(get_current_user),
                  db: AsyncIOMotorDatabase = Depends(get_db)):
    return await grievance_service.reopen_grievance(db, grievance_id, user)
