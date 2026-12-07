import json
from pathlib import Path

from database import get_connection, get_stats, init_db
from pk_collectors import PAKISTANI_SITES_REGISTRY

OUT_DIR = Path(__file__).resolve().parent.parent / "frontend" / "public" / "static-data"


def export_catalog() -> None:
    init_db()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                id, title, subtitle, authors, publisher, published_date,
                isbn_13, isbn_10, isbn_clean,
                price_amount, price_currency, price_display,
                SUBSTR(description, 1, 360) AS description,
                categories, page_count, language,
                thumbnail_url, source_url, buy_url, sources, updated_at
            FROM books
            ORDER BY (price_currency = 'PKR') DESC, (price_amount IS NOT NULL) DESC, (isbn_13 != '') DESC, id DESC
            """
        ).fetchall()
        books = [dict(r) for r in rows]

        pk_sites = []
        for site in PAKISTANI_SITES_REGISTRY:
            cnt_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM books WHERE sources LIKE ?",
                (f"%{site['domain']}%",),
            ).fetchone()
            s_copy = dict(site)
            s_copy["indexed_count"] = cnt_row["cnt"] if cnt_row else 0
            pk_sites.append(s_copy)

    payload = {
        "stats": get_stats(),
        "pk_sites": {
            "total_sites": len(pk_sites),
            "user_requested_count": sum(1 for s in pk_sites if s["origin_group"] == "user_requested"),
            "discovered_pk_count": sum(1 for s in pk_sites if s["origin_group"] == "discovered_pk"),
            "sites": pk_sites,
        },
        "books": books,
    }

    out_file = OUT_DIR / "catalog.json"
    out_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    size_kb = round(out_file.stat().st_size / 1024, 1)
    print(f"Exported {len(books)} books and {len(pk_sites)} Pakistani sites to {out_file} ({size_kb} KB)")


if __name__ == "__main__":
    export_catalog()
