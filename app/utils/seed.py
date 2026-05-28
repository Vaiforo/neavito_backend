from __future__ import annotations

from app.core.database import SessionLocal
from app.models.category import Category


DEFAULT_CATEGORIES = [
    'Электроника',
    'Одежда',
    'Обувь',
    'Для дома',
    'Хобби и отдых',
    'Транспорт',
    'Недвижимость',
    'Услуги',
    'Детские товары',
    'Животные',
]


def slugify(value: str) -> str:
    return (
        value.lower()
        .replace(' ', '-')
        .replace('/', '-')
        .replace('ё', 'е')
    )


def seed_default_categories() -> None:
    db = SessionLocal()
    try:
        exists = db.query(Category).first()
        if exists:
            return
        for name in DEFAULT_CATEGORIES:
            db.add(Category(name=name, slug=slugify(name)))
        db.commit()
    finally:
        db.close()
