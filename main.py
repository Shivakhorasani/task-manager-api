
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import TaskRecord

app = FastAPI(title="Task Manager API")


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
def get_tasks(db: Session = Depends(get_db)):

    return db.scalars(
        select(TaskRecord).order_by(TaskRecord.id)
    ).all()


@app.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(task_id: int, db: Session = Depends(get_db)):

    task = db.get(TaskRecord, task_id)

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    return task


@app.post("/tasks", status_code=201, response_model=TaskResponse)
def create_task(task: Task, db: Session = Depends(get_db)):

    new_task = TaskRecord(
        title=task.title,
        done=task.done
    )

    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    return new_task


@app.put("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task: Task,
    db: Session = Depends(get_db)
):

    item = db.get(TaskRecord, task_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    item.title = task.title
    item.done = task.done

    db.commit()
    db.refresh(item)

    return item


@app.delete("/tasks/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(get_db)
):

    item = db.get(TaskRecord, task_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    db.delete(item)
    db.commit()

    return {"message": "Task deleted successfully"}
