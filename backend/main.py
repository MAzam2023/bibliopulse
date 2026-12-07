import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Deque, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from collectors import collect_books_from_web
from database import DB_PATH, get_connection, get_stats, init_db, log_crawl, search_books, upsert_books
from pk_collectors import PAKISTANI_SITES_REGISTRY

# Cloud production configuration via environment variables
ADMIN_CRAWL_KEY = os.environ.get("ADMIN_CRAWL_KEY", "").strip()
CRAWL_RATE_LIMIT_PER_MIN = int(os.environ.get("CRAWL_RATE_LIMIT_PER_MIN", "6"))
PUBLIC_AUTO_COLLECT_ENABLED = os.environ.get("PUBLIC_AUTO_COLLECT", "true").lower() in ("1", "true", "yes")
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",")
    if o.strip()
]

FRONTEND_DIST = Path(
    os.environ.get(
        "FRONTEND_DIST_DIR",
        str(Path(__file__).resolve().parent.parent / "frontend" / "dist"),
    )
).resolve()

# Per-IP sliding window tracker for outbound web crawls
_ip_crawl_timestamps: Dict[str, Deque[float]] = defaultdict(deque)


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _check_crawl_permission(
    request: Request,
    x_admin_key: Optional[str] = None,
    require_admin_if_configured: bool = False,
    raise_on_limit: bool = True,
) -> bool:
    """
    Enforces optional ADMIN_CRAWL_KEY and per-IP sliding-window crawl rate limits
    so public internet visitors cannot abuse live bookstore crawling.
    """
    is_valid_admin = bool(ADMIN_CRAWL_KEY and x_admin_key and x_admin_key.strip() == ADMIN_CRAWL_KEY)
    if is_valid_admin:
        return True

    if require_admin_if_configured and ADMIN_CRAWL_KEY:
        if raise_on_limit:
            raise HTTPException(
                status_code=401,
                detail="Admin Crawl PIN required for manual web collection on this public instance.",
            )
        return False

    now = time.monotonic()
    ip = _get_client_ip(request)
    window = _ip_crawl_timestamps[ip]
    while window and (now - window[0]) > 60.0:
        window.popleft()

    if len(window) >= CRAWL_RATE_LIMIT_PER_MIN:
        if raise_on_limit:
            raise HTTPException(
                status_code=429,
                detail=f"Live web crawl rate limit reached ({CRAWL_RATE_LIMIT_PER_MIN}/min). Local database search remains unlimited—please try live crawl again in a minute.",
            )
        return False

    window.append(now)
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="BiblioPulse — Pakistani & Global Book Search Engine API",
    version="2.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CollectRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Search keyword, ISBN, author, publisher, or bookstore URL")
    sources: Optional[List[str]] = Field(
        default=None,
        description="Global sources: open_library, apple_books, crossref, google_books",
    )
    pk_site_ids: Optional[List[str]] = Field(
        default=None,
        description="Optional subset of Pakistani bookstore IDs (defaults to all 24 Pakistani sites)",
    )
    include_pakistan: bool = Field(default=True)
    include_global: bool = Field(default=True)
    max_per_source: int = Field(default=22, ge=5, le=40)


class BatchCollectRequest(BaseModel):
    queries: List[str] = Field(..., min_length=1, max_length=10)
    sources: Optional[List[str]] = None
    pk_site_ids: Optional[List[str]] = None
    include_pakistan: bool = True
    include_global: bool = True
    max_per_source: int = Field(default=18, ge=5, le=35)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "db_path": str(DB_PATH),
        "frontend_bundled": (FRONTEND_DIST / "index.html").exists(),
    }


@app.get("/api/config")
def api_public_config():
    return {
        "admin_key_required": bool(ADMIN_CRAWL_KEY),
        "crawl_rate_limit_per_min": CRAWL_RATE_LIMIT_PER_MIN,
        "public_auto_collect": PUBLIC_AUTO_COLLECT_ENABLED,
    }


@app.get("/api/stats")
def api_stats():
    return get_stats()


@app.get("/api/pk-sites")
def api_pk_sites():
    """Return the full registry of 24 Pakistani bookstores & publishers with indexed book counts."""
    with get_connection() as conn:
        enriched_sites = []
        for site in PAKISTANI_SITES_REGISTRY:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM books WHERE sources LIKE ?",
                (f"%{site['domain']}%",),
            ).fetchone()
            item = dict(site)
            item["indexed_count"] = row["cnt"] if row else 0
            enriched_sites.append(item)
    return {
        "total_sites": len(enriched_sites),
        "user_requested_count": sum(1 for s in enriched_sites if s["origin_group"] == "user_requested"),
        "discovered_pk_count": sum(1 for s in enriched_sites if s["origin_group"] == "discovered_pk"),
        "sites": enriched_sites,
    }


@app.get("/api/search")
async def api_search(
    request: Request,
    q: str = Query(default="", description="Full-text query across title, author, publisher, price, ISBN"),
    field: str = Query(default="all", pattern="^(all|title|author|publisher|isbn|price)$"),
    title: str = Query(default=""),
    author: str = Query(default=""),
    publisher: str = Query(default=""),
    isbn: str = Query(default=""),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    currency: str = Query(default="", pattern="^(|PKR|USD)$"),
    origin: str = Query(default="", pattern="^(|pakistan|global)$"),
    has_price: bool = Query(default=False),
    has_isbn: bool = Query(default=False),
    source: str = Query(default=""),
    pk_sites: str = Query(default="", description="Comma-separated Pakistani site IDs for targeted live crawl"),
    sort_by: str = Query(default="relevance", pattern="^(relevance|price_asc|price_desc|newest|title_asc)$"),
    limit: int = Query(default=48, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auto_collect: bool = Query(default=True),
    force_live: bool = Query(default=False),
    x_admin_key: Optional[str] = Header(default=None),
):
    effective_web_query = q.strip()
    if not effective_web_query:
        parts = [x.strip() for x in [isbn, title, author, publisher] if x.strip()]
        effective_web_query = " ".join(parts).strip()

    local_result = search_books(
        q=q,
        field=field,
        title=title,
        author=author,
        publisher=publisher,
        isbn=isbn,
        min_price=min_price,
        max_price=max_price,
        currency=currency,
        origin=origin,
        has_price=has_price,
        has_isbn=has_isbn,
        source=source,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )

    crawl_summary = None
    wants_auto = auto_collect and PUBLIC_AUTO_COLLECT_ENABLED and offset == 0 and local_result["total"] < 6
    should_crawl = bool(effective_web_query) and (force_live or wants_auto)

    if should_crawl:
        # For explicit "Crawl Live Now", surface 429/401 clearly; for passive auto_collect, silently fall back to local DB if rate-limited
        allowed = _check_crawl_permission(
            request,
            x_admin_key=x_admin_key,
            require_admin_if_configured=False,
            raise_on_limit=force_live,
        )
        if allowed:
            pk_site_list = [s.strip() for s in pk_sites.split(",") if s.strip()] or None
            inc_pk = origin != "global"
            inc_global = origin != "pakistan"

            records, used_sources, elapsed_ms = await collect_books_from_web(
                query=effective_web_query,
                pk_site_ids=pk_site_list,
                include_pakistan=inc_pk,
                include_global=inc_global,
                max_per_source=20,
            )
            inserted, updated = upsert_books(records)
            log_crawl(
                query=effective_web_query,
                sources_used=used_sources[:12],
                fetched_count=len(records),
                inserted_count=inserted,
                updated_count=updated,
                duration_ms=elapsed_ms,
            )
            crawl_summary = {
                "triggered": True,
                "query": effective_web_query,
                "fetched_count": len(records),
                "inserted_count": inserted,
                "updated_count": updated,
                "duration_ms": elapsed_ms,
                "sources_used": used_sources,
            }
            local_result = search_books(
                q=q,
                field=field,
                title=title,
                author=author,
                publisher=publisher,
                isbn=isbn,
                min_price=min_price,
                max_price=max_price,
                currency=currency,
                origin=origin,
                has_price=has_price,
                has_isbn=has_isbn,
                source=source,
                sort_by=sort_by,
                limit=limit,
                offset=offset,
            )

    local_result["crawl"] = crawl_summary
    return local_result


@app.post("/api/collect")
async def api_collect(
    req: CollectRequest,
    request: Request,
    x_admin_key: Optional[str] = Header(default=None),
):
    _check_crawl_permission(
        request,
        x_admin_key=x_admin_key,
        require_admin_if_configured=True,
        raise_on_limit=True,
    )
    records, used_sources, elapsed_ms = await collect_books_from_web(
        query=req.query,
        sources=req.sources,
        pk_site_ids=req.pk_site_ids,
        include_pakistan=req.include_pakistan,
        include_global=req.include_global,
        max_per_source=req.max_per_source,
    )
    inserted, updated = upsert_books(records)
    log_crawl(
        query=req.query,
        sources_used=used_sources[:12],
        fetched_count=len(records),
        inserted_count=inserted,
        updated_count=updated,
        duration_ms=elapsed_ms,
    )
    return {
        "query": req.query,
        "sources_used": used_sources,
        "fetched_count": len(records),
        "inserted_count": inserted,
        "updated_count": updated,
        "duration_ms": elapsed_ms,
    }


@app.post("/api/collect/batch")
async def api_collect_batch(
    req: BatchCollectRequest,
    request: Request,
    x_admin_key: Optional[str] = Header(default=None),
):
    _check_crawl_permission(
        request,
        x_admin_key=x_admin_key,
        require_admin_if_configured=True,
        raise_on_limit=True,
    )
    total_fetched = 0
    total_inserted = 0
    total_updated = 0
    details = []
    for topic in req.queries:
        t = topic.strip()
        if not t:
            continue
        records, used_sources, elapsed_ms = await collect_books_from_web(
            query=t,
            sources=req.sources,
            pk_site_ids=req.pk_site_ids,
            include_pakistan=req.include_pakistan,
            include_global=req.include_global,
            max_per_source=req.max_per_source,
        )
        inserted, updated = upsert_books(records)
        log_crawl(
            query=t,
            sources_used=used_sources[:12],
            fetched_count=len(records),
            inserted_count=inserted,
            updated_count=updated,
            duration_ms=elapsed_ms,
        )
        total_fetched += len(records)
        total_inserted += inserted
        total_updated += updated
        details.append(
            {
                "query": t,
                "fetched_count": len(records),
                "inserted_count": inserted,
                "updated_count": updated,
                "duration_ms": elapsed_ms,
                "sources_count": len(used_sources),
            }
        )
    return {
        "topics_processed": len(details),
        "total_fetched": total_fetched,
        "total_inserted": total_inserted,
        "total_updated": total_updated,
        "details": details,
    }


@app.get("/api/books/{book_id}")
def api_get_book(book_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Book not found")
        return dict(row)


# --- Production Single-Port Frontend SPA Serving ---
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_react_spa(full_path: str):
    if full_path.startswith("api/") or full_path in ("docs", "redoc", "openapi.json"):
        raise HTTPException(status_code=404, detail="Not found")
    index_file = FRONTEND_DIST / "index.html"
    if not index_file.is_file():
        return {
            "service": "BiblioPulse API",
            "message": "Frontend build not found in frontend/dist. Run 'npm run build' in frontend/ for unified single-port mode.",
        }
    candidate = (FRONTEND_DIST / full_path).resolve()
    if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST)):
        return FileResponse(str(candidate))
    return FileResponse(str(index_file))
