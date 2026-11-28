import os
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

FALLBACK_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>9576 Food — Pemesanan & Manajemen Dapur</title>
  <style>
    :root {
      --bg: #faf9f6;
      --surface: #ffffff;
      --surface-alt: #f5f3ef;
      --border: #e7e5e4;
      --text: #1c1917;
      --text-muted: #78716c;
      --accent: #ea580c;
      --accent-hover: #c2410c;
    }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); }
    header {
      background: var(--surface); border-bottom: 1px solid var(--border);
      padding: 14px 24px; display: flex; justify-content: space-between; align-items: center;
      position: sticky; top: 0; z-index: 10;
    }
    .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 1.05rem; }
    .brand-dot { width: 10px; height: 10px; border-radius: 3px; background: var(--accent); }
    .brand span { color: var(--text-muted); font-weight: 500; font-size: 0.85rem; }
    .nav-actions { display: flex; gap: 8px; align-items: center; }
    .btn {
      display: inline-flex; align-items: center; justify-content: center;
      padding: 9px 15px; border-radius: 7px; font-size: 0.88rem; font-weight: 600;
      cursor: pointer; border: 1px solid transparent; text-decoration: none;
    }
    .btn-primary { background: var(--accent); color: #fff; }
    .btn-primary:hover { background: var(--accent-hover); }
    .btn-outline { background: var(--surface); color: #44403c; border-color: #d6d3d1; }
    .btn-outline:hover { background: var(--surface-alt); }
    .btn-sm { padding: 5px 10px; font-size: 0.8rem; border-radius: 6px; }
    .main-wrap { max-width: 900px; margin: 28px auto; padding: 0 20px; }
    .page-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-bottom: 20px; }
    .page-head h2 { margin: 0; font-size: 1.25rem; }
    .page-head p { margin: 4px 0 0; font-size: 0.85rem; color: var(--text-muted); }
    .card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
      padding: 20px; margin-bottom: 16px; box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }
    .badge { display: inline-block; padding: 3px 8px; border-radius: 99px; font-size: 0.75rem; font-weight: 600; background: #ffedd5; color: #9a3412; }
    input, select {
      width: 100%; padding: 9px 12px; border: 1px solid #d6d3d1; border-radius: 7px;
      margin-top: 4px; margin-bottom: 12px; font-size: 0.9rem;
    }
    label { font-size: 0.85rem; font-weight: 600; color: #44403c; }
    .hidden { display: none !important; }
    .toast {
      position: fixed; bottom: 20px; right: 20px; background: #1c1917; color: #fff;
      padding: 12px 16px; border-radius: 8px; font-size: 0.88rem; z-index: 50;
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="brand-dot"></div>
      9576 Food <span>Pemesanan &amp; Dapur</span>
    </div>
    <div class="nav-actions">
      <button class="btn btn-outline btn-sm" onclick="showTab('customer')">Pelanggan</button>
      <button class="btn btn-outline btn-sm" onclick="showTab('staff')">Portal Staf</button>
      <button id="logoutBtn" class="btn btn-outline btn-sm hidden" onclick="logout()">Keluar</button>
    </div>
  </header>

  <main class="main-wrap">
    <section id="customerView">
      <div class="page-head">
        <div>
          <h2>Menu Tersedia Hari Ini</h2>
          <p>Pilih menu dan buat pesanan langsung ke dapur.</p>
        </div>
        <button class="btn btn-outline btn-sm" onclick="loadPublicMenus()">Muat Ulang</button>
      </div>
      <div id="publicMenuGrid" class="grid"></div>

      <div class="card" style="margin-top: 24px;">
        <h3 style="margin-top:0;">Form Pemesanan</h3>
        <form onsubmit="submitOrder(event)">
          <label>Pilih Menu</label>
          <select id="orderMenuId" required></select>
          <label>Nama Pemesan</label>
          <input id="orderCustomer" placeholder="Contoh: Keyza" required />
          <label>Jumlah Porsi</label>
          <input id="orderServings" type="number" min="1" value="1" required />
          <label>Catatan (Opsional)</label>
          <input id="orderNote" placeholder="Contoh: Pedas sedang, tanpa daun bawang" />
          <button class="btn btn-primary" type="submit">Kirim Pesanan</button>
        </form>
      </div>

      <div class="card">
        <h3 style="margin-top:0;">Antrean Pesanan Terbaru</h3>
        <div id="publicOrdersList"></div>
      </div>
    </section>

    <section id="staffView" class="hidden">
      <div id="authSection" class="card" style="max-width: 400px; margin: 20px auto;">
        <h3 style="margin-top:0;">Login Staf Dapur</h3>
        <form onsubmit="loginStaff(event)">
          <label>Email</label>
          <input id="loginEmail" type="email" value="admin@dapurkita.id" required />
          <label>Password</label>
          <input id="loginPass" type="password" value="admin123" required />
          <button class="btn btn-primary" style="width:100%;" type="submit">Masuk</button>
        </form>
      </div>

      <div id="dashboardSection" class="hidden">
        <div class="page-head">
          <div>
            <h2>Dashboard Dapur</h2>
            <p>Kelola stok menu dan status pesanan masuk.</p>
          </div>
          <button class="btn btn-outline btn-sm" onclick="loadDashboard()">Refresh Data</button>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Tambah Menu Baru</h3>
          <form onsubmit="createMenu(event)">
            <label>Nama Menu</label>
            <input id="newMenuTitle" placeholder="Contoh: Nasi Goreng Spesial 9576" required />
            <label>Stok Porsi</label>
            <input id="newMenuServings" type="number" min="1" value="15" required />
            <button class="btn btn-primary" type="submit">Simpan Menu</button>
          </form>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Daftar Menu Dapur</h3>
          <div id="staffMenuList"></div>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Pesanan Masuk</h3>
          <div id="staffOrderList"></div>
        </div>
      </div>
    </section>
  </main>

  <div id="toast" class="toast hidden"></div>

  <script>
    let token = localStorage.getItem('token') || '';

    function notify(msg) {
      const el = document.getElementById('toast');
      el.textContent = msg;
      el.classList.remove('hidden');
      setTimeout(() => el.classList.add('hidden'), 3000);
    }

    function showTab(tab) {
      document.getElementById('customerView').classList.toggle('hidden', tab !== 'customer');
      document.getElementById('staffView').classList.toggle('hidden', tab !== 'staff');
      if (tab === 'staff') renderStaffState();
      else { loadPublicMenus(); loadPublicOrders(); }
    }

    function renderStaffState() {
      const loggedIn = Boolean(token);
      document.getElementById('authSection').classList.toggle('hidden', loggedIn);
      document.getElementById('dashboardSection').classList.toggle('hidden', !loggedIn);
      document.getElementById('logoutBtn').classList.toggle('hidden', !loggedIn);
      if (loggedIn) loadDashboard();
    }

    function logout() {
      token = '';
      localStorage.removeItem('token');
      renderStaffState();
      notify('Berhasil keluar.');
    }

    async function loadPublicMenus() {
      const res = await fetch('/public/menus');
      const menus = await res.json();
      const grid = document.getElementById('publicMenuGrid');
      const sel = document.getElementById('orderMenuId');
      grid.innerHTML = menus.length ? menus.map(m => `
        <div class="card" style="margin:0;">
          <span class="badge">${m.status}</span>
          <h3 style="margin:10px 0 6px;">${m.title}</h3>
          <p style="margin:0; color:#78716c; font-size:0.88rem;">Tersedia: <b>${m.target_servings}</b> porsi</p>
        </div>
      `).join('') : '<p>Belum ada menu tersedia.</p>';
      sel.innerHTML = menus.map(m => `<option value="${m.id}">${m.title} (Sisa ${m.target_servings})</option>`).join('');
    }

    async function loadPublicOrders() {
      const res = await fetch('/orders');
      const orders = await res.json();
      document.getElementById('publicOrdersList').innerHTML = orders.length ? orders.map(o => `
        <div style="padding:10px 0; border-bottom:1px solid #e7e5e4; display:flex; justify-content:space-between;">
          <div><b>${o.customer_name}</b> — ${o.menu_title || 'Menu'} (${o.servings}x)</div>
          <span class="badge">${o.status}</span>
        </div>
      `).join('') : '<p style="color:#78716c;">Belum ada pesanan.</p>';
    }

    async function submitOrder(e) {
      e.preventDefault();
      const body = {
        menu_id: Number(document.getElementById('orderMenuId').value),
        customer_name: document.getElementById('orderCustomer').value,
        servings: Number(document.getElementById('orderServings').value),
        note: document.getElementById('orderNote').value
      };
      const res = await fetch('/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await res.json();
      if (!res.ok) return notify(data.detail || 'Gagal memesan');
      notify('Pesanan berhasil dibuat!');
      e.target.reset();
      loadPublicMenus();
      loadPublicOrders();
    }

    async function loginStaff(e) {
      e.preventDefault();
      const res = await fetch('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: document.getElementById('loginEmail').value,
          password: document.getElementById('loginPass').value
        })
      });
      const data = await res.json();
      if (!res.ok) return notify(data.detail || 'Login gagal');
      token = data.access_token;
      localStorage.setItem('token', token);
      renderStaffState();
      notify('Login berhasil!');
    }

    async function loadDashboard() {
      const headers = { 'Authorization': 'Bearer ' + token };
      const [mRes, oRes] = await Promise.all([
        fetch('/menus', { headers }),
        fetch('/orders', { headers })
      ]);
      if (mRes.status === 401) return logout();
      const menus = await mRes.json();
      const orders = await oRes.json();

      document.getElementById('staffMenuList').innerHTML = menus.map(m => `
        <div style="padding:10px 0; border-bottom:1px solid #e7e5e4; display:flex; justify-content:space-between; align-items:center;">
          <div><b>${m.title}</b> — ${m.target_servings} porsi <span class="badge">${m.status}</span></div>
          <div style="display:flex; gap:6px;">
            <button class="btn btn-outline btn-sm" onclick="setMenuStatus(${m.id}, 'ready')">Ready</button>
            <button class="btn btn-outline btn-sm" onclick="deleteMenu(${m.id})">Hapus</button>
          </div>
        </div>
      `).join('');

      document.getElementById('staffOrderList').innerHTML = orders.map(o => `
        <div style="padding:10px 0; border-bottom:1px solid #e7e5e4; display:flex; justify-content:space-between; align-items:center;">
          <div><b>#${o.id} ${o.customer_name}</b> — ${o.menu_title} (${o.servings}x) <small>${o.note || ''}</small></div>
          <select style="width:auto; margin:0;" onchange="setOrderStatus(${o.id}, this.value)">
            ${['pending', 'cooking', 'ready', 'cancelled'].map(s => `<option value="${s}" ${o.status === s ? 'selected' : ''}>${s}</option>`).join('')}
          </select>
        </div>
      `).join('');
    }

    async function createMenu(e) {
      e.preventDefault();
      const res = await fetch('/menus', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify({
          title: document.getElementById('newMenuTitle').value,
          target_servings: Number(document.getElementById('newMenuServings').value)
        })
      });
      if (res.ok) {
        notify('Menu ditambahkan');
        e.target.reset();
        loadDashboard();
      }
    }

    async function setMenuStatus(id, status) {
      const res = await fetch(`/menus/${id}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify({ status })
      });
      const data = await res.json();
      if (!res.ok) return notify(data.detail || 'Gagal ubah status');
      notify('Status menu diperbarui');
      loadDashboard();
    }

    async function deleteMenu(id) {
      await fetch(`/menus/${id}`, {
        method: 'DELETE',
        headers: { 'Authorization': 'Bearer ' + token }
      });
      notify('Menu dihapus');
      loadDashboard();
    }

    async function setOrderStatus(id, status) {
      await fetch(`/orders/${id}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify({ status })
      });
      notify('Status pesanan diperbarui');
    }

    loadPublicMenus();
    loadPublicOrders();
  </script>
</body>
</html>
"""


class OrderStatusUpdate(BaseModel):
    status: Literal["pending", "cooking", "ready", "cancelled"] = Field(...)


def init_db():
    """Bikin tabel + seed. Dipanggil langsung saat modul di-import
    (lifespan nggak reliable di Vercel serverless)."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        run_seed(db)
    except Exception as e:
        db.rollback()
        print("Seed error:", e)
    finally:
        db.close()


init_db()

app = FastAPI(title=os.getenv("APP_NAME", "9576 Food API"))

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
    for candidate in (BASE_DIR / "index.html", Path.cwd() / "index.html", Path("/var/task/index.html")):
        if candidate.exists():
            return HTMLResponse(content=candidate.read_text(encoding="utf-8"))
    return HTMLResponse(content=FALLBACK_HTML)


@app.get("/daftar_menu.jpg", include_in_schema=False)
def serve_menu_poster():
    for candidate in (BASE_DIR / "daftar_menu.jpg", Path.cwd() / "daftar_menu.jpg", Path("/var/task/daftar_menu.jpg")):
        if candidate.exists():
            return FileResponse(candidate)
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
        note=(payload.note or "").strip(),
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
import os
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

FALLBACK_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>9576 Food — Pemesanan & Manajemen Dapur</title>
  <style>
    :root {
      --bg: #faf9f6;
      --surface: #ffffff;
      --surface-alt: #f5f3ef;
      --border: #e7e5e4;
      --text: #1c1917;
      --text-muted: #78716c;
      --accent: #ea580c;
      --accent-hover: #c2410c;
    }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); }
    header {
      background: var(--surface); border-bottom: 1px solid var(--border);
      padding: 14px 24px; display: flex; justify-content: space-between; align-items: center;
      position: sticky; top: 0; z-index: 10;
    }
    .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 1.05rem; }
    .brand-dot { width: 10px; height: 10px; border-radius: 3px; background: var(--accent); }
    .brand span { color: var(--text-muted); font-weight: 500; font-size: 0.85rem; }
    .nav-actions { display: flex; gap: 8px; align-items: center; }
    .btn {
      display: inline-flex; align-items: center; justify-content: center;
      padding: 9px 15px; border-radius: 7px; font-size: 0.88rem; font-weight: 600;
      cursor: pointer; border: 1px solid transparent; text-decoration: none;
    }
    .btn-primary { background: var(--accent); color: #fff; }
    .btn-primary:hover { background: var(--accent-hover); }
    .btn-outline { background: var(--surface); color: #44403c; border-color: #d6d3d1; }
    .btn-outline:hover { background: var(--surface-alt); }
    .btn-sm { padding: 5px 10px; font-size: 0.8rem; border-radius: 6px; }
    .main-wrap { max-width: 900px; margin: 28px auto; padding: 0 20px; }
    .page-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-bottom: 20px; }
    .page-head h2 { margin: 0; font-size: 1.25rem; }
    .page-head p { margin: 4px 0 0; font-size: 0.85rem; color: var(--text-muted); }
    .card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
      padding: 20px; margin-bottom: 16px; box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }
    .badge { display: inline-block; padding: 3px 8px; border-radius: 99px; font-size: 0.75rem; font-weight: 600; background: #ffedd5; color: #9a3412; }
    input, select {
      width: 100%; padding: 9px 12px; border: 1px solid #d6d3d1; border-radius: 7px;
      margin-top: 4px; margin-bottom: 12px; font-size: 0.9rem;
    }
    label { font-size: 0.85rem; font-weight: 600; color: #44403c; }
    .hidden { display: none !important; }
    .toast {
      position: fixed; bottom: 20px; right: 20px; background: #1c1917; color: #fff;
      padding: 12px 16px; border-radius: 8px; font-size: 0.88rem; z-index: 50;
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="brand-dot"></div>
      9576 Food <span>Pemesanan &amp; Dapur</span>
    </div>
    <div class="nav-actions">
      <button class="btn btn-outline btn-sm" onclick="showTab('customer')">Pelanggan</button>
      <button class="btn btn-outline btn-sm" onclick="showTab('staff')">Portal Staf</button>
      <button id="logoutBtn" class="btn btn-outline btn-sm hidden" onclick="logout()">Keluar</button>
    </div>
  </header>

  <main class="main-wrap">
    <section id="customerView">
      <div class="page-head">
        <div>
          <h2>Menu Tersedia Hari Ini</h2>
          <p>Pilih menu dan buat pesanan langsung ke dapur.</p>
        </div>
        <button class="btn btn-outline btn-sm" onclick="loadPublicMenus()">Muat Ulang</button>
      </div>
      <div id="publicMenuGrid" class="grid"></div>

      <div class="card" style="margin-top: 24px;">
        <h3 style="margin-top:0;">Form Pemesanan</h3>
        <form onsubmit="submitOrder(event)">
          <label>Pilih Menu</label>
          <select id="orderMenuId" required></select>
          <label>Nama Pemesan</label>
          <input id="orderCustomer" placeholder="Contoh: Keyza" required />
          <label>Jumlah Porsi</label>
          <input id="orderServings" type="number" min="1" value="1" required />
          <label>Catatan (Opsional)</label>
          <input id="orderNote" placeholder="Contoh: Pedas sedang, tanpa daun bawang" />
          <button class="btn btn-primary" type="submit">Kirim Pesanan</button>
        </form>
      </div>

      <div class="card">
        <h3 style="margin-top:0;">Antrean Pesanan Terbaru</h3>
        <div id="publicOrdersList"></div>
      </div>
    </section>

    <section id="staffView" class="hidden">
      <div id="authSection" class="card" style="max-width: 400px; margin: 20px auto;">
        <h3 style="margin-top:0;">Login Staf Dapur</h3>
        <form onsubmit="loginStaff(event)">
          <label>Email</label>
          <input id="loginEmail" type="email" value="admin@dapurkita.id" required />
          <label>Password</label>
          <input id="loginPass" type="password" value="admin123" required />
          <button class="btn btn-primary" style="width:100%;" type="submit">Masuk</button>
        </form>
      </div>

      <div id="dashboardSection" class="hidden">
        <div class="page-head">
          <div>
            <h2>Dashboard Dapur</h2>
            <p>Kelola stok menu dan status pesanan masuk.</p>
          </div>
          <button class="btn btn-outline btn-sm" onclick="loadDashboard()">Refresh Data</button>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Tambah Menu Baru</h3>
          <form onsubmit="createMenu(event)">
            <label>Nama Menu</label>
            <input id="newMenuTitle" placeholder="Contoh: Nasi Goreng Spesial 9576" required />
            <label>Stok Porsi</label>
            <input id="newMenuServings" type="number" min="1" value="15" required />
            <button class="btn btn-primary" type="submit">Simpan Menu</button>
          </form>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Daftar Menu Dapur</h3>
          <div id="staffMenuList"></div>
        </div>

        <div class="card">
          <h3 style="margin-top:0;">Pesanan Masuk</h3>
          <div id="staffOrderList"></div>
        </div>
      </div>
    </section>
  </main>

  <div id="toast" class="toast hidden"></div>

  <script>
    let token = localStorage.getItem('token') || '';

    function notify(msg) {
      const el = document.getElementById('toast');
      el.textContent = msg;
      el.classList.remove('hidden');
      setTimeout(() => el.classList.add('hidden'), 3000);
    }

    function showTab(tab) {
      document.getElementById('customerView').classList.toggle('hidden', tab !== 'customer');
      document.getElementById('staffView').classList.toggle('hidden', tab !== 'staff');
      if (tab === 'staff') renderStaffState();
      else { loadPublicMenus(); loadPublicOrders(); }
    }

    function renderStaffState() {
      const loggedIn = Boolean(token);
      document.getElementById('authSection').classList.toggle('hidden', loggedIn);
      document.getElementById('dashboardSection').classList.toggle('hidden', !loggedIn);
      document.getElementById('logoutBtn').classList.toggle('hidden', !loggedIn);
      if (loggedIn) loadDashboard();
    }

    function logout() {
      token = '';
      localStorage.removeItem('token');
      renderStaffState();
      notify('Berhasil keluar.');
    }

    async function loadPublicMenus() {
      const res = await fetch('/public/menus');
      const menus = await res.json();
      const grid = document.getElementById('publicMenuGrid');
      const sel = document.getElementById('orderMenuId');
      grid.innerHTML = menus.length ? menus.map(m => `
        <div class="card" style="margin:0;">
          <span class="badge">${m.status}</span>
          <h3 style="margin:10px 0 6px;">${m.title}</h3>
          <p style="margin:0; color:#78716c; font-size:0.88rem;">Tersedia: <b>${m.target_servings}</b> porsi</p>
        </div>
      `).join('') : '<p>Belum ada menu tersedia.</p>';
      sel.innerHTML = menus.map(m => `<option value="${m.id}">${m.title} (Sisa ${m.target_servings})</option>`).join('');
    }

    async function loadPublicOrders() {
      const res = await fetch('/orders');
      const orders = await res.json();
      document.getElementById('publicOrdersList').innerHTML = orders.length ? orders.map(o => `
        <div style="padding:10px 0; border-bottom:1px solid #e7e5e4; display:flex; justify-content:space-between;">
          <div><b>${o.customer_name}</b> — ${o.menu_title || 'Menu'} (${o.servings}x)</div>
          <span class="badge">${o.status}</span>
        </div>
      `).join('') : '<p style="color:#78716c;">Belum ada pesanan.</p>';
    }

    async function submitOrder(e) {
      e.preventDefault();
      const body = {
        menu_id: Number(document.getElementById('orderMenuId').value),
        customer_name: document.getElementById('orderCustomer').value,
        servings: Number(document.getElementById('orderServings').value),
        note: document.getElementById('orderNote').value
      };
      const res = await fetch('/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await res.json();
      if (!res.ok) return notify(data.detail || 'Gagal memesan');
      notify('Pesanan berhasil dibuat!');
      e.target.reset();
      loadPublicMenus();
      loadPublicOrders();
    }

    async function loginStaff(e) {
      e.preventDefault();
      const res = await fetch('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: document.getElementById('loginEmail').value,
          password: document.getElementById('loginPass').value
        })
      });
      const data = await res.json();
      if (!res.ok) return notify(data.detail || 'Login gagal');
      token = data.access_token;
      localStorage.setItem('token', token);
      renderStaffState();
      notify('Login berhasil!');
    }

    async function loadDashboard() {
      const headers = { 'Authorization': 'Bearer ' + token };
      const [mRes, oRes] = await Promise.all([
        fetch('/menus', { headers }),
        fetch('/orders', { headers })
      ]);
      if (mRes.status === 401) return logout();
      const menus = await mRes.json();
      const orders = await oRes.json();

      document.getElementById('staffMenuList').innerHTML = menus.map(m => `
        <div style="padding:10px 0; border-bottom:1px solid #e7e5e4; display:flex; justify-content:space-between; align-items:center;">
          <div><b>${m.title}</b> — ${m.target_servings} porsi <span class="badge">${m.status}</span></div>
          <div style="display:flex; gap:6px;">
            <button class="btn btn-outline btn-sm" onclick="setMenuStatus(${m.id}, 'ready')">Ready</button>
            <button class="btn btn-outline btn-sm" onclick="deleteMenu(${m.id})">Hapus</button>
          </div>
        </div>
      `).join('');

      document.getElementById('staffOrderList').innerHTML = orders.map(o => `
        <div style="padding:10px 0; border-bottom:1px solid #e7e5e4; display:flex; justify-content:space-between; align-items:center;">
          <div><b>#${o.id} ${o.customer_name}</b> — ${o.menu_title} (${o.servings}x) <small>${o.note || ''}</small></div>
          <select style="width:auto; margin:0;" onchange="setOrderStatus(${o.id}, this.value)">
            ${['pending', 'cooking', 'ready', 'cancelled'].map(s => `<option value="${s}" ${o.status === s ? 'selected' : ''}>${s}</option>`).join('')}
          </select>
        </div>
      `).join('');
    }

    async function createMenu(e) {
      e.preventDefault();
      const res = await fetch('/menus', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify({
          title: document.getElementById('newMenuTitle').value,
          target_servings: Number(document.getElementById('newMenuServings').value)
        })
      });
      if (res.ok) {
        notify('Menu ditambahkan');
        e.target.reset();
        loadDashboard();
      }
    }

    async function setMenuStatus(id, status) {
      const res = await fetch(`/menus/${id}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify({ status })
      });
      const data = await res.json();
      if (!res.ok) return notify(data.detail || 'Gagal ubah status');
      notify('Status menu diperbarui');
      loadDashboard();
    }

    async function deleteMenu(id) {
      await fetch(`/menus/${id}`, {
        method: 'DELETE',
        headers: { 'Authorization': 'Bearer ' + token }
      });
      notify('Menu dihapus');
      loadDashboard();
    }

    async function setOrderStatus(id, status) {
      await fetch(`/orders/${id}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify({ status })
      });
      notify('Status pesanan diperbarui');
    }

    loadPublicMenus();
    loadPublicOrders();
  </script>
</body>
</html>
"""


class OrderStatusUpdate(BaseModel):
    status: Literal["pending", "cooking", "ready", "cancelled"] = Field(...)


def init_db():
    """Bikin tabel + seed. Dipanggil langsung saat modul di-import
    (lifespan nggak reliable di Vercel serverless)."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        run_seed(db)
    except Exception as e:
        db.rollback()
        print("Seed error:", e)
    finally:
        db.close()


init_db()

app = FastAPI(title=os.getenv("APP_NAME", "9576 Food API"))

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
    for candidate in (BASE_DIR / "index.html", Path.cwd() / "index.html", Path("/var/task/index.html")):
        if candidate.exists():
            return HTMLResponse(content=candidate.read_text(encoding="utf-8"))
    return HTMLResponse(content=FALLBACK_HTML)


@app.get("/daftar_menu.jpg", include_in_schema=False)
def serve_menu_poster():
    for candidate in (BASE_DIR / "daftar_menu.jpg", Path.cwd() / "daftar_menu.jpg", Path("/var/task/daftar_menu.jpg")):
        if candidate.exists():
            return FileResponse(candidate)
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
        note=(payload.note or "").strip(),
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
