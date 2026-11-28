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
        db.rollback()
        raise
    return menu


@app.get("/menus/{menu_id}", response_model=MenuResponse)
def get_menu_detail(
    menu_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _get_owned_menu_or_403(db, menu_id, current_user)


@app.patch("/menus/{menu_id}/status", response_model=MenuResponse)
def update_menu_status(
    menu_id: int,
    payload: MenuStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    menu = _get_owned_menu_or_403(db, menu_id, current_user)
    target = payload.status

    if target == "completed":
        unready = [item.name for item in menu.items if not item.is_prepared]
        if unready:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Belum bisa completed, bahan belum siap: {', '.join(unready)}.",
            )

    menu.status = target
    try:
        db.commit()
        db.refresh(menu)
    except Exception:
        db.rollback()
        raise
    return menu


@app.delete("/menus/{menu_id}", status_code=status.HTTP_200_OK)
def delete_menu(
    menu_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    menu = _get_owned_menu_or_403(db, menu_id, current_user)
    db.delete(menu)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"message": "Menu berhasil dihapus.", "id": menu_id}


@app.post("/menus/{menu_id}/items", response_model=MenuItemResponse, status_code=status.HTTP_201_CREATED)
def add_menu_item(
    menu_id: int,
    payload: MenuItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    menu = _get_owned_menu_or_403(db, menu_id, current_user)

    item = MenuItem(
        menu_id=menu.id,
        name=payload.name.strip(),
        quantity=payload.quantity,
        unit=payload.unit.strip(),
        is_prepared=False,
    )
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bahan dengan nama tersebut sudah ada di menu ini.",
        )
    return item


@app.patch("/menus/{menu_id}/items/{item_id}/toggle", response_model=MenuItemResponse)
def toggle_menu_item(
    menu_id: int,
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    menu = _get_owned_menu_or_403(db, menu_id, current_user)
    item = (
        db.query(MenuItem)
        .filter(MenuItem.id == item_id, MenuItem.menu_id == menu.id)
        .first()
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item bahan tidak ditemukan.")

    item.is_prepared = not item.is_prepared
    try:
        db.commit()
        db.refresh(item)
    except Exception:
        db.rollback()
        raise
    return item


@app.get("/public/menus", response_model=list[MenuResponse])
def list_public_menus(db: Session = Depends(get_db)):
    return (
        db.query(KitchenMenu)
        .filter(KitchenMenu.status != "archived")
        .order_by(KitchenMenu.id.desc())
        .all()
    )


@app.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    menu = db.query(KitchenMenu).filter(KitchenMenu.id == payload.menu_id).first()
    if not menu:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu tidak ditemukan.")

    if menu.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Menu sudah diarsipkan.")
    if menu.target_servings < payload.servings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Stok tidak cukup. Tersedia {menu.target_servings} porsi.",
        )

    menu.target_servings -= payload.servings
    order = Order(
        menu_id=menu.id,
        customer_name=payload.customer_name.strip(),
        servings=payload.servings,
        note=payload.note.strip(),
        status="pending",
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    return OrderResponse(
        id=order.id,
        menu_id=order.menu_id,
        menu_title=menu.title,
        customer_name=order.customer_name,
        servings=order.servings,
        note=order.note,
        status=order.status,
        created_at=order.created_at,
    )


@app.get("/orders", response_model=list[OrderResponse])
def list_orders(db: Session = Depends(get_db)):
    rows = db.query(Order).order_by(Order.id.desc()).all()
    menus_map = {m.id: m.title for m in db.query(KitchenMenu).all()}
    return [
        OrderResponse(
            id=o.id,
            menu_id=o.menu_id,
            menu_title=menus_map.get(o.menu_id),
            customer_name=o.customer_name,
            servings=o.servings,
            note=o.note,
            status=o.status,
            created_at=o.created_at,
        )
        for o in rows
    ]


@app.patch("/orders/{order_id}/status", response_model=OrderResponse)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pesanan tidak ditemukan.")

    order.status = payload.status
    db.commit()
    db.refresh(order)
    menu = db.query(KitchenMenu).filter(KitchenMenu.id == order.menu_id).first()

    return OrderResponse(
        id=order.id,
        menu_id=order.menu_id,
        menu_title=menu.title if menu else None,
        customer_name=order.customer_name,
        servings=order.servings,
        note=order.note,
        status=order.status,
        created_at=order.created_at,
    )
