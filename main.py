import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from auth import create_access_token, get_current_user, hash_password, verify_password
from database import Base, SessionLocal, engine, get_db
from models import KitchenMenu, MenuItem, Order, User
from schemas import (
    LoginRequest,
    MenuCreate,
    MenuItemCreate,
    MenuItemResponse,
    MenuResponse,
    MenuStatusUpdate,
    OrderCreate,
    OrderResponse,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from seed import run_seed

load_dotenv()


class OrderStatusUpdate(BaseModel):
    status: Literal["pending", "cooking", "ready", "cancelled"] = Field(...)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        run_seed(db)
    finally:
        db.close()
    yield


app = FastAPI(title=os.getenv("APP_NAME", "9576 Food API"), lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def _get_owned_menu_or_403(db: Session, menu_id: int, user: User) -> KitchenMenu:
    menu = db.query(KitchenMenu).filter(KitchenMenu.id == menu_id).first()
    if menu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu tidak ditemukan.")
    if menu.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Anda tidak berhak mengakses menu ini.")
    return menu


@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/daftar_menu.jpg", include_in_schema=False)
def serve_menu_poster():
    return FileResponse(Path(__file__).with_name("daftar_menu.jpg"))


@app.post("/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email sudah terdaftar.")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email sudah terdaftar.")
    return user


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email atau password salah.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(user.id, user.email)
    return TokenResponse(access_token=token)


@app.get("/menus", response_model=list[MenuResponse])
def list_menus(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(KitchenMenu).filter(KitchenMenu.owner_id == current_user.id)
    if status_filter:
        query = query.filter(KitchenMenu.status == status_filter)
    if search:
        query = query.filter(KitchenMenu.title.ilike(f"%{search.strip()}%"))
    return query.order_by(KitchenMenu.id.desc()).all()


@app.post("/menus", response_model=MenuResponse, status_code=status.HTTP_201_CREATED)
def create_menu(
    payload: MenuCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    menu = KitchenMenu(
        owner_id=current_user.id,
        title=payload.title.strip(),
        target_servings=payload.target_servings,
        status="draft",
    )
    db.add(menu)
    try:
        db.commit()
        db.refresh(menu)
    except Exception:
