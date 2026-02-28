"""
Celery worker for processing financial analysis tasks asynchronously.

Architecture:
  ┌──────────┐      ┌───────┐      ┌────────────┐
  │  FastAPI  │─────▶│ Redis │─────▶│ Celery     │
  │  Server   │      │ Queue │      │ Worker(s)  │
  └──────────┘      └───────┘      └────────────┘
       │                                  │
       │         ┌──────────┐             │
       └────────▶│ SQLite   │◀────────────┘
                 │ Database │
                 └──────────┘

Usage:
    # Start Redis (required):
    redis-server

    # Start Celery worker:
    celery -A worker.celery_app worker --loglevel=info --pool=solo

    # Start FastAPI server:
    uvicorn main:app --host 0.0.0.0 --port 8000

    # Now POST /analyze/async returns immediately with a task_id
    # Poll GET /results/{task_id} to check status
"""

import os
import time
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

from celery import Celery
from crewai import Crew, Process

from agents import financial_analyst, investment_advisor, risk_assessor
from task import (
    analyze_financial_document_task,
    investment_analysis_task,
    risk_assessment_task,
)
from database import SessionLocal, AnalysisResult

# ─── Celery Configuration ────────────────────────────────────────────

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "financial_analyzer",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,               # Re-queue task if worker crashes
    worker_prefetch_multiplier=1,      # One task at a time per worker
    task_reject_on_worker_lost=True,   # Retry if worker dies mid-task
)


# ─── Celery Task ──────────────────────────────────────────────────────

@celery_app.task(bind=True, name="analyze_document_task", max_retries=2)
def analyze_document_task(self, task_id: str, query: str, file_path: str):
    """
    Process a financial document analysis in the background.
    Updates the database record with results when complete.
    """
    db = SessionLocal()
    start_time = time.time()

    try:
        # Mark as processing
        record = db.query(AnalysisResult).filter(AnalysisResult.id == task_id).first()
        if record:
            record.status = "processing"
            db.commit()

        # Run the CrewAI pipeline
        financial_crew = Crew(
            agents=[financial_analyst, investment_advisor, risk_assessor],
            tasks=[
                analyze_financial_document_task,
                investment_analysis_task,
                risk_assessment_task,
            ],
            process=Process.sequential,
        )

        result = financial_crew.kickoff({"query": query, "file_path": file_path})

        elapsed = round(time.time() - start_time, 2)

        # Save result to database
        if record:
            record.status = "completed"
            record.analysis = str(result)
            record.completed_at = datetime.now(timezone.utc)
            record.processing_time_seconds = elapsed
            db.commit()

        # Clean up uploaded file
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass

        return {
            "task_id": task_id,
            "status": "completed",
            "processing_time_seconds": elapsed,
        }

    except Exception as exc:
        elapsed = round(time.time() - start_time, 2)

        # Save error to database
        record = db.query(AnalysisResult).filter(AnalysisResult.id == task_id).first()
        if record:
            record.status = "failed"
            record.error = str(exc)
            record.completed_at = datetime.now(timezone.utc)
            record.processing_time_seconds = elapsed
            db.commit()

        # Clean up uploaded file
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass

        raise self.retry(exc=exc, countdown=10)

    finally:
        db.close()
