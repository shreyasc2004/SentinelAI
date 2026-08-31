from fastapi import FastAPI, Depends, HTTPException, Header, BackgroundTasks, WebSocket, WebSocketDisconnect
from typing import Dict, List
import asyncio
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import uuid
import urllib.request
import json

import models
import schemas
import auth
from fastapi.security import OAuth2PasswordRequestForm
from datetime import timedelta
from database import engine, get_db, Base, SessionLocal
from services.langchain_service import analyze_error

# Create tables for SQLite locally
Base.metadata.create_all(bind=engine)

# Auto-migrate: Add the new columns if they don't exist (works for both SQLite and Postgres)
from sqlalchemy import text
try:
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE errors ADD COLUMN source_code_context TEXT"))
except Exception:
    pass

try:
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE errors ADD COLUMN recent_logs TEXT"))
except Exception:
    pass

app = FastAPI(title="SentinelAI API")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, api_key: str):
        await websocket.accept()
        if api_key not in self.active_connections:
            self.active_connections[api_key] = []
        self.active_connections[api_key].append(websocket)

    def disconnect(self, websocket: WebSocket, api_key: str):
        if api_key in self.active_connections:
            if websocket in self.active_connections[api_key]:
                self.active_connections[api_key].remove(websocket)
            if not self.active_connections[api_key]:
                del self.active_connections[api_key]

    async def broadcast(self, message: dict, api_key: str):
        if api_key in self.active_connections:
            for connection in self.active_connections[api_key]:
                try:
                    await connection.send_json(message)
                except Exception:
                    pass

manager = ConnectionManager()

main_loop = None

@app.on_event("startup")
async def startup_event():
    global main_loop
    main_loop = asyncio.get_running_loop()

def broadcast_sync(message: dict, api_key: str):
    try:
        if main_loop and main_loop.is_running():
            asyncio.run_coroutine_threadsafe(manager.broadcast(message, api_key), main_loop)
    except Exception as e:
        print(f"Broadcast error: {e}")

@app.websocket("/ws/{api_key}")
async def websocket_endpoint(websocket: WebSocket, api_key: str):
    await manager.connect(websocket, api_key)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, api_key)

@app.get("/")
def read_root():
    return FileResponse("static/index.html")

@app.get("/login")
def read_login():
    return FileResponse("static/login.html")

# --- AUTHENTICATION ROUTES ---

@app.post("/api/auth/register", response_model=schemas.UserResponse, status_code=201)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed_password = auth.get_password_hash(user.password)
    new_user = models.User(email=user.email, hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@app.post("/api/auth/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
        
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

# --- END AUTHENTICATION ROUTES ---

def get_project_by_api_key(api_key: str, db: Session):
    print(f"--- DEBUG: Received API Key: '{api_key}' ---")
    project = db.query(models.Project).filter(models.Project.api_key == api_key).first()
    if not project:
        print("--- DEBUG: Project not found in DB! ---")
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return project

@app.post("/api/projects", response_model=schemas.ProjectResponseSchema)
def create_project(project: schemas.ProjectCreateSchema, db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    db_project = models.Project(name=project.name, api_key=str(uuid.uuid4()), user_id=current_user.id, discord_webhook_url=project.discord_webhook_url)
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project

@app.get("/api/projects", response_model=list[schemas.ProjectResponseSchema])
def get_projects(db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    return db.query(models.Project).filter(models.Project.user_id == current_user.id).all()

@app.patch("/api/projects/{api_key}", response_model=schemas.ProjectResponseSchema)
def update_project(
    api_key: str, 
    project_update: schemas.ProjectUpdateSchema, 
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(auth.get_current_user)
):
    project = get_project_by_api_key(api_key, db)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this project")
    
    project.discord_webhook_url = project_update.discord_webhook_url
    db.commit()
    db.refresh(project)
    return project

def process_error_background(error_id: str):
    db = SessionLocal()
    try:
        error_event = db.query(models.ErrorEvent).filter(models.ErrorEvent.id == error_id).first()
        if not error_event:
            return
        
        # Call LangChain LLM
        analysis = analyze_error(
            error_type=error_event.error_type,
            error_message=error_event.error_message,
            stack_trace=error_event.stack_trace,
            context_locals=error_event.context_locals or "",
            source_code_context=error_event.source_code_context,
            recent_logs=error_event.recent_logs
        )
        
        # Save AI analysis to DB
        error_event.ai_explanation = analysis.explanation
        error_event.ai_fix = analysis.suggested_fix
        
        # Check for Discord Webhook
        project = db.query(models.Project).filter(models.Project.id == error_event.project_id).first()
        api_key = project.api_key if project else None
        
        # Use project-specific webhook first, fallback to global .env webhook
        webhook_url = project.discord_webhook_url if project and project.discord_webhook_url else None
        
        if not webhook_url:
            import os
            webhook_url = os.getenv("DISCORD_WEBHOOK_URL")

        if webhook_url:
            webhook_data = {
                "content": f"🚨 **New Crash Detected: {error_event.error_type}**\n```{error_event.error_message}```\n**AI Fix Suggestion:**\n{analysis.suggested_fix}"
            }
            try:
                req = urllib.request.Request(
                    webhook_url, 
                    data=json.dumps(webhook_data).encode('utf-8'), 
                    headers={
                        'Content-Type': 'application/json',
                        'User-Agent': 'SmartErrorTracker/1.0'
                    }, 
                    method='POST'
                )
                urllib.request.urlopen(req, timeout=5.0)
            except Exception as hook_err:
                print(f"Failed to send Discord webhook: {hook_err}")
                
        db.commit()
        if api_key:
            broadcast_sync({"type": "ai_analysis_complete"}, api_key)
    except Exception as e:
        print(f"Background AI task failed for {error_id}: {e}")
    finally:
        db.close()

@app.post("/api/ingest", status_code=202)
def ingest_error(
    payload: schemas.ErrorIngestSchema, 
    background_tasks: BackgroundTasks,
    x_api_key: str = Header(...), 
    db: Session = Depends(get_db)
):
    project = get_project_by_api_key(x_api_key, db)
    
    # Check if this exact error already exists and is unresolved
    existing_error = db.query(models.ErrorEvent).filter(
        models.ErrorEvent.project_id == project.id,
        models.ErrorEvent.error_type == payload.error_type,
        models.ErrorEvent.error_message == payload.error_message,
        models.ErrorEvent.status == "unresolved"
    ).first()
    
    from datetime import datetime, timezone
    
    if existing_error:
        # Deduplicate: just increment occurrences and update last seen
        existing_error.occurrences += 1
        existing_error.last_seen_at = datetime.now(timezone.utc)
        db.commit()
        broadcast_sync({"type": "duplicate_error"}, x_api_key)
        return {"message": "Error deduplicated", "id": existing_error.id}
    
    # If not found, create a new error
    db_error = models.ErrorEvent(
        project_id=project.id,
        error_type=payload.error_type,
        error_message=payload.error_message,
        stack_trace=payload.stack_trace,
        context_locals=payload.context_locals,
        source_code_context=payload.source_code_context,
        recent_logs=payload.recent_logs
    )
    db.add(db_error)
    db.commit()
    db.refresh(db_error)
    
    broadcast_sync({"type": "new_error"}, x_api_key)
    background_tasks.add_task(process_error_background, db_error.id)
    
    return {"message": "Error ingested successfully", "id": db_error.id}

@app.get("/api/errors", response_model=list[schemas.ErrorResponseSchema])
def get_errors(x_api_key: str = Header(...), db: Session = Depends(get_db), current_user: models.User = Depends(auth.get_current_user)):
    project = get_project_by_api_key(x_api_key, db)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this project")
    errors = db.query(models.ErrorEvent).filter(
        models.ErrorEvent.project_id == project.id,
        models.ErrorEvent.status == "unresolved"
    ).order_by(models.ErrorEvent.created_at.desc()).all()
    return errors

@app.patch("/api/errors/{error_id}/status")
def update_error_status(
    error_id: str, 
    status_update: schemas.ErrorStatusUpdateSchema,
    x_api_key: str = Header(...), 
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    project = get_project_by_api_key(x_api_key, db)
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this project")
    error_event = db.query(models.ErrorEvent).filter(
        models.ErrorEvent.id == error_id, 
        models.ErrorEvent.project_id == project.id
    ).first()
    
    if not error_event:
        raise HTTPException(status_code=404, detail="Error not found")
        
    error_event.status = status_update.status
    db.commit()
    return {"message": f"Status updated to {status_update.status}"}
