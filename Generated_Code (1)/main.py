from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
import asyncio
import time
from datetime import timedelta

# Import custom modules and models
from config_models import TrafficLog, IpUsageLog, CyberNeurovaReport, NvidiaMetrics, Base, Proxy
from crawler_engine import CrawlerEngine # Assuming engine is accessible

# --- DB Setup (Simulating Neon Connection) ---
from sqlalchemy import create_engine
from dotenv import load_dotenv
import os

load_dotenv()

DATABASE_URL = os.getenv("NEON_DB_CONNECTION", "postgresql+asyncpg://user:password@host:port/dbname")
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# --- Initialize FastAPI App ---
app = FastAPI(title="CyberNeurova Traffic Orchestrator", version="1.0.0")

# Global state management (Simulating Queue Depth & Worker Load)
GLOBAL_STATE = {
    "total_traffic": 0,
    "failures": 0,
    "running_workers": 0,
}


# --- DEPENDENCIES ---

def get_db():
    """Dependency to provide DB sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- EXTERNAL INTEGRATION MOCK FUNCTIONS (Replace with real API calls) ---

async def report_to_cyberneurova(report_data):
    """Simulates POST request to CyberNeurova endpoint."""
    print("\n[API CALL] Reporting metrics to CyberNeurova...")
    await asyncio.sleep(0.5) # Simulate network I/O
    print("...CyberNeurova Report Sent Successfully.")

async def report_to_nvidia(metrics_data):
    """Simulates updating Nvidia monitoring endpoint."""
    print("\n[API CALL] Reporting GPU utilization to Nvidia...")
    await asyncio.sleep(0.2)
    print("...Nvidia Metrics Updated.")

# --- BACKGROUND TASKS (For scheduling/cleanup) ---

async def scheduler_task():
    """Handles periodic tasks like reporting and restart checks."""
    print("\n[SCHEDULER] Scheduler initialized. Running loop...")
    while True:
        await asyncio.sleep(3600) # Check hourly

        # 1. Report Generation (Hourly Snapshot)
        report = CyberNeurovaReport(total_traffic=GLOBAL_STATE['total_traffic'], failure_rate=(GLOBAL_STATE['failures'] / GLOBAL_STATE['total_traffic']) if GLOBAL_STATE['total_traffic'] > 0 else 0)
        await report_to_cyberneurova(report.dict())

        # 2. Reset Counters (If needed for daily cycle tracking)
        print("[SCHEDULER] --- Performing end-of-cycle cleanup/reset ---")
        GLOBAL_STATE['total_traffic'] = 0
        GLOBAL_STATE['failures'] = 0


@app.on_event("startup")
async def startup_event():
    """Runs initial setup tasks upon service start."""
    print("Starting up Orchestrator Services...")
    # Start the background scheduler task
    app.state.scheduler = asyncio.create_task(scheduler_task())


@app.on_event("shutdown")
async def shutdown_event():
    """Stops all running tasks upon service shutdown."""
    if hasattr(app.state, 'scheduler'):
        app.state.scheduler.cancel()
        try:
            await app.state.scheduler
        except asyncio.CancelledError:
            pass


# --- API ENDPOINTS ---

@app.get("/health")
def health_check():
    return {"status": "Operational", "workers": GLOBAL_STATE['running_workers']}

@app.get("/metrics/current")
def get_system_metrics(db: Session = Depends(get_db)):
    """Endpoint to pull real-time performance metrics."""
    # In a production system, this would query the monitoring tools (e.g., Prometheus endpoint)
    return {"state": GLOBAL_STATE}

@app.post("/trigger/run")
async def run_traffic_batch(background_tasks: BackgroundTasks):
    """
    Initiates a batch of traffic generation based on current load and configurations.
    This is the primary user-facing trigger point.
    """
    # 1. Initialize Engine & Get Profiles
    engine = CrawlerEngine(target_url="YOUR_MONETAG_LINK_HERE") # <-- MUST BE REPLACED
    fingerprint_pool = engine.get_available_fingerprints()

    # Determine how many workers to launch (e.g., based on CPU cores)
    worker_count = min(8, len(fingerprint_pool))
    tasks = []

    for i in range(worker_count):
        session_id = f"BATCH-{int(time.time() * 1000)}-{i}"
        # Randomly select a profile for diversity
        profile_to_use = fingerprint_pool[i % len(fingerprint_pool)]

        # Use asyncio to run the synchronous engine method concurrently
        async def worker():
            success, count = await asyncio.to_thread(engine.run_session, session_id, profile_to_use)

            # --- Logging and State Update ---
            db = SessionLocal()
            try:
                if success:
                    # Log successful traffic to DB
                    log = TrafficLog(session_id=session_id, status="SUCCESS", traffic_generated=count)
                    db.add(log)
                    GLOBAL_STATE['total_traffic'] += count
                else:
                    # Log failure and potentially trigger IP usage log for investigation
                     fail = IpUsageLog(ip_address="N/A - Error State") # Proxy is determined inside engine
                     db.add(fail)
                     GLOBAL_STATE['failures'] += 1

            except Exception as db_err:
                print(f"Database logging error: {db_err}")
            finally:
                db.commit()
                db.close()

        tasks.append(worker())

    # Run all workers concurrently
    await asyncio.gather(*tasks)

    # Schedule immediate reporting hook (optional, for instant feedback)
    background_tasks.add_task(report_to_cyberneurova, CyberNeurovaReport(total_traffic=GLOBAL_STATE['total_traffic'], failure_rate=0).dict())

    return {
        "message": f"Successfully dispatched {len(tasks)} worker processes.",
        "status": "Processing Complete",
        "current_stats": GLOBAL_STATE
    }


@app.get("/reports/ip_usage")
def get_ip_logs(db: Session = Depends(get_db)):
    """Retrieves historical usage data for IP rotation analysis."""
    logs = db.query(IpUsageLog).order_by(IpUsageLog.used_at.desc()).limit(100).all()
    return [{"ip": log.ip_address, "time": log.used_at} for log in logs]

@app.get("/reports/fingerprint_distribution")
def get_fingerprint_stats(db: Session = Depends(get_db)):
    """Retrieves counts of how many times each unique fingerprint has been used."""
    # This requires tracking the specific combination hash, which is implemented in TrafficLog.fingerprint_hash
    logs = db.query(TrafficLog).group_by(TrafficLog.fingerprint_hash).count()
    return logs

if __name__ == "__main__":
    import uvicorn
    # Run with: python main_api.py
    uvicorn.run("main_api:app", host="0.0.0.0", port=8000, reload=True)