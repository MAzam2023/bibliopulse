import os
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BUNDLED_DB_PATH = Path(__file__).resolve().parent / "books_index.db"
DB_PATH = Path(os.environ.get("BOOKS_DB_PATH", str(BUNDLED_DB_PATH))).resolve()


def _ensure_db_file_ready() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    # On cloud hosts with a fresh persistent volume (e.g. /data/books_index.db),
    # bootstrap from the bundled pre-seeded database on first boot.
    if DB_PATH != BUNDLED_DB_PATH and not DB_PATH.exists() and BUNDLED_DB_PATH.exists():
        shutil.copy2(str(BUNDLED_DB_PATH), str(DB_PATH))


def normalize_isbn(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"[^0-9Xx]", "", str(raw)).upper()
    if len(cleaned) in (10, 13):
        return cleaned
    return ""


def normalize_text_key(text: str) -> str:
    if not text:
        return ""
    # Strip edition/parenthetical noise for better cross-source matching
    base = re.sub(r"\([^)]*\)", "", text.lower())
    base = re.split(r"[:\-–—]", base)[0]
    base = re.sub(r"[^a-z0-9]+", "", base)
    return base.strip()


def normalize_author_key(authors: str) -> str:
    first_author = (authors or "").split(",")[0].strip().lower()
    words = re.findall(r"[a-z0-9]+", first_author)
    if not words:
        return "unknown"
    if len(words) == 1:
        return words[0]
    # Use first + last name token so "Robert C. Martin" and "Robert Martin" match
    return f"{words[0]}{words[-1]}"


def compute_dedup_key(title: str, authors: str, isbn_13: str = "", isbn_10: str = "") -> str:
    i13 = normalize_isbn(isbn_13)
    if len(i13) == 13:
        return f"isbn13:{i13}"
    i10 = normalize_isbn(isbn_10)
    if len(i10) == 10:
        return f"isbn10:{i10}"
    t_key = normalize_text_key(title) or re.sub(r"[^a-z0-9]+", "", (title or "").lower())
    a_key = normalize_author_key(authors)
    return f"ta:{t_key[:60]}:{a_key[:40]}"


def get_connection() -> sqlite3.Connection:
    _ensure_db_file_ready()
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dedup_key TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                subtitle TEXT DEFAULT '',
                title_author_norm TEXT DEFAULT '',
                authors TEXT DEFAULT 'Unknown Author',
                publisher TEXT DEFAULT '',
                published_date TEXT DEFAULT '',
                isbn_13 TEXT DEFAULT '',
                isbn_10 TEXT DEFAULT '',
                isbn_clean TEXT DEFAULT '',
                price_amount REAL,
                price_currency TEXT DEFAULT '',
                price_display TEXT DEFAULT '',
                description TEXT DEFAULT '',
                categories TEXT DEFAULT '',
                page_count INTEGER,
                language TEXT DEFAULT '',
                thumbnail_url TEXT DEFAULT '',
                source_url TEXT DEFAULT '',
                buy_url TEXT DEFAULT '',
                sources TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_books_title_author_norm ON books(title_author_norm);
            CREATE INDEX IF NOT EXISTS idx_books_isbn13 ON books(isbn_13);
            CREATE INDEX IF NOT EXISTS idx_books_isbn10 ON books(isbn_10);
            CREATE INDEX IF NOT EXISTS idx_books_price ON books(price_amount);
            CREATE INDEX IF NOT EXISTS idx_books_publisher ON books(publisher);

            CREATE VIRTUAL TABLE IF NOT EXISTS books_fts USING fts5(
                title,
                subtitle,
                authors,
                publisher,
                isbn_clean,
                price_display,
                categories,
                description,
                content='books',
                content_rowid='id',
                tokenize='unicode61 remove_diacritics 2'
            );

            CREATE TRIGGER IF NOT EXISTS books_ai AFTER INSERT ON books BEGIN
                INSERT INTO books_fts(rowid, title, subtitle, authors, publisher, isbn_clean, price_display, categories, description)
                VALUES (new.id, new.title, new.subtitle, new.authors, new.publisher, new.isbn_clean, new.price_display, new.categories, new.description);
            END;

            CREATE TRIGGER IF NOT EXISTS books_ad AFTER DELETE ON books BEGIN
                INSERT INTO books_fts(books_fts, rowid, title, subtitle, authors, publisher, isbn_clean, price_display, categories, description)
                VALUES ('delete', old.id, old.title, old.subtitle, old.authors, old.publisher, old.isbn_clean, old.price_display, old.categories, old.description);
            END;

            CREATE TRIGGER IF NOT EXISTS books_au AFTER UPDATE ON books BEGIN
                INSERT INTO books_fts(books_fts, rowid, title, subtitle, authors, publisher, isbn_clean, price_display, categories, description)
                VALUES ('delete', old.id, old.title, old.subtitle, old.authors, old.publisher, old.isbn_clean, old.price_display, old.categories, old.description);
                INSERT INTO books_fts(rowid, title, subtitle, authors, publisher, isbn_clean, price_display, categories, description)
                VALUES (new.id, new.title, new.subtitle, new.authors, new.publisher, new.isbn_clean, new.price_display, new.categories, new.description);
            END;

            CREATE TABLE IF NOT EXISTS crawl_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                sources_used TEXT NOT NULL,
                fetched_count INTEGER DEFAULT 0,
                inserted_count INTEGER DEFAULT 0,
                updated_count INTEGER DEFAULT 0,
                duration_ms INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """
        )


def _merge_sources(existing: str, incoming: str) -> str:
    items = []
    for part in f"{existing},{incoming}".split(","):
        p = part.strip()
        if p and p not in items:
            items.append(p)
    return ", ".join(items)


def _pick_better_str(existing: str, incoming: str, prefer_longer: bool = False) -> str:
    ex = (existing or "").strip()
    inc = (incoming or "").strip()
    if not ex or ex.lower() in ("unknown", "unknown author", "n/a"):
        return inc or ex
    if not inc or inc.lower() in ("unknown", "unknown author", "n/a"):
        return ex
    if prefer_longer and len(inc) > len(ex):
        return inc
    return ex


def upsert_books(records: List[Dict[str, Any]]) -> Tuple[int, int]:
    """
    Insert or enrich book records in SQLite, merging across sources by ISBN or normalized title+author.
    Returns (inserted_count, updated_count).
    """
    if not records:
        return 0, 0

    now = datetime.now(timezone.utc).isoformat()
    inserted = 0
    updated = 0

    with get_connection() as conn:
        for rec in records:
            title = (rec.get("title") or "").strip()
            if not title:
                continue

            subtitle = (rec.get("subtitle") or "").strip()
            authors = (rec.get("authors") or "Unknown Author").strip() or "Unknown Author"
            publisher = (rec.get("publisher") or "").strip()
            published_date = str(rec.get("published_date") or "").strip()
            isbn_13 = normalize_isbn(rec.get("isbn_13") or "")
            isbn_10 = normalize_isbn(rec.get("isbn_10") or "")
            if len(isbn_13) != 13:
                isbn_13 = ""
            if len(isbn_10) != 10:
                isbn_10 = ""

            isbn_clean = " ".join(x for x in [isbn_13, isbn_10] if x)
            a_norm = normalize_author_key(authors)
            ta_norm = f"{normalize_text_key(title)}::{a_norm}"
            dedup_key = compute_dedup_key(title, authors, isbn_13, isbn_10)

            price_amount = rec.get("price_amount")
            if price_amount is not None:
                try:
                    price_amount = round(float(price_amount), 2)
                except (ValueError, TypeError):
                    price_amount = None

            price_currency = (rec.get("price_currency") or "").strip().upper()
            price_display = (rec.get("price_display") or "").strip()
            if price_amount is not None and not price_display:
                if price_amount == 0:
                    price_display = "Free"
                elif price_currency in ("USD", ""):
                    price_display = f"${price_amount:.2f}"
                else:
                    price_display = f"{price_currency} {price_amount:.2f}"

            description = (rec.get("description") or "").strip()
            categories = (rec.get("categories") or "").strip()
            page_count = rec.get("page_count")
            try:
                page_count = int(page_count) if page_count else None
            except (ValueError, TypeError):
                page_count = None

            language = (rec.get("language") or "").strip()
            thumbnail_url = (rec.get("thumbnail_url") or "").strip()
            source_url = (rec.get("source_url") or "").strip()
            buy_url = (rec.get("buy_url") or "").strip()
            source_name = (rec.get("source") or "Web").strip()

            # Look for existing match by dedup_key, ISBN, or normalized title+author
            existing_row = None
            if isbn_13:
                existing_row = conn.execute(
                    "SELECT * FROM books WHERE isbn_13 = ? LIMIT 1", (isbn_13,)
                ).fetchone()
            if not existing_row and isbn_10:
                existing_row = conn.execute(
                    "SELECT * FROM books WHERE isbn_10 = ? LIMIT 1", (isbn_10,)
                ).fetchone()
            if not existing_row:
                existing_row = conn.execute(
                    "SELECT * FROM books WHERE dedup_key = ? LIMIT 1", (dedup_key,)
                ).fetchone()
            if not existing_row and len(normalize_text_key(title)) >= 3 and a_norm != "unknown":
                existing_row = conn.execute(
                    "SELECT * FROM books WHERE title_author_norm = ? LIMIT 1", (ta_norm,)
                ).fetchone()

            if existing_row:
                ex = dict(existing_row)
                merged_isbn13 = ex["isbn_13"] or isbn_13
                merged_isbn10 = ex["isbn_10"] or isbn_10
                merged_isbn_clean = " ".join(x for x in [merged_isbn13, merged_isbn10] if x)

                # Prefer local PKR retail pricing when merging Pakistani store items, or fill missing price
                merged_price_amt = ex["price_amount"]
                merged_price_curr = ex["price_currency"]
                merged_price_disp = ex["price_display"]
                merged_buy_url = _pick_better_str(ex["buy_url"], buy_url)
                if price_currency == "PKR" and price_amount and price_amount > 0:
                    if merged_price_curr != "PKR" or not merged_price_amt:
                        merged_price_amt = price_amount
                        merged_price_curr = "PKR"
                        merged_price_disp = price_display
                        if buy_url:
                            merged_buy_url = buy_url
                elif merged_price_amt is None and price_amount is not None:
                    merged_price_amt = price_amount
                    merged_price_curr = price_currency
                    merged_price_disp = price_display
                elif merged_price_amt == 0 and price_amount is not None and price_amount > 0:
                    merged_price_amt = price_amount
                    merged_price_curr = price_currency
                    merged_price_disp = price_display
                elif not merged_price_disp and price_display:
                    merged_price_disp = price_display

                # Upgrade dedup_key if we newly acquired an ISBN-13
                new_dedup_key = ex["dedup_key"]
                if merged_isbn13 and not new_dedup_key.startswith("isbn13:"):
                    candidate_key = f"isbn13:{merged_isbn13}"
                    clash = conn.execute(
                        "SELECT id FROM books WHERE dedup_key = ? AND id != ?",
                        (candidate_key, ex["id"]),
                    ).fetchone()
                    if not clash:
                        new_dedup_key = candidate_key

                conn.execute(
                    """
                    UPDATE books SET
                        dedup_key = ?,
                        title = ?,
                        subtitle = ?,
                        title_author_norm = ?,
                        authors = ?,
                        publisher = ?,
                        published_date = ?,
                        isbn_13 = ?,
                        isbn_10 = ?,
                        isbn_clean = ?,
                        price_amount = ?,
                        price_currency = ?,
                        price_display = ?,
                        description = ?,
                        categories = ?,
                        page_count = ?,
                        language = ?,
                        thumbnail_url = ?,
                        source_url = ?,
                        buy_url = ?,
                        sources = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        new_dedup_key,
                        _pick_better_str(ex["title"], title),
                        _pick_better_str(ex["subtitle"], subtitle, prefer_longer=True),
                        ex["title_author_norm"] or ta_norm,
                        _pick_better_str(ex["authors"], authors),
                        _pick_better_str(ex["publisher"], publisher),
                        _pick_better_str(ex["published_date"], published_date),
                        merged_isbn13,
                        merged_isbn10,
                        merged_isbn_clean,
                        merged_price_amt,
                        merged_price_curr,
                        merged_price_disp,
                        _pick_better_str(ex["description"], description, prefer_longer=True),
                        _pick_better_str(ex["categories"], categories, prefer_longer=True),
                        ex["page_count"] or page_count,
                        _pick_better_str(ex["language"], language),
                        _pick_better_str(ex["thumbnail_url"], thumbnail_url),
                        _pick_better_str(ex["source_url"], source_url),
                        merged_buy_url,
                        _merge_sources(ex["sources"], source_name),
                        now,
                        ex["id"],
                    ),
                )
                updated += 1
            else:
                conn.execute(
                    """
                    INSERT INTO books (
                        dedup_key, title, subtitle, title_author_norm, authors, publisher,
                        published_date, isbn_13, isbn_10, isbn_clean,
                        price_amount, price_currency, price_display,
                        description, categories, page_count, language,
                        thumbnail_url, source_url, buy_url, sources,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        dedup_key,
                        title,
                        subtitle,
                        ta_norm,
                        authors,
                        publisher,
                        published_date,
                        isbn_13,
                        isbn_10,
                        isbn_clean,
                        price_amount,
                        price_currency,
                        price_display,
                        description,
                        categories,
                        page_count,
                        language,
                        thumbnail_url,
                        source_url,
                        buy_url,
                        source_name,
                        now,
                        now,
                    ),
                )
                inserted += 1

    return inserted, updated


def _build_fts_query(raw_query: str, field: str = "all") -> Optional[str]:
    cleaned = raw_query.strip()
    if not cleaned:
        return None

    # Check if user typed an ISBN with hyphens
    isbn_candidate = re.sub(r"[\s\-]", "", cleaned)
    if re.fullmatch(r"[0-9]{9}[0-9Xx]|[0-9]{13}", isbn_candidate):
        tokens = [isbn_candidate.upper()]
    else:
        tokens = re.findall(r"[A-Za-z0-9$£€]+", cleaned)

    if not tokens:
        return None

    column_map = {
        "title": "title",
        "author": "authors",
        "publisher": "publisher",
        "isbn": "isbn_clean",
        "price": "price_display",
    }
    col_prefix = f"{column_map[field]}:" if field in column_map else ""

    parts = []
    for tok in tokens:
        safe_tok = tok.replace('"', "")
        if not safe_tok:
            continue
        parts.append(f'{col_prefix}"{safe_tok}"*')

    return " AND ".join(parts) if parts else None


def search_books(
    q: str = "",
    field: str = "all",
    title: str = "",
    author: str = "",
    publisher: str = "",
    isbn: str = "",
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    currency: str = "",
    origin: str = "",
    has_price: bool = False,
    has_isbn: bool = False,
    source: str = "",
    sort_by: str = "relevance",
    limit: int = 40,
    offset: int = 0,
) -> Dict[str, Any]:
    where_clauses: List[str] = []
    params: List[Any] = []
    fts_expr = _build_fts_query(q, field=field) if q.strip() else None

    if fts_expr:
        where_clauses.append("b.id IN (SELECT rowid FROM books_fts WHERE books_fts MATCH ?)")
        params.append(fts_expr)

    if title.strip():
        where_clauses.append("(b.title LIKE ? OR b.subtitle LIKE ?)")
        params.extend([f"%{title.strip()}%", f"%{title.strip()}%"])

    if author.strip():
        where_clauses.append("b.authors LIKE ?")
        params.append(f"%{author.strip()}%")

    if publisher.strip():
        where_clauses.append("b.publisher LIKE ?")
        params.append(f"%{publisher.strip()}%")

    if isbn.strip():
        clean_i = re.sub(r"[^0-9Xx]", "", isbn.strip()).upper()
        if clean_i:
            where_clauses.append("(b.isbn_13 LIKE ? OR b.isbn_10 LIKE ? OR b.isbn_clean LIKE ?)")
            params.extend([f"%{clean_i}%", f"%{clean_i}%", f"%{clean_i}%"])

    if min_price is not None:
        where_clauses.append("b.price_amount IS NOT NULL AND b.price_amount >= ?")
        params.append(min_price)

    if max_price is not None:
        where_clauses.append("b.price_amount IS NOT NULL AND b.price_amount <= ?")
        params.append(max_price)

    if has_price:
        where_clauses.append("b.price_amount IS NOT NULL")

    if has_isbn:
        where_clauses.append("(b.isbn_13 != '' OR b.isbn_10 != '')")

    if currency.strip():
        where_clauses.append("b.price_currency = ?")
        params.append(currency.strip().upper())

    # Pakistani sources always embed their domain in parentheses e.g. "Liberty Books (libertybooks.com)"
    pk_condition = "(b.sources LIKE '%(%)%' OR b.price_currency = 'PKR')"
    if origin == "pakistan":
        where_clauses.append(pk_condition)
    elif origin == "global":
        where_clauses.append(f"NOT {pk_condition}")

    if source.strip():
        where_clauses.append("b.sources LIKE ?")
        params.append(f"%{source.strip()}%")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    order_map = {
        "price_asc": "CASE WHEN b.price_amount IS NULL THEN 1 ELSE 0 END, b.price_amount ASC, b.title ASC",
        "price_desc": "CASE WHEN b.price_amount IS NULL THEN 1 ELSE 0 END, b.price_amount DESC, b.title ASC",
        "newest": "b.updated_at DESC, b.id DESC",
        "title_asc": "b.title ASC",
    }

    with get_connection() as conn:
        total_row = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM books b {where_sql}",
            params,
        ).fetchone()
        total = total_row["cnt"] if total_row else 0

        if fts_expr and sort_by == "relevance":
            sql = f"""
                SELECT b.*, bm25(books_fts, 10.0, 4.0, 8.0, 6.0, 12.0, 3.0, 2.0, 1.0) AS rank_score
                FROM books_fts
                JOIN books b ON b.id = books_fts.rowid
                WHERE books_fts MATCH ?
                {('AND ' + ' AND '.join(where_clauses[1:])) if len(where_clauses) > 1 else ''}
                ORDER BY rank_score ASC, (b.price_amount IS NOT NULL) DESC, (b.isbn_13 != '') DESC
                LIMIT ? OFFSET ?
            """
            query_params = [fts_expr] + params[1:] + [limit, offset]
        else:
            order_sql = order_map.get(
                sort_by,
                "(b.price_amount IS NOT NULL AND b.publisher != '' AND b.isbn_13 != '') DESC, b.updated_at DESC",
            )
            sql = f"""
                SELECT b.*
                FROM books b
                {where_sql}
                ORDER BY {order_sql}
                LIMIT ? OFFSET ?
            """
            query_params = params + [limit, offset]

        rows = conn.execute(sql, query_params).fetchall()
        items = [dict(r) for r in rows]

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }


def log_crawl(
    query: str,
    sources_used: List[str],
    fetched_count: int,
    inserted_count: int,
    updated_count: int,
    duration_ms: int,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO crawl_logs (query, sources_used, fetched_count, inserted_count, updated_count, duration_ms, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (query, ", ".join(sources_used), fetched_count, inserted_count, updated_count, duration_ms, now),
        )


def get_stats() -> Dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_books,
                SUM(CASE WHEN price_amount IS NOT NULL THEN 1 ELSE 0 END) AS with_price,
                SUM(CASE WHEN price_currency = 'PKR' THEN 1 ELSE 0 END) AS with_pkr_price,
                SUM(CASE WHEN sources LIKE '%(%' OR price_currency = 'PKR' THEN 1 ELSE 0 END) AS pakistani_books,
                SUM(CASE WHEN isbn_13 != '' OR isbn_10 != '' THEN 1 ELSE 0 END) AS with_isbn,
                SUM(CASE WHEN publisher != '' THEN 1 ELSE 0 END) AS with_publisher,
                COUNT(DISTINCT CASE WHEN publisher != '' THEN publisher END) AS unique_publishers,
                ROUND(AVG(CASE WHEN price_amount > 0 AND price_currency = 'USD' THEN price_amount END), 2) AS avg_usd_price,
                ROUND(AVG(CASE WHEN price_amount > 0 AND price_currency = 'PKR' THEN price_amount END), 0) AS avg_pkr_price
            FROM books
            """
        ).fetchone()
        recent_crawls = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM crawl_logs ORDER BY id DESC LIMIT 8"
            ).fetchall()
        ]
        top_publishers = [
            dict(r)
            for r in conn.execute(
                """
                SELECT publisher, COUNT(*) AS count
                FROM books
                WHERE publisher != ''
                GROUP BY publisher
                ORDER BY count DESC
                LIMIT 8
                """
            ).fetchall()
        ]

    stats = dict(row) if row else {}
    return {
        "total_books": stats.get("total_books") or 0,
        "with_price": stats.get("with_price") or 0,
        "with_pkr_price": stats.get("with_pkr_price") or 0,
        "pakistani_books": stats.get("pakistani_books") or 0,
        "with_isbn": stats.get("with_isbn") or 0,
        "with_publisher": stats.get("with_publisher") or 0,
        "unique_publishers": stats.get("unique_publishers") or 0,
        "avg_usd_price": stats.get("avg_usd_price"),
        "avg_pkr_price": stats.get("avg_pkr_price"),
        "recent_crawls": recent_crawls,
        "top_publishers": top_publishers,
    }
