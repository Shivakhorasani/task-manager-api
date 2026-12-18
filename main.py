from pathlib import Path
from urllib.parse import quote

from fastapi import (
    FastAPI, HTTPException, Depends,
    Query, UploadFile, File, Response
)

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from database import get_db
from models import TaskRecord, User, TaskAttachment
from auth import router as auth_router, get_current_user


app = FastAPI(title="Task Manager API")

app.include_router(auth_router)

MAX_FILE_SIZE = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".txt"
}


class Task(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    done: bool = False


class TaskResponse(Task):
    id: int
    model_config = ConfigDict(from_attributes=True)


class TaskPage(BaseModel):
    total: int
    page: int
    limit: int
    pages: int
    items: list[TaskResponse]


class AttachmentResponse(BaseModel):
    id: int
    task_id: int
    filename: str
    size: int

    model_config = ConfigDict(from_attributes=True)


@app.get("/")
async def home():
    return {"message": "Welcome to Task Manager API"}


# Database health check

def ping_database(db):
    db.execute(text("SELECT 1")).scalar_one()


@app.get("/health")
async def health_check(
    db: Session = Depends(get_db)
):
    try:
        await run_in_threadpool(ping_database, db)

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    return {"status": "ok"}


# Pagination

@app.get("/tasks", response_model=TaskPage)
def get_tasks(
    page: int = Query(1, ge=1, le=1000000),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    offset = (page - 1) * limit

    total = db.scalar(
        select(func.count())
        .select_from(TaskRecord)
        .where(TaskRecord.owner_id == current_user.id)
    )

    tasks = db.scalars(
        select(TaskRecord)
        .where(TaskRecord.owner_id == current_user.id)
        .order_by(TaskRecord.id)
        .offset(offset)
        .limit(limit)
    ).all()

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "pages": (total + limit - 1) // limit,
        "items": tasks
    }


# Ownership check

def get_owned_task(task_id, db, current_user):

    task = db.scalar(
        select(TaskRecord).where(
            TaskRecord.id == task_id,
            TaskRecord.owner_id == current_user.id
        )
    )

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    return task


# Get one task

@app.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return get_owned_task(task_id, db, current_user)


# Create task

@app.post("/tasks", status_code=201, response_model=TaskResponse)
def create_task(
    task: Task,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    new_task = TaskRecord(
        title=task.title,
        done=task.done,
        owner_id=current_user.id
    )

    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    return new_task


# Update task

@app.put("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task: Task,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    item = get_owned_task(task_id, db, current_user)

    item.title = task.title
    item.done = task.done

    db.commit()
    db.refresh(item)

    return item


# Delete task

@app.delete("/tasks/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    item = get_owned_task(task_id, db, current_user)

    db.delete(item)
    db.commit()

    return {"message": "Task deleted successfully"}


# Upload attachment

@app.post(
    "/tasks/{task_id}/attachments",
    response_model=AttachmentResponse,
    status_code=201
)
def upload_attachment(
    task_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    get_owned_task(task_id, db, current_user)

    filename = (file.filename or "").replace("\\", "/").split("/")[-1]

    if (
        not filename
        or len(filename) > 200
        or any(ord(char) < 32 or ord(char) == 127 for char in filename)
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename"
        )

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type"
        )

    content = file.file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File is too large"
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Empty file"
        )

    attachment = TaskAttachment(
        task_id=task_id,
        filename=filename,
        size=len(content),
        data=content
    )

    db.add(attachment)
    db.commit()
    db.refresh(attachment)

    return attachment


# List attachments

@app.get(
    "/tasks/{task_id}/attachments",
    response_model=list[AttachmentResponse]
)
def get_attachments(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    get_owned_task(task_id, db, current_user)

    return db.scalars(
        select(TaskAttachment)
        .where(TaskAttachment.task_id == task_id)
        .order_by(TaskAttachment.id)
    ).all()


# Download attachment

@app.get("/tasks/{task_id}/attachments/{attachment_id}")
def download_attachment(
    task_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    get_owned_task(task_id, db, current_user)

    attachment = db.scalar(
        select(TaskAttachment).where(
            TaskAttachment.id == attachment_id,
            TaskAttachment.task_id == task_id
        )
    )

    if attachment is None:
        raise HTTPException(
            status_code=404,
            detail="Attachment not found"
        )

    filename = quote(attachment.filename, safe="")

    return Response(
        content=attachment.data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition":
                f"attachment; filename*=UTF-8''{filename}",
            "X-Content-Type-Options": "nosniff"
        }
    )