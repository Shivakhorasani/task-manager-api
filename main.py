from fastapi import FastAPI, HTTPException
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Task Manager API")

tasks = []
next_id = 1


class Task(BaseModel):
    title: str
    done: bool = False


@app.get("/")
def home():
    return {"message": "Welcome to Task Manager API"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/tasks")
def get_tasks():
    return tasks


@app.post("/tasks", status_code=201)
def create_task(task: Task):
    global next_id

    new_task = {
        "id": next_id,
        "title": task.title,
        "done": task.done
    }

    tasks.append(new_task)
    next_id += 1

    return new_task

@app.put("/tasks/{task_id}")
def update_task(task_id: int, task: Task):

    for item in tasks:

        if item["id"] == task_id:

            item["title"] = task.title
            item["done"] = task.done

            return item

    raise HTTPException(
        status_code=404,
        detail="Task not found"
    )


@app.delete("/tasks/{task_id}")
def delete_task(task_id: int):

    for item in tasks:

        if item["id"] == task_id:

            tasks.remove(item)

            return {"message": "Task deleted successfully"}

    raise HTTPException(
        status_code=404,
        detail="Task not found"
    )