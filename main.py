
from fastapi import FastAPI

app = FastAPI(title="Task Manager API")


@app.get("/")
def home():
    return {"message": "Welcome to Task Manager API"}


@app.get("/health")
def health_check():
    return {"status": "ok"}

tasks = []
@app.get("/tasks")
def get_tasks():
    return tasks