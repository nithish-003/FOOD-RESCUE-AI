"""Volunteer delivery task APIs."""

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.enums import UserRole
from backend.app.models.user import User
from backend.app.schemas.volunteer import (
    DeliveryStatusUpdate,
    VolunteerOverviewRead,
    VolunteerProfileRead,
    VolunteerTaskRead,
)
from backend.app.services.volunteer_service import (
    accept_task,
    decline_task,
    get_overview,
    get_profile,
    get_task,
    list_assigned_tasks,
    list_available_tasks,
    list_completed_tasks,
    update_task_status,
)
from backend.app.utils.dependencies import require_roles


router = APIRouter(prefix="/api/volunteers", tags=["Volunteer"])
volunteer_only = require_roles(UserRole.VOLUNTEER)


@router.get("/overview", response_model=VolunteerOverviewRead)
def volunteer_overview(current_user: User = Depends(volunteer_only), db: Session = Depends(get_db)):
    return get_overview(db, current_user)


@router.get("/profile", response_model=VolunteerProfileRead)
def volunteer_profile(current_user: User = Depends(volunteer_only), db: Session = Depends(get_db)):
    return get_profile(db, current_user)


@router.get("/tasks/available", response_model=list[VolunteerTaskRead])
def available_tasks(current_user: User = Depends(volunteer_only), db: Session = Depends(get_db)):
    return list_available_tasks(db, current_user)


@router.get("/tasks/assigned", response_model=list[VolunteerTaskRead])
def assigned_tasks(current_user: User = Depends(volunteer_only), db: Session = Depends(get_db)):
    return list_assigned_tasks(db, current_user)


@router.get("/tasks/completed", response_model=list[VolunteerTaskRead])
def completed_tasks(current_user: User = Depends(volunteer_only), db: Session = Depends(get_db)):
    return list_completed_tasks(db, current_user)


@router.get("/tasks/{task_id}", response_model=VolunteerTaskRead)
def task_detail(task_id: int = Path(gt=0), current_user: User = Depends(volunteer_only), db: Session = Depends(get_db)):
    return get_task(db, current_user, task_id)


@router.post("/tasks/{task_id}/accept", response_model=VolunteerTaskRead)
def accept_delivery_task(task_id: int = Path(gt=0), current_user: User = Depends(volunteer_only), db: Session = Depends(get_db)):
    return accept_task(db, current_user, task_id)


@router.post("/tasks/{task_id}/decline")
def decline_delivery_task(task_id: int = Path(gt=0), current_user: User = Depends(volunteer_only), db: Session = Depends(get_db)):
    decline_task(db, current_user, task_id)
    return {"status": "declined"}


@router.patch("/tasks/{task_id}/status", response_model=VolunteerTaskRead)
def update_delivery_status(
    request: DeliveryStatusUpdate,
    task_id: int = Path(gt=0),
    current_user: User = Depends(volunteer_only),
    db: Session = Depends(get_db),
):
    return update_task_status(db, current_user, task_id, request.status, request.confirmation)
