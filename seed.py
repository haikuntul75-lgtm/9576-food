from sqlalchemy.orm import Session
from auth import hash_password
from models import KitchenMenu, MenuItem, User


DEMO_USERS = [
    ("staff@9576food.com", "Staf 9576 Food", "Rahasia123!"),
]

TRENDING_MENUS = [
    {
        "title": "Rice Bowl Ayam Sambal Matah",
        "target_servings": 20,
        "status": "active",
        "items": [
            ("Nasi putih", 20, "porsi"),
            ("Ayam crispy", 20, "porsi"),
            ("Sambal matah", 20, "porsi"),
        ],
    },
    {
        "title": "Mie Chili Oil Pedas",
        "target_servings": 25,
        "status": "active",
        "items": [
            ("Mie", 25, "porsi"),
            ("Chili oil", 25, "sdm"),
            ("Topping ayam & pangsit", 25, "porsi"),
        ],
    },
    {
        "title": "Croffle Karamel & Es Krim",
        "target_servings": 15,
        "status": "active",
        "items": [
            ("Adonan croffle", 15, "pcs"),
            ("Saus karamel", 15, "porsi"),
            ("Es krim vanilla", 15, "scoop"),
        ],
    },
    {
        "title": "Matcha Latte Creamy",
        "target_servings": 30,
        "status": "active",
        "items": [
            ("Bubuk matcha", 90, "gram"),
            ("Susu cair", 6000, "ml"),
            ("Es batu", 30, "gelas"),
        ],
    },
    {
        "title": "Kopi Susu Gula Aren",
        "target_servings": 30,
        "status": "active",
        "items": [
            ("Kopi espresso", 30, "shot"),
            ("Gula aren cair", 600, "ml"),
            ("Susu segar", 4500, "ml"),
        ],
    },
    {
        "title": "Smash Burger Cheese Melt",
        "target_servings": 15,
        "status": "active",
        "items": [
            ("Patty daging", 30, "lembar"),
            ("Keju slice", 30, "lembar"),
            ("Bun & saus", 15, "set"),
        ],
    },
    {
        "title": "Tteokbokki Mozzarella",
        "target_servings": 12,
        "status": "active",
        "items": [
            ("Tteok", 1800, "gram"),
            ("Saus pedas manis", 12, "porsi"),
            ("Mozzarella", 360, "gram"),
        ],
    },
    {
        "title": "Salted Caramel Latte",
        "target_servings": 20,
        "status": "active",
        "items": [
            ("Kopi espresso", 20, "shot"),
            ("Sirup salted caramel", 400, "ml"),
            ("Susu", 3000, "ml"),
        ],
    },
    {
        "title": "Chicken Katsu Curry Rice",
        "target_servings": 18,
        "status": "active",
        "items": [
            ("Chicken katsu", 18, "potong"),
            ("Saus kari", 18, "porsi"),
            ("Nasi hangat", 18, "porsi"),
        ],
    },
    {
        "title": "Es Kopi Pandan Latte",
        "target_servings": 20,
        "status": "draft",
        "items": [
            ("Ekstrak pandan", 100, "ml"),
            ("Kopi & susu", 20, "gelas"),
            ("Gula merah & kelapa", 20, "porsi"),
        ],
    },
]


def run_seed(db: Session) -> None:
    users_by_email: dict[str, User] = {}

    for email, full_name, raw_password in DEMO_USERS:
        normalized_email = email.lower()
        user = db.query(User).filter(User.email == normalized_email).first()
        if user is None:
            user = User(
                email=normalized_email,
                full_name=full_name,
                password_hash=hash_password(raw_password),
            )
            db.add(user)
            db.flush()
        users_by_email[normalized_email] = user

    primary_staff = users_by_email["staff@9576food.com"]
    existing_titles = {
        m.title for m in db.query(KitchenMenu).filter(KitchenMenu.owner_id == primary_staff.id).all()
    }

    for entry in TRENDING_MENUS:
        if entry["title"] in existing_titles:
            continue
        menu = KitchenMenu(
            owner_id=primary_staff.id,
            title=entry["title"],
            target_servings=entry["target_servings"],
            status=entry["status"],
        )
        db.add(menu)
        db.flush()

        for name, qty, unit in entry["items"]:
            db.add(
                MenuItem(
                    menu_id=menu.id,
                    name=name,
                    quantity=qty,
                    unit=unit,
                    is_prepared=False,
                )
            )

    db.commit()