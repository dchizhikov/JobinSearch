import math
import os
import statistics
from sqlalchemy import create_engine, text

STEP_DEG = 0.00025  # ~25 метров в широте

DATABASE_URL = f"postgresql://postgres.gsnsydvrqlqqjrvlhqci:{os.environ['DB_PASSWORD']}@aws-1-eu-west-1.pooler.supabase.com:5432/postgres?sslmode=require"
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

def fetch_vacancies(q: str | None, area: int = 1) -> list[dict]:
    """Возвращает вакансии из БД. Сейчас — фейки, потом — raw-слой hh и иных."""
    sql = text("""
        SELECT title, salary, employer, url, city, lat, lng
        FROM fake_vacancies
        ORDER BY id
    """)
    with engine.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return [dict(r) for r in rows]

    # --- запрос к HH ---
    # import httpx
    # r = httpx.get("https://api.hh.ru/vacancies",
    #               params={"text": q, "area": area, "per_page": 50})
    # ...


def spread_duplicates(data: list[dict]) -> None:
    """Точки с одинаковыми координатами - по спирали."""
    seen = {}
    for p in data:
        if p["lat"] is None:
            continue
        key = (round(p["lat"], 6), round(p["lng"], 6))
        n = seen.get(key, 0)
        seen[key] = n + 1
        if n == 0:
            continue
        ring = (n + 9) // 10
        angle = (n % 10) * math.radians(36)
        r = STEP_DEG * ring
        dx = r * math.cos(angle) / max(math.cos(math.radians(p["lat"])), 0.01)
        p["lat"] = round(p["lat"] + r, 6)
        p["lng"] = round(p["lng"] + dx, 6)


def map_points(q: str | None = None, area: int = 1) -> dict:
    data = fetch_vacancies(q, area)

    for p in data:
        has = p.get("lat") is not None and p.get("lng") is not None
        p["approx"] = not has
        p["lat"] = round(p["lat"], 6) if has else None
        p["lng"] = round(p["lng"], 6) if has else None

    spread_duplicates(data)

    exact = [p for p in data if not p["approx"]]
    if exact:
        center = [statistics.median(p["lng"] for p in exact),
                  statistics.median(p["lat"] for p in exact)]
    else:
        center = [37.620070, 55.753630]

    return {"points": data, "center": center}
