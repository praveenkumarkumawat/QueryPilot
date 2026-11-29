from fastapi import FastAPI
from app.api.health import router as health_router
from app.api.reports import router as reports_router

app = FastAPI(
    title="QueryPilot API",
    description="AI-powered natural language data analyst",
    version="0.1.0",
)

app.include_router(health_router)
app.include_router(reports_router)


@app.get("/")
def root():
    return {
        "message": "Welcome to QueryPilot",
        "status": "running",
        "version": "0.1.0",
    }
