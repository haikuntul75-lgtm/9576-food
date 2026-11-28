import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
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

BASE_DIR = Path(__file__).resolve().parent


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
    html_file = BASE_DIR / "index.html"
    if html_file.exists():
        return HTMLResponse(content=html_file.read_text(encoding="utf-8"))
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="index.html tidak ditemukan.")


@app.get("/daftar_menu.jpg", include_in_schema=False)
def serve_menu_poster():
    poster_file = BASE_DIR / "daftar_menu.jpg"
    if poster_file.exists():
        return FileResponse(poster_file)
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="daftar_menu.jpg tidak ditemukan.")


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
        query = query.filter(KitchenMenu.status == status_
