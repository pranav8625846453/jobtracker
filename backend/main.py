from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from sqlalchemy import func, inspect, or_, text
from sqlalchemy.orm import Session

from .auth import (
    ALGORITHM,
    SECRET_KEY,
    create_access_token,
    hash_password,
    verify_password,
)
from .database import Base, SessionLocal, engine
from .models import Job, User
from .schemas import JobCreate, JobPatch, JobResponse, UserCreate, UserResponse


app = FastAPI(title="Job Tracker API")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

Base.metadata.create_all(bind=engine)
if "user_id" not in {column["name"] for column in inspect(engine).get_columns("jobs")}:
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE jobs ADD COLUMN user_id INTEGER REFERENCES users(id)")
        )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=401,
        detail="Invalid authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        user_id = int(user_id)
    except (JWTError, ValueError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception
    return user


def get_owned_job(db: Session, job_id: int, current_user: User) -> Job:
    job = db.query(Job).filter(
        Job.id == job_id,
        Job.user_id == current_user.id,
    ).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/")
def home():
    return {"message": "welcome"}


@app.post("/register", response_model=UserResponse)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == user.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = User(
        name=user.name,
        email=user.email,
        hashed_password=hash_password(user.password),
    )
    db.add(new_user)
    db.flush()

    if db.query(User).count() == 1:
        db.query(Job).filter(Job.user_id.is_(None)).update(
            {Job.user_id: new_user.id},
            synchronize_session=False,
        )

    db.commit()
    db.refresh(new_user)
    return new_user


@app.post("/login")
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == form_data.username).first()
    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {
        "access_token": create_access_token(data={"sub": str(user.id)}),
        "token_type": "bearer",
    }


@app.get("/users/me")
def get_my_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
    }


@app.get("/users/my-jobs")
def get_my_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return {
        "user_name": current_user.name,
        "email": current_user.email,
        "jobs": db.query(Job).filter(Job.user_id == current_user.id).all(),
    }


@app.post("/jobs", response_model=JobResponse, status_code=201)
def create_job(
    job: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    new_job = Job(
        company_name=job.company_name,
        job_title=job.job_title,
        location=job.location,
        salary=job.salary,
        status=job.status,
        user_id=current_user.id,
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)
    return new_job


@app.get("/jobs", response_model=list[JobResponse])
def get_all_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Job).filter(Job.user_id == current_user.id).all()


@app.get("/jobs/count")
def count_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total = db.query(Job).filter(Job.user_id == current_user.id).count()
    return {"total_applications": total}


@app.get("/jobs/statistics")
def job_statistics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = db.query(Job.status, func.count(Job.id)).filter(
        Job.user_id == current_user.id
    ).group_by(Job.status).all()
    return {status: count for status, count in result}


@app.get("/jobs/status/{status}", response_model=list[JobResponse])
def get_jobs_by_status(
    status: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Job).filter(
        Job.user_id == current_user.id,
        Job.status == status,
    ).all()


@app.get("/jobs/search", response_model=list[JobResponse])
def search_jobs(
    location: str,
    status: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Job).filter(
        Job.user_id == current_user.id,
        Job.location == location,
        Job.status == status,
    ).all()


@app.get("/jobs/search/{company}", response_model=list[JobResponse])
def search_jobs_by_company(
    company: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Job).filter(
        Job.user_id == current_user.id,
        Job.company_name.ilike(f"%{company}%"),
    ).all()


@app.get("/jobs/location/{location}", response_model=list[JobResponse])
def get_jobs_by_location(
    location: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Job).filter(
        Job.user_id == current_user.id,
        Job.location == location,
    ).all()


@app.get("/jobs/sort/salary", response_model=list[JobResponse])
def sort_jobs_by_salary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Job).filter(
        Job.user_id == current_user.id
    ).order_by(Job.salary.desc()).all()


@app.get("/jobs/active", response_model=list[JobResponse])
def active_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Job).filter(
        Job.user_id == current_user.id,
        or_(Job.status == "Selected", Job.status == "Interview"),
    ).all()


@app.get("/jobs/join")
def get_jobs_with_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = db.query(
        Job.company_name,
        Job.job_title,
        Job.status,
        User.name,
    ).join(
        User,
        Job.user_id == User.id,
    ).filter(
        Job.user_id == current_user.id
    ).all()
    return [
        {
            "company": row.company_name,
            "job_title": row.job_title,
            "status": row.status,
            "user_name": row.name,
        }
        for row in results
    ]


@app.get("/jobs/{job_id:int}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_owned_job(db, job_id, current_user)


@app.patch("/jobs/{job_id:int}", response_model=JobResponse)
def update_job_partially(
    job_id: int,
    job_data: JobPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = get_owned_job(db, job_id, current_user)
    update_data = job_data.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in update_data.items():
        setattr(job, key, value)

    db.commit()
    db.refresh(job)
    return job


@app.delete("/jobs/{job_id:int}")
def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = get_owned_job(db, job_id, current_user)
    db.delete(job)
    db.commit()
    return {"message": "Job deleted successfully", "deleted_job": job_id}


@app.get("/dashboard/total")
def total_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total = db.query(Job).filter(Job.user_id == current_user.id).count()
    return {"total_applications": total}


@app.get("/dashboard/status")
def status_statistics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = db.query(Job.status, func.count(Job.id)).filter(
        Job.user_id == current_user.id
    ).group_by(Job.status).all()
    return {status: count for status, count in results}


@app.get("/dashboard/selection-rate")
def selection_rate(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Job).filter(Job.user_id == current_user.id)
    total = query.count()
    selected = query.filter(Job.status == "Selected").count()
    percentage = selected / total * 100 if total else 0
    return {
        "total_applications": total,
        "selected": selected,
        "selection_percentage": round(percentage, 2),
    }


@app.get("/dashboard/company-stats")
def company_statistics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = db.query(Job.company_name, func.count(Job.id)).filter(
        Job.user_id == current_user.id
    ).group_by(Job.company_name).all()
    return [
        {"company": company, "applications": count}
        for company, count in results
    ]


@app.get("/dashboard")
def dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Job).filter(Job.user_id == current_user.id)
    total = query.count()
    selected = query.filter(Job.status == "Selected").count()
    interview = query.filter(Job.status == "Interview").count()
    applied = query.filter(Job.status == "Applied").count()
    rejected = query.filter(Job.status == "Rejected").count()
    selection_rate = selected / total * 100 if total else 0
    return {
        "total_applications": total,
        "applied": applied,
        "interview": interview,
        "selected": selected,
        "rejected": rejected,
        "selection_rate": round(selection_rate, 2),
    }


@app.get("/about")
def about():
    return {"project": "Job Application Tracker", "technology": "FastAPI, SQLite"}
