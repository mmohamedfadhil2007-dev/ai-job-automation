from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, engine, get_db
from app.core.models import AgentRun, Job, UserProfile
from app.core.schemas import AgentRunDTO, JobDTO, UserProfileDTO, UserProfileUpsert


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="AI Job Automation MVP", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/profile", response_model=UserProfileDTO | None)
def get_profile(profile_id: str = "default_user", db: Session = Depends(get_db)):
    return db.get(UserProfile, profile_id)


@app.put("/api/profile", response_model=UserProfileDTO)
def upsert_profile(
    payload: UserProfileUpsert,
    profile_id: str = "default_user",
    db: Session = Depends(get_db),
):
    profile = db.get(UserProfile, profile_id)
    if profile is None:
        profile = UserProfile(id=profile_id, **payload.model_dump())
        db.add(profile)
    else:
        for k, v in payload.model_dump().items():
            setattr(profile, k, v)
    db.commit()
    db.refresh(profile)
    return profile


@app.get("/api/jobs", response_model=list[JobDTO])
def list_jobs(
    status: str | None = None,
    min_score: int | None = Query(default=None, ge=0, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(Job).order_by(Job.created_at.desc())
    if status:
        stmt = stmt.where(Job.status == status)
    if min_score is not None:
        stmt = stmt.where(Job.match_score >= min_score)
    return list(db.scalars(stmt).all())


@app.get("/api/agent-runs", response_model=list[AgentRunDTO])
def list_agent_runs(
    agent_name: str | None = None,
    job_id: str | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(AgentRun).order_by(AgentRun.created_at.desc()).limit(200)
    if agent_name:
        stmt = stmt.where(AgentRun.agent_name == agent_name)
    if job_id:
        stmt = stmt.where(AgentRun.job_id == job_id)
    return list(db.scalars(stmt).all())


# Mount module routers as they are built:
# from app.modules.agent1_search.router import router as search_router
# app.include_router(search_router)
#
# from app.modules.agent2_3_ai.router import router as ai_router
# app.include_router(ai_router)
#
# from app.modules.agent4_apply.router import router as apply_router
# app.include_router(apply_router)
