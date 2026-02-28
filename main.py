from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Depends
from fastapi.responses import JSONResponse
import os
import uuid
import time
from datetime import datetime, timezone
from typing import Optional

from crewai import Crew, Process
from sqlalchemy.orm import Session

from agents import financial_analyst, verifier, investment_advisor, risk_assessor
from task import (
    analyze_financial_document_task,
    investment_analysis_task,
    risk_assessment_task,
    verification_task,
)
from database import get_db, AnalysisResult, UserData, init_db

app = FastAPI(
    title="Financial Document Analyzer",
    description="AI-powered financial document analysis with multi-agent pipeline, async queue processing, and database storage.",
    version="2.0.0",
)

# Ensure DB tables exist on startup
init_db()


# ─── Core crew runner ─────────────────────────────────────────────────

def run_crew(query: str, file_path: str = "data/sample.pdf"):
    """Run the financial analysis crew with all agents and tasks."""
    financial_crew = Crew(
        agents=[financial_analyst, investment_advisor, risk_assessor],
        tasks=[analyze_financial_document_task, investment_analysis_task, risk_assessment_task],
        process=Process.sequential,
    )
    result = financial_crew.kickoff({'query': query, 'file_path': file_path})
    return result


# ─── Health Check ─────────────────────────────────────────────────────

@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Financial Document Analyzer API is running", "version": "2.0.0"}


# ─── Synchronous Analysis (original endpoint, now saves to DB) ────────

@app.post("/analyze")
async def analyze_document(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
    db: Session = Depends(get_db),
):
    """Analyze financial document synchronously. Waits for full result. Saves to database."""

    task_id = str(uuid.uuid4())
    file_path = f"data/financial_document_{task_id}.pdf"

    # Create DB record
    db_record = AnalysisResult(
        id=task_id,
        filename=file.filename,
        query=query,
        status="processing",
    )
    db.add(db_record)
    db.commit()

    start_time = time.time()

    try:
        os.makedirs("data", exist_ok=True)

        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        if query == "" or query is None:
            query = "Analyze this financial document for investment insights"

        response = run_crew(query=query.strip(), file_path=file_path)
        elapsed = round(time.time() - start_time, 2)

        # Update DB record with result
        db_record.status = "completed"
        db_record.analysis = str(response)
        db_record.completed_at = datetime.now(timezone.utc)
        db_record.processing_time_seconds = elapsed
        db.commit()

        return {
            "status": "success",
            "task_id": task_id,
            "query": query,
            "analysis": str(response),
            "file_processed": file.filename,
            "processing_time_seconds": elapsed,
        }

    except Exception as e:
        elapsed = round(time.time() - start_time, 2)
        db_record.status = "failed"
        db_record.error = str(e)
        db_record.completed_at = datetime.now(timezone.utc)
        db_record.processing_time_seconds = elapsed
        db.commit()
        raise HTTPException(status_code=500, detail=f"Error processing financial document: {str(e)}")

    finally:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass


# ─── Async Analysis (Queue Worker Model — requires Redis + Celery) ───

@app.post("/analyze/async")
async def analyze_document_async(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
    db: Session = Depends(get_db),
):
    """
    Submit a financial document for async analysis.
    Returns immediately with a task_id. Poll GET /results/{task_id} for status.
    Requires Redis + Celery worker running.
    """

    task_id = str(uuid.uuid4())
    file_path = f"data/financial_document_{task_id}.pdf"

    try:
        os.makedirs("data", exist_ok=True)

        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        if query == "" or query is None:
            query = "Analyze this financial document for investment insights"

        # Save pending record to database
        db_record = AnalysisResult(
            id=task_id,
            filename=file.filename,
            query=query.strip(),
            status="pending",
        )
        db.add(db_record)
        db.commit()

        # Dispatch to Celery worker queue
        from worker import analyze_document_task
        analyze_document_task.delay(task_id, query.strip(), file_path)

        return {
            "status": "accepted",
            "task_id": task_id,
            "message": "Analysis job submitted. Poll GET /results/{task_id} for status.",
        }

    except ImportError:
        # Celery/Redis not available — fall back to error message
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass
        raise HTTPException(
            status_code=503,
            detail="Async processing requires Redis + Celery. Start Redis and run: celery -A worker.celery_app worker --loglevel=info --pool=solo",
        )

    except Exception as e:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass
        raise HTTPException(status_code=500, detail=f"Error submitting analysis: {str(e)}")


# ─── Get Results ──────────────────────────────────────────────────────

@app.get("/results/{task_id}")
async def get_result(task_id: str, db: Session = Depends(get_db)):
    """Get the status and result of an analysis by task_id."""

    record = db.query(AnalysisResult).filter(AnalysisResult.id == task_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Task not found")

    response = {
        "task_id": record.id,
        "status": record.status,
        "filename": record.filename,
        "query": record.query,
        "created_at": str(record.created_at),
    }

    if record.status == "completed":
        response["analysis"] = record.analysis
        response["completed_at"] = str(record.completed_at)
        response["processing_time_seconds"] = record.processing_time_seconds

    elif record.status == "failed":
        response["error"] = record.error
        response["completed_at"] = str(record.completed_at)

    return response


# ─── List All Results ─────────────────────────────────────────────────

@app.get("/results")
async def list_results(
    limit: int = 20,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List all stored analysis results. Optionally filter by status."""

    query = db.query(AnalysisResult)
    if status:
        query = query.filter(AnalysisResult.status == status)
    records = query.order_by(AnalysisResult.created_at.desc()).limit(limit).all()

    return {
        "total": len(records),
        "results": [
            {
                "task_id": r.id,
                "status": r.status,
                "filename": r.filename,
                "query": r.query,
                "created_at": str(r.created_at),
                "completed_at": str(r.completed_at) if r.completed_at else None,
                "processing_time_seconds": r.processing_time_seconds,
            }
            for r in records
        ],
    }


# ─── Delete a Result ──────────────────────────────────────────────────

@app.delete("/results/{task_id}")
async def delete_result(task_id: str, db: Session = Depends(get_db)):
    """Delete a stored analysis result."""

    record = db.query(AnalysisResult).filter(AnalysisResult.id == task_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Task not found")

    db.delete(record)
    db.commit()
    return {"status": "deleted", "task_id": task_id}


# ─── User Management ─────────────────────────────────────────────────

@app.post("/users")
async def create_user(
    name: str = Form(...),
    email: str = Form(...),
    db: Session = Depends(get_db),
):
    """Register a new user."""

    existing = db.query(UserData).filter(UserData.email == email).first()
    if existing:
        raise HTTPException(status_code=409, detail="User with this email already exists")

    user = UserData(
        id=str(uuid.uuid4()),
        name=name,
        email=email,
    )
    db.add(user)
    db.commit()

    return {
        "status": "created",
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
    }


@app.get("/users")
async def list_users(db: Session = Depends(get_db)):
    """List all registered users."""

    users = db.query(UserData).all()
    return {
        "total": len(users),
        "users": [
            {
                "user_id": u.id,
                "name": u.name,
                "email": u.email,
                "total_requests": u.total_requests,
                "created_at": str(u.created_at),
            }
            for u in users
        ],
    }


@app.get("/users/{user_id}")
async def get_user(user_id: str, db: Session = Depends(get_db)):
    """Get user details."""

    user = db.query(UserData).filter(UserData.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "total_requests": user.total_requests,
        "created_at": str(user.created_at),
        "last_request_at": str(user.last_request_at) if user.last_request_at else None,
    }


# ─── Entry Point ──────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
