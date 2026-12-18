from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import TaskRecord, User
from auth import router as auth_router, get_current_user


app = FastAPI(title="Task Manager API")

app.include_router(auth_router)


class Task(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    done: bool = False


class TaskResponse(Task):
    id: int
    model_config = ConfigDict(from_attributes=True)


@app.get("/")
def home():
    return {"message": "Welcome to Task Manager API"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/tasks", response_model=list[TaskResponse])
def get_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return db.scalars(
        select(TaskRecord)
        .where(TaskRecord.owner_id == current_user.id)
        .order_by(TaskRecord.id)
    ).all()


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


@app.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return get_owned_task(task_id, db, current_user)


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