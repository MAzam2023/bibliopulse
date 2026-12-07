import asyncio
import json
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from pk_collectors import PAKISTANI_SITES_REGISTRY, collect_from_pakistani_sites

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

CURRENCY_SYMBOLS = {
    "USD": "$",
    "GBP": "£",
    "EUR": "€",
    "CAD": "CA$",
    "AUD": "A$",
    "INR": "₹",
    "PKR": "PKR ",
}


def format_price(amount: Optional[float], currency: str = "USD") -> str:
    if amount is None:
        return ""
    if amount == 0:
        return "Free"
    curr = (currency or "USD").upper()
    sym = CURRENCY_SYMBOLS.get(curr, f"{curr} ")
    return f"{sym}{amount:.2f}"


def parse_price_string(raw: str) -> Tuple[Optional[float], str, str]:
    if not raw:
        return None, "", ""
    text = raw.strip()
    if text.lower() in ("free", "$0.00", "0.00"):
        return 0.0, "USD", "Free"

    currency = "USD"
    if "£" in text or "GBP" in text.upper():
        currency = "GBP"
    elif "€" in text or "EUR" in text.upper():
        currency = "EUR"
    elif "₹" in text or "INR" in text.upper():
        currency = "INR"
    elif "PKR" in text.upper() or "RS" in text.upper():
        currency = "PKR"

    match = re.search(r"([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)", text)
    if not match:
        return None, "", ""
    try:
        val = float(match.group(1).replace(",", ""))
        return val, currency, format_price(val, currency)
    except ValueError:
        return None, "", ""


def strip_html(html_text: str) -> str:
    if not html_text:
        return ""
    if "<" not in html_text and "&" not in html_text:
        return html_text.strip()
    soup = BeautifulSoup(html_text, "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


async def fetch_google_books(client: httpx.AsyncClient, query: str, max_results: int = 25) -> List[Dict[str, Any]]:
    """Fetch books from Google Books API (rich metadata, publishers, ISBNs, and regional prices)."""
    url = "https://www.googleapis.com/books/v1/volumes"
    params = {
        "q": query,
        "maxResults": min(max_results, 40),
        "printType": "books",
    }
    api_key = os.environ.get("GOOGLE_BOOKS_API_KEY", "").strip()
    if api_key:
        params["key"] = api_key
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=5.0)
        if resp.status_code != 200:
            return results
        data = resp.json()
        for item in data.get("items") or []:
            vol = item.get("volumeInfo") or {}
            sale = item.get("saleInfo") or {}
            title = (vol.get("title") or "").strip()
            if not title:
                continue

            isbn_13 = ""
            isbn_10 = ""
            for ident in vol.get("industryIdentifiers") or []:
                id_type = ident.get("type", "")
                val = ident.get("identifier", "")
                if id_type == "ISBN_13":
                    isbn_13 = val
                elif id_type == "ISBN_10":
                    isbn_10 = val

            price_info = sale.get("retailPrice") or sale.get("listPrice") or {}
            price_amount = price_info.get("amount")
            price_currency = price_info.get("currencyCode") or ""
            price_display = ""
            if price_amount is not None:
                price_display = format_price(float(price_amount), price_currency or "USD")
            elif sale.get("saleability") == "FREE":
                price_amount = 0.0
                price_currency = "USD"
                price_display = "Free"

            images = vol.get("imageLinks") or {}
            thumb = (images.get("thumbnail") or images.get("smallThumbnail") or "").replace("http://", "https://")

            results.append(
                {
                    "title": title,
                    "subtitle": vol.get("subtitle") or "",
                    "authors": ", ".join(vol.get("authors") or []) or "Unknown Author",
                    "publisher": vol.get("publisher") or "",
                    "published_date": vol.get("publishedDate") or "",
                    "isbn_13": isbn_13,
                    "isbn_10": isbn_10,
                    "price_amount": price_amount,
                    "price_currency": price_currency,
                    "price_display": price_display,
                    "description": strip_html(vol.get("description") or "")[:1200],
                    "categories": ", ".join(vol.get("categories") or []),
                    "page_count": vol.get("pageCount"),
                    "language": (vol.get("language") or "").upper(),
                    "thumbnail_url": thumb,
                    "source_url": vol.get("infoLink") or vol.get("canonicalVolumeLink") or "",
                    "buy_url": sale.get("buyLink") or vol.get("infoLink") or "",
                    "source": "Google Books",
                }
            )
    except Exception:
        pass
    return results


async def fetch_open_library(client: httpx.AsyncClient, query: str, max_results: int = 25) -> List[Dict[str, Any]]:
    """Fetch books from Open Library Search API (exhaustive ISBNs and Publisher names)."""
    url = "https://openlibrary.org/search.json"
    params = {
        "q": query,
        "limit": min(max_results, 35),
        "fields": "key,title,subtitle,author_name,publisher,first_publish_year,isbn,cover_i,number_of_pages_median,subject,language",
    }
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=14.0)
        if resp.status_code != 200:
            return results
        data = resp.json()
        for doc in data.get("docs") or []:
            title = (doc.get("title") or "").strip()
            if not title:
                continue

            isbns = doc.get("isbn") or []
            isbn_13 = next((i for i in isbns if len(re.sub(r"[^0-9Xx]", "", i)) == 13), "")
            isbn_10 = next((i for i in isbns if len(re.sub(r"[^0-9Xx]", "", i)) == 10), "")

            publishers = doc.get("publisher") or []
            # Pick cleanest mainstream publisher name
            publisher = publishers[0] if publishers else ""

            cover_id = doc.get("cover_i")
            thumb = f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg" if cover_id else ""
            key = doc.get("key") or ""
            source_url = f"https://openlibrary.org{key}" if key else ""

            subjects = (doc.get("subject") or [])[:5]
            langs = (doc.get("language") or [])

            results.append(
                {
                    "title": title,
                    "subtitle": doc.get("subtitle") or "",
                    "authors": ", ".join((doc.get("author_name") or [])[:4]) or "Unknown Author",
                    "publisher": publisher,
                    "published_date": str(doc.get("first_publish_year") or ""),
                    "isbn_13": isbn_13,
                    "isbn_10": isbn_10,
                    "price_amount": None,
                    "price_currency": "",
                    "price_display": "",
                    "description": "",
                    "categories": ", ".join(subjects),
                    "page_count": doc.get("number_of_pages_median"),
                    "language": langs[0].upper() if langs else "",
                    "thumbnail_url": thumb,
                    "source_url": source_url,
                    "buy_url": "",
                    "source": "Open Library",
                }
            )
    except Exception:
        pass
    return results


async def fetch_apple_books(client: httpx.AsyncClient, query: str, max_results: int = 25) -> List[Dict[str, Any]]:
    """Fetch global retail books & live USD pricing from Apple Books Store API."""
    url = "https://itunes.apple.com/search"
    params = {
        "term": query,
        "media": "ebook",
        "entity": "ebook",
        "country": "US",
        "limit": min(max_results, 35),
    }
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=12.0)
        if resp.status_code != 200:
            return results
        data = resp.json()
        for item in data.get("results") or []:
            title = (item.get("trackName") or "").strip()
            if not title:
                continue

            price = item.get("price")
            currency = item.get("currency") or "USD"
            formatted_price = item.get("formattedPrice") or ""
            if price is not None and not formatted_price:
                formatted_price = format_price(float(price), currency)

            raw_art = item.get("artworkUrl100") or ""
            artwork = raw_art.replace("100x100bb", "400x400bb")
            # Extract embedded publisher ISBN-13 from Apple artwork path when present
            isbn_match = re.search(r"(97[89][0-9]{10})", raw_art)
            extracted_isbn13 = isbn_match.group(1) if isbn_match else ""
            rel_date = (item.get("releaseDate") or "")[:10]

            results.append(
                {
                    "title": title,
                    "subtitle": "",
                    "authors": item.get("artistName") or "Unknown Author",
                    "publisher": "",
                    "published_date": rel_date,
                    "isbn_13": extracted_isbn13,
                    "isbn_10": "",
                    "price_amount": float(price) if price is not None else None,
                    "price_currency": currency,
                    "price_display": formatted_price,
                    "description": strip_html(item.get("description") or "")[:1200],
                    "categories": ", ".join(item.get("genres") or []),
                    "page_count": None,
                    "language": "",
                    "thumbnail_url": artwork,
                    "source_url": item.get("trackViewUrl") or "",
                    "buy_url": item.get("trackViewUrl") or "",
                    "source": "Apple Books",
                }
            )
    except Exception:
        pass
    return results


async def fetch_crossref_books(client: httpx.AsyncClient, query: str, max_results: int = 20) -> List[Dict[str, Any]]:
    """Fetch book editions with official Publisher names and ISBN-13/10 from Crossref REST API."""
    url = "https://api.crossref.org/works"
    params = {
        "query.bibliographic": query,
        "filter": "type:monograph,type:book,type:edited-book,type:reference-book",
        "rows": min(max_results, 25),
    }
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=9.0)
        if resp.status_code != 200:
            return results
        items = (resp.json().get("message") or {}).get("items") or []
        for item in items:
            titles = item.get("title") or []
            title = (titles[0] if titles else "").strip()
            if not title:
                continue
            subtitles = item.get("subtitle") or []
            subtitle = (subtitles[0] if subtitles else "").strip()

            author_objs = item.get("author") or item.get("editor") or []
            author_names = []
            for a in author_objs[:4]:
                given = (a.get("given") or "").strip()
                family = (a.get("family") or "").strip()
                full = f"{given} {family}".strip() or (a.get("name") or "").strip()
                if full:
                    author_names.append(full)

            isbns = [re.sub(r"[^0-9Xx]", "", str(i)) for i in (item.get("ISBN") or [])]
            isbn_13 = next((i for i in isbns if len(i) == 13), "")
            isbn_10 = next((i for i in isbns if len(i) == 10), "")

            pub_date_parts = (
                (item.get("published-print") or item.get("published-online") or item.get("issued") or {})
                .get("date-parts", [[]])[0]
            )
            year = str(pub_date_parts[0]) if pub_date_parts else ""

            thumb = f"https://covers.openlibrary.org/b/isbn/{isbn_13}-M.jpg" if isbn_13 else ""

            results.append(
                {
                    "title": title,
                    "subtitle": subtitle,
                    "authors": ", ".join(author_names) or "Unknown Author",
                    "publisher": (item.get("publisher") or "").strip(),
                    "published_date": year,
                    "isbn_13": isbn_13,
                    "isbn_10": isbn_10,
                    "price_amount": None,
                    "price_currency": "",
                    "price_display": "",
                    "description": strip_html(item.get("abstract") or "")[:1200],
                    "categories": ", ".join((item.get("subject") or [])[:4]),
                    "page_count": None,
                    "language": (item.get("language") or "").upper(),
                    "thumbnail_url": thumb,
                    "source_url": item.get("URL") or "",
                    "buy_url": item.get("URL") or "",
                    "source": "Crossref Books",
                }
            )
    except Exception:
        pass
    return results


async def scrape_web_book_url(client: httpx.AsyncClient, target_url: str) -> List[Dict[str, Any]]:
    """
    Scrape structured Book metadata (JSON-LD schema.org/Book, Product cards, or HTML catalog tables)
    from any public bookstore or catalog URL.
    """
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(target_url, timeout=15.0, follow_redirects=True)
        if resp.status_code != 200:
            return results
        soup = BeautifulSoup(resp.text, "html.parser")

        # 1. Extract schema.org JSON-LD Book / Product objects
        for script in soup.find_all("script", type="application/ld+json"):
            raw = script.string or script.get_text()
            if not raw:
                continue
            try:
                payload = json.loads(raw)
            except Exception:
                continue

            nodes = payload if isinstance(payload, list) else [payload]
            expanded = []
            for n in nodes:
                if isinstance(n, dict) and "@graph" in n and isinstance(n["@graph"], list):
                    expanded.extend(n["@graph"])
                elif isinstance(n, dict):
                    expanded.append(n)

            for node in expanded:
                ntype = str(node.get("@type") or "")
                if not any(k in ntype for k in ("Book", "Product")):
                    continue
                title = (node.get("name") or node.get("headline") or "").strip()
                if not title:
                    continue

                author_field = node.get("author") or node.get("brand") or ""
                if isinstance(author_field, list):
                    authors = ", ".join(
                        a.get("name", "") if isinstance(a, dict) else str(a) for a in author_field
                    )
                elif isinstance(author_field, dict):
                    authors = author_field.get("name") or ""
                else:
                    authors = str(author_field)

                pub_field = node.get("publisher") or ""
                if isinstance(pub_field, dict):
                    publisher = pub_field.get("name") or ""
                else:
                    publisher = str(pub_field)

                isbn = str(node.get("isbn") or node.get("gtin13") or "")
                offers = node.get("offers") or {}
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}

                price_amt = None
                price_curr = str(offers.get("priceCurrency") or "USD")
                price_disp = ""
                if isinstance(offers, dict) and offers.get("price") is not None:
                    p_str = f"{price_curr} {offers.get('price')}"
                    price_amt, price_curr, price_disp = parse_price_string(p_str)

                img = node.get("image") or ""
                if isinstance(img, list):
                    img = img[0] if img else ""
                elif isinstance(img, dict):
                    img = img.get("url") or ""

                clean_isbn = re.sub(r"[^0-9Xx]", "", isbn)
                results.append(
                    {
                        "title": title,
                        "subtitle": "",
                        "authors": authors or "Unknown Author",
                        "publisher": publisher,
                        "published_date": str(node.get("datePublished") or ""),
                        "isbn_13": clean_isbn if len(clean_isbn) == 13 else "",
                        "isbn_10": clean_isbn if len(clean_isbn) == 10 else "",
                        "price_amount": price_amt,
                        "price_currency": price_curr,
                        "price_display": price_disp,
                        "description": strip_html(str(node.get("description") or ""))[:1000],
                        "categories": "",
                        "page_count": node.get("numberOfPages"),
                        "language": str(node.get("inLanguage") or ""),
                        "thumbnail_url": urljoin(str(resp.url), str(img)) if img else "",
                        "source_url": str(node.get("url") or resp.url),
                        "buy_url": str(offers.get("url") or resp.url) if isinstance(offers, dict) else str(resp.url),
                        "source": "Web Scraper",
                    }
                )

        # 2. Fallback HTML product cards (e.g. Books to Scrape or standard catalog grids)
        for article in soup.select("article.product_pod"):
            h3_a = article.select_one("h3 a")
            if not h3_a:
                continue
            title = (h3_a.get("title") or h3_a.get_text() or "").strip()
            price_el = article.select_one(".price_color")
            price_amt, price_curr, price_disp = parse_price_string(price_el.get_text() if price_el else "")
            img_el = article.select_one("img")
            thumb = urljoin(str(resp.url), img_el["src"]) if img_el and img_el.get("src") else ""
            item_url = urljoin(str(resp.url), h3_a.get("href") or "")
            results.append(
                {
                    "title": title,
                    "subtitle": "",
                    "authors": "Catalog Edition",
                    "publisher": "Web Bookstore Catalog",
                    "published_date": "",
                    "isbn_13": "",
                    "isbn_10": "",
                    "price_amount": price_amt,
                    "price_currency": price_curr,
                    "price_display": price_disp,
                    "description": "",
                    "categories": "Bookstore Catalog",
                    "page_count": None,
                    "language": "EN",
                    "thumbnail_url": thumb,
                    "source_url": item_url,
                    "buy_url": item_url,
                    "source": "Web Scraper",
                }
            )
    except Exception:
        pass
    return results


async def collect_books_from_web(
    query: str,
    sources: Optional[List[str]] = None,
    pk_site_ids: Optional[List[str]] = None,
    include_pakistan: bool = True,
    include_global: bool = True,
    max_per_source: int = 22,
) -> Tuple[List[Dict[str, Any]], List[str], int]:
    """
    Concurrently query Pakistani bookstores/publishers & global book APIs, returning unified raw records,
    the list of sources queried, and elapsed duration in milliseconds.
    """
    t0 = time.perf_counter()
    q = query.strip()
    if not q:
        return [], [], 0

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, text/html;q=0.9,*/*;q=0.8"}

    # Direct URL scraping mode if user provides http(s):// URL
    if q.startswith("http://") or q.startswith("https://"):
        # Check if URL belongs to a known Pakistani site root; if not, scrape page directly
        async with httpx.AsyncClient(headers=headers, verify=False) as client:
            scraped = await scrape_web_book_url(client, q)
        elapsed = int((time.perf_counter() - t0) * 1000)
        return scraped, ["Web Scraper"], elapsed

    tasks = []
    global_labels: List[str] = []
    selected_global = set(sources or ["open_library", "apple_books", "crossref", "google_books"])
    if sources is not None and "pakistan_stores" in selected_global:
        include_pakistan = True
        selected_global.discard("pakistan_stores")
        if not selected_global:
            include_global = False

    pk_task = None
    if include_pakistan:
        pk_task = collect_from_pakistani_sites(
            query=q,
            site_ids=pk_site_ids,
            max_per_site=8,
        )

    combined: List[Dict[str, Any]] = []
    source_labels: List[str] = []

    async with httpx.AsyncClient(headers=headers) as client:
        if include_global:
            if "open_library" in selected_global:
                tasks.append(fetch_open_library(client, q, max_per_source))
                global_labels.append("Open Library")
            if "crossref" in selected_global:
                tasks.append(fetch_crossref_books(client, q, min(max_per_source, 18)))
                global_labels.append("Crossref Books")
            if "apple_books" in selected_global:
                tasks.append(fetch_apple_books(client, q, max_per_source))
                global_labels.append("Apple Books")
            if "google_books" in selected_global:
                tasks.append(fetch_google_books(client, q, max_per_source))
                global_labels.append("Google Books")

        if pk_task is not None:
            all_results = await asyncio.gather(pk_task, *tasks, return_exceptions=True)
            pk_outcome = all_results[0]
            batches = all_results[1:]
        else:
            pk_outcome = None
            batches = await asyncio.gather(*tasks, return_exceptions=True) if tasks else []

    # Put Open Library & Crossref first (ISBN-13 & canonical publishers), then Pakistani stores (local PKR pricing & .pk links), then Apple/Google
    for batch in batches:
        if isinstance(batch, list):
            combined.extend(batch)

    if isinstance(pk_outcome, tuple):
        pk_records, pk_contrib_labels, _ = pk_outcome
        combined.extend(pk_records)
        source_labels.extend(pk_contrib_labels)

    source_labels.extend(global_labels)

    elapsed = int((time.perf_counter() - t0) * 1000)
    return combined, source_labels, elapsed
