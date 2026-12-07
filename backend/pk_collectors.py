import asyncio
import html
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus, urljoin

import httpx
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Registry of 24 Pakistani Bookstores & Publishers:
# - All 13 user-specified domains
# - 11 additional verified Pakistani origin bookstores & publishers
PAKISTANI_SITES_REGISTRY: List[Dict[str, Any]] = [
    # --- User-requested Pakistani sites (13) ---
    {
        "id": "libertybooks",
        "name": "Liberty Books",
        "domain": "libertybooks.com",
        "url": "https://libertybooks.com",
        "origin_group": "user_requested",
        "category": "Major Bookstore Chain",
        "collector_type": "shopify",
        "default_publisher": "",
        "vendor_is_author": True,
    },
    {
        "id": "paramountbooks",
        "name": "Paramount Books",
        "domain": "paramountbooks.com.pk",
        "url": "https://paramountbooks.com.pk",
        "origin_group": "user_requested",
        "category": "Academic & General Distributor",
        "collector_type": "shopify",
        "default_publisher": "Paramount Books",
        "vendor_is_author": False,
    },
    {
        "id": "sangemeel",
        "name": "Sang-e-Meel Publications",
        "domain": "sangemeel.shop",
        "url": "https://sangemeel.shop",
        "origin_group": "user_requested",
        "category": "History, Urdu & Literary Publisher",
        "collector_type": "shopify",
        "default_publisher": "Sang-e-Meel Publications",
        "vendor_is_author": False,
    },
    {
        "id": "ferozsons",
        "name": "Ferozsons",
        "domain": "ferozsons.com.pk",
        "url": "https://ferozsons.com.pk",
        "origin_group": "user_requested",
        "category": "Heritage Publisher & Bookstore",
        "collector_type": "shopify",
        "default_publisher": "Ferozsons",
        "vendor_is_author": False,
    },
    {
        "id": "foliobooks",
        "name": "Folio Books",
        "domain": "foliobooks.pk",
        "url": "https://foliobooks.pk",
        "origin_group": "user_requested",
        "category": "Independent Pakistani Publisher",
        "collector_type": "woocommerce",
        "default_publisher": "Folio Books",
    },
    {
        "id": "darussalam",
        "name": "Darussalam Pakistan",
        "domain": "darussalam.pk",
        "url": "https://darussalam.pk",
        "origin_group": "user_requested",
        "category": "Islamic Scholarship Publisher",
        "collector_type": "shopify",
        "default_publisher": "Darussalam",
        "vendor_is_author": False,
    },
    {
        "id": "gabaedu",
        "name": "Gaba Educational Books",
        "domain": "gabaedu.com",
        "url": "https://gabaedu.com",
        "origin_group": "user_requested",
        "category": "School Curriculum Publisher",
        "collector_type": "shopify",
        "default_publisher": "Gaba Educational Books",
        "vendor_is_author": False,
    },
    {
        "id": "afaq",
        "name": "AFAQ Education",
        "domain": "afaq.edu.pk",
        "url": "https://afaq.edu.pk",
        "origin_group": "user_requested",
        "category": "School Curriculum Publisher",
        "collector_type": "woocommerce",
        "default_publisher": "AFAQ",
    },
    {
        "id": "worldtimes",
        "name": "World Times Publications (JWT)",
        "domain": "worldtimespublications.com",
        "url": "https://worldtimespublications.com",
        "origin_group": "user_requested",
        "category": "CSS / PMS Competitive Exams",
        "collector_type": "woocommerce",
        "default_publisher": "World Times Publications",
    },
    {
        "id": "auraq",
        "name": "Auraq Publications",
        "domain": "auraqpublications.com",
        "url": "https://auraqpublications.com",
        "origin_group": "user_requested",
        "category": "Independent Pakistani Publisher",
        "collector_type": "woocommerce",
        "default_publisher": "Auraq Publications",
    },
    {
        "id": "oup_pk",
        "name": "Oxford University Press Pakistan",
        "domain": "oup.com.pk",
        "url": "https://oup.com.pk",
        "origin_group": "user_requested",
        "category": "Academic & Reference Publisher",
        "collector_type": "publisher_catalog",
        "default_publisher": "Oxford University Press Pakistan",
        "search_hint": "Oxford University Press Pakistan",
    },
    {
        "id": "caravan",
        "name": "Caravan Book House",
        "domain": "caravanbookhouse.com",
        "url": "https://www.caravanbookhouse.com",
        "origin_group": "user_requested",
        "category": "Textbook & Academic Publisher",
        "collector_type": "publisher_catalog",
        "default_publisher": "Caravan Book House",
        "search_hint": "Caravan Book House Lahore",
    },
    {
        "id": "papercraft",
        "name": "Papercraft Publishers",
        "domain": "papercraftpublishers.com",
        "url": "https://papercraftpublishers.com",
        "origin_group": "user_requested",
        "category": "Publishing & Printing House",
        "collector_type": "wp_html",
        "default_publisher": "Papercraft Publishers",
    },
    # --- Additional Discovered Pakistani Bookstores & Publishers (11) ---
    {
        "id": "vanguardbooks",
        "name": "Vanguard Books",
        "domain": "vanguardbooks.com",
        "url": "https://vanguardbooks.com",
        "origin_group": "discovered_pk",
        "category": "South Asian History, Politics & Law",
        "collector_type": "shopify",
        "default_publisher": "Vanguard Books",
        "vendor_is_author": False,
    },
    {
        "id": "kitaabnow",
        "name": "KitaabNow Pakistan",
        "domain": "kitaabnow.com",
        "url": "https://kitaabnow.com",
        "origin_group": "discovered_pk",
        "category": "Academic & Imported Bookstore",
        "collector_type": "woocommerce",
        "default_publisher": "",
    },
    {
        "id": "dogar",
        "name": "Dogar Brothers Publishers",
        "domain": "dogar.com.pk",
        "url": "https://dogar.com.pk",
        "origin_group": "discovered_pk",
        "category": "ECAT / MDCAT / CSS Exam Publisher",
        "collector_type": "shopify",
        "default_publisher": "Dogar Brothers",
        "vendor_is_author": False,
    },
    {
        "id": "ilmibookhouse",
        "name": "Ilmi Book House (Ilmi Kitab Khana)",
        "domain": "ilmibookhouse.com",
        "url": "https://www.ilmibookhouse.com",
        "origin_group": "discovered_pk",
        "category": "University & College Textbooks",
        "collector_type": "shopify",
        "default_publisher": "Ilmi Kitab Khana",
        "vendor_is_author": False,
    },
    {
        "id": "cbpbook",
        "name": "CBPBook Pakistan",
        "domain": "cbpbook.com",
        "url": "https://cbpbook.com",
        "origin_group": "discovered_pk",
        "category": "Multi-Publisher Academic Bookstore",
        "collector_type": "woocommerce",
        "default_publisher": "",
    },
    {
        "id": "onlinebookshop",
        "name": "Online Book Shop Pakistan",
        "domain": "onlinebookshop.pk",
        "url": "https://onlinebookshop.pk",
        "origin_group": "discovered_pk",
        "category": "Law, CSS & University Bookstore",
        "collector_type": "woocommerce",
        "default_publisher": "",
    },
    {
        "id": "studentstore",
        "name": "StudentStore.pk",
        "domain": "studentstore.pk",
        "url": "https://studentstore.pk",
        "origin_group": "discovered_pk",
        "category": "Student & General Bookstore",
        "collector_type": "shopify",
        "default_publisher": "",
        "vendor_is_author": False,
    },
    {
        "id": "booksturner",
        "name": "Books Turner Pakistan",
        "domain": "booksturner.pk",
        "url": "https://booksturner.pk",
        "origin_group": "discovered_pk",
        "category": "Urdu Novels & Fiction Bookstore",
        "collector_type": "shopify",
        "default_publisher": "",
        "vendor_is_author": False,
    },
    {
        "id": "iftikharbookdepot",
        "name": "Iftikhar Book Depot (Urdu Bazar)",
        "domain": "iftikharbookdepot.com",
        "url": "https://www.iftikharbookdepot.com",
        "origin_group": "discovered_pk",
        "category": "Urdu Bazar Lahore Textbooks & Guides",
        "collector_type": "shopify",
        "default_publisher": "Iftikhar Book Depot",
        "vendor_is_author": False,
    },
    {
        "id": "bookmart",
        "name": "Book Mart Pakistan",
        "domain": "bookmart.com.pk",
        "url": "https://www.bookmart.com.pk",
        "origin_group": "discovered_pk",
        "category": "Children's & General Bookstore",
        "collector_type": "opencart",
        "default_publisher": "",
    },
    {
        "id": "readings",
        "name": "Readings Pakistan",
        "domain": "readings.com.pk",
        "url": "https://readings.com.pk",
        "origin_group": "discovered_pk",
        "category": "Mega Bookstore & Publisher (Lahore)",
        "collector_type": "publisher_catalog",
        "default_publisher": "Readings",
        "search_hint": "Readings Lahore Pakistan",
    },
]

SITE_MAP: Dict[str, Dict[str, Any]] = {s["id"]: s for s in PAKISTANI_SITES_REGISTRY}


def format_pkr(amount: Optional[float]) -> str:
    if amount is None:
        return ""
    if amount == 0:
        return "Free / Inquiry"
    if amount == int(amount):
        return f"PKR {int(amount):,}"
    return f"PKR {amount:,.2f}"


def clean_html_text(raw: str) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    if "<" in unescaped:
        soup = BeautifulSoup(unescaped, "html.parser")
        return re.sub(r"\s+", " ", soup.get_text(" ")).strip()
    return re.sub(r"\s+", " ", unescaped).strip()


def is_valid_isbn13(code: str) -> bool:
    if len(code) != 13 or not code.isdigit() or not code.startswith(("978", "979")):
        return False
    total = sum(int(ch) * (1 if idx % 2 == 0 else 3) for idx, ch in enumerate(code))
    return total % 10 == 0


def is_valid_isbn10(code: str) -> bool:
    if len(code) != 10:
        return False
    total = 0
    for idx, ch in enumerate(code.upper()):
        if idx == 9 and ch == "X":
            val = 10
        elif ch.isdigit():
            val = int(ch)
        else:
            return False
        total += (10 - idx) * val
    return total % 11 == 0


def extract_isbn_from_strings(*candidates: str) -> Tuple[str, str]:
    isbn_13 = ""
    isbn_10 = ""
    for text in candidates:
        if not text:
            continue
        # Strip URL query strings (e.g. Shopify ?v=1712345678 timestamps) before scanning
        clean_src = str(text).split("?")[0]
        compact = re.sub(r"(?<=\d)-(?=\d)", "", clean_src)
        if not isbn_13:
            for m13 in re.finditer(r"\b(97[89][0-9]{10})\b", compact):
                cand13 = m13.group(1)
                if is_valid_isbn13(cand13):
                    isbn_13 = cand13
                    break
        if not isbn_10:
            for m10 in re.finditer(r"\b([0-9]{9}[0-9Xx])\b", compact):
                cand10 = m10.group(1).upper()
                if is_valid_isbn10(cand10):
                    isbn_10 = cand10
                    break
        if isbn_13 and isbn_10:
            break
    return isbn_13, isbn_10


def extract_structured_fields_from_body(raw_html: str) -> Dict[str, str]:
    """Extract Author, Publisher, and ISBN from HTML tables or key:value lines inside product descriptions."""
    out = {"author": "", "publisher": "", "isbn": ""}
    if not raw_html:
        return out

    soup = BeautifulSoup(raw_html, "html.parser")
    # 1. Check table rows (e.g. Paramount Books <td>Author:</td><td>...</td>)
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if len(cells) >= 2:
            key = cells[0].lower().rstrip(":")
            val = cells[1].strip()
            if not val:
                continue
            if "author" in key and not out["author"]:
                out["author"] = val[:120]
            elif ("publisher" in key or "publication" in key or "imprint" in key) and not out["publisher"]:
                out["publisher"] = val[:120]
            elif "isbn" in key and not out["isbn"]:
                out["isbn"] = val[:40]

    # 2. Check plain text lines "Author: ...", "Publisher: ...", "ISBN: ..."
    text_lines = soup.get_text("\n")
    for line in text_lines.splitlines():
        line_s = line.strip()
        if not line_s or ":" not in line_s:
            continue
        k, _, v = line_s.partition(":")
        k_low = k.strip().lower()
        v_clean = v.strip()
        if not v_clean or len(v_clean) > 120:
            continue
        if k_low in ("author", "authors", "written by", "by") and not out["author"]:
            out["author"] = v_clean
        elif k_low in ("publisher", "publishers", "publication", "published by") and not out["publisher"]:
            out["publisher"] = v_clean
        elif "isbn" in k_low and not out["isbn"]:
            out["isbn"] = v_clean

    return out


def split_title_and_author(raw_title: str) -> Tuple[str, str]:
    """
    Many Pakistani stores format titles as:
    - 'IBLEES by Nimra Ahmed'
    - 'Pakistan: Political & Constitutional Engineering - Hasan Askari Rizvi'
    """
    t = clean_html_text(raw_title)
    # Pattern 1: "... by Author Name"
    m_by = re.match(r"^(.{4,}?)\s+[Bb][Yy]\s+([A-Z][A-Za-z.\s'’-]{2,50})$", t)
    if m_by:
        return m_by.group(1).strip(" -–—"), m_by.group(2).strip()

    # Pattern 2: "Title – Author Name" (only when right side looks like a person's name, not "Class 7" or "2nd Edition")
    if " - " in t or " – " in t:
        parts = re.split(r"\s+[-–]\s+", t)
        if len(parts) >= 2:
            candidate = parts[-1].strip()
            noise_words = ("edition", "vol", "class", "grade", "book", "part", "paper", "year", "pack", "set", "local", "import")
            if (
                3 <= len(candidate) <= 45
                and not any(nw in candidate.lower() for nw in noise_words)
                and not re.search(r"\d", candidate)
                and len(candidate.split()) <= 5
            ):
                return " - ".join(parts[:-1]).strip(), candidate

    return t, ""


async def fetch_pk_shopify(
    client: httpx.AsyncClient,
    site: Dict[str, Any],
    query: str,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    base = site["url"].rstrip("/")
    url = f"{base}/search/suggest.json"
    params = {
        "q": query,
        "resources[type]": "product",
        "resources[limit]": min(limit, 10),
    }
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=9.0)
        if resp.status_code != 200:
            return results
        payload = resp.json()
        products = ((payload.get("resources") or {}).get("results") or {}).get("products") or []
        for prod in products:
            raw_title = prod.get("title") or ""
            if not raw_title:
                continue

            body_html = prod.get("body") or ""
            parsed_body = extract_structured_fields_from_body(body_html)
            clean_title, inferred_author = split_title_and_author(raw_title)

            vendor = (prod.get("vendor") or "").strip()
            tags = prod.get("tags") or []
            tags_str = " ".join(str(t) for t in tags) if isinstance(tags, list) else str(tags)

            # Determine Author
            author = parsed_body["author"]
            if not author and site.get("vendor_is_author") and vendor and vendor.lower() != site["name"].lower():
                author = vendor
            if not author and inferred_author:
                author = inferred_author
            if not author:
                author = site.get("default_publisher") or "Pakistani Edition"

            # Determine Publisher
            publisher = parsed_body["publisher"]
            if not publisher:
                if not site.get("vendor_is_author") and vendor and vendor.lower() not in ("all", "book", "books", site["id"]):
                    publisher = site.get("default_publisher") or vendor
                else:
                    publisher = site.get("default_publisher") or ""

            # Determine ISBN
            variants = prod.get("variants") or []
            var_skus = " ".join(
                f"{v.get('sku', '')} {v.get('barcode', '')}" for v in variants if isinstance(v, dict)
            )
            isbn_13, isbn_10 = extract_isbn_from_strings(
                parsed_body["isbn"],
                tags_str,
                var_skus,
                prod.get("handle") or "",
                prod.get("image") or "",
            )

            # Determine PKR Price
            raw_price = prod.get("price")
            price_amt: Optional[float] = None
            if raw_price is not None:
                try:
                    val = float(str(raw_price).replace(",", ""))
                    price_amt = val
                except ValueError:
                    price_amt = None

            prod_url = urljoin(base, prod.get("url") or "")
            # Strip tracking query params from Shopify suggest URLs
            if "?" in prod_url:
                prod_url = prod_url.split("?")[0]

            img = prod.get("image") or ""
            if isinstance(prod.get("featured_image"), dict):
                img = img or prod["featured_image"].get("url") or ""
            if img.startswith("//"):
                img = "https:" + img

            results.append(
                {
                    "title": clean_title,
                    "subtitle": "",
                    "authors": author,
                    "publisher": publisher,
                    "published_date": "",
                    "isbn_13": isbn_13,
                    "isbn_10": isbn_10,
                    "price_amount": price_amt,
                    "price_currency": "PKR" if price_amt is not None else "",
                    "price_display": format_pkr(price_amt) if price_amt is not None else "",
                    "description": clean_html_text(body_html)[:1000],
                    "categories": site["category"],
                    "page_count": None,
                    "language": "",
                    "thumbnail_url": img,
                    "source_url": prod_url,
                    "buy_url": prod_url,
                    "source": f"{site['name']} ({site['domain']})",
                }
            )
    except Exception:
        pass
    return results


async def fetch_pk_woocommerce(
    client: httpx.AsyncClient,
    site: Dict[str, Any],
    query: str,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    base = site["url"].rstrip("/")
    url = f"{base}/wp-json/wc/store/v1/products"
    params = {"search": query, "per_page": min(limit, 15)}
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=10.0)
        if resp.status_code != 200 or not resp.text.strip().startswith("["):
            return results
        items = resp.json()
        for item in items:
            raw_name = item.get("name") or ""
            if not raw_name:
                continue
            clean_title, inferred_author = split_title_and_author(raw_name)

            desc_html = item.get("description") or item.get("short_description") or ""
            parsed_body = extract_structured_fields_from_body(desc_html)

            # Inspect WooCommerce attributes for Author / Publisher / ISBN
            attr_author = ""
            attr_pub = ""
            attr_isbn = ""
            for attr in item.get("attributes") or []:
                aname = (attr.get("name") or "").lower()
                terms = ", ".join(t.get("name", "") for t in (attr.get("terms") or []) if t.get("name"))
                if not terms:
                    continue
                if "author" in aname or "writer" in aname:
                    attr_author = terms
                elif "publisher" in aname or "publication" in aname or "brand" in aname:
                    attr_pub = terms
                elif "isbn" in aname:
                    attr_isbn = terms

            author = attr_author or parsed_body["author"] or inferred_author or site.get("default_publisher") or "Pakistani Edition"
            publisher = attr_pub or parsed_body["publisher"] or site.get("default_publisher") or ""

            sku = str(item.get("sku") or "")
            isbn_13, isbn_10 = extract_isbn_from_strings(sku, attr_isbn, parsed_body["isbn"], item.get("permalink") or "")

            prices_obj = item.get("prices") or {}
            raw_p = prices_obj.get("price")
            minor_unit = int(prices_obj.get("currency_minor_unit") or 0)
            curr = (prices_obj.get("currency_code") or "PKR").upper()
            price_amt: Optional[float] = None
            if raw_p is not None and str(raw_p).isdigit():
                val = float(raw_p) / (10 ** minor_unit if minor_unit > 0 else 1.0)
                if val > 0:
                    price_amt = val

            images = item.get("images") or []
            thumb = images[0].get("src", "") if images and isinstance(images[0], dict) else ""
            permalink = item.get("permalink") or base

            results.append(
                {
                    "title": clean_title,
                    "subtitle": "",
                    "authors": author,
                    "publisher": publisher,
                    "published_date": "",
                    "isbn_13": isbn_13,
                    "isbn_10": isbn_10,
                    "price_amount": price_amt,
                    "price_currency": curr if price_amt is not None else "",
                    "price_display": format_pkr(price_amt) if (price_amt is not None and curr == "PKR") else "",
                    "description": clean_html_text(desc_html)[:1000],
                    "categories": ", ".join(c.get("name", "") for c in (item.get("categories") or [])[:3]) or site["category"],
                    "page_count": None,
                    "language": "",
                    "thumbnail_url": thumb,
                    "source_url": permalink,
                    "buy_url": permalink,
                    "source": f"{site['name']} ({site['domain']})",
                }
            )
    except Exception:
        pass
    return results


async def fetch_pk_opencart(
    client: httpx.AsyncClient,
    site: Dict[str, Any],
    query: str,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    base = site["url"].rstrip("/")
    url = f"{base}/index.php"
    params = {"route": "product/search", "search": query}
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=10.0)
        if resp.status_code != 200:
            return results
        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select(".product-layout, .product-thumb")[:limit]
        for card in cards:
            name_a = card.select_one(".name a, h4 a, .caption a")
            if not name_a:
                continue
            raw_title = name_a.get_text(" ", strip=True)
            if not raw_title:
                continue
            clean_title, inferred_author = split_title_and_author(raw_title)
            href = urljoin(base, name_a.get("href") or "")

            price_el = card.select_one(".price-new, .price")
            price_amt: Optional[float] = None
            if price_el:
                p_txt = price_el.get_text(" ", strip=True)
                m = re.search(r"([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)", p_txt)
                if m:
                    price_amt = float(m.group(1).replace(",", ""))

            img_el = card.select_one("img")
            thumb = ""
            if img_el:
                thumb = img_el.get("data-src") or img_el.get("src") or ""
                if thumb:
                    thumb = urljoin(base, thumb)

            isbn_13, isbn_10 = extract_isbn_from_strings(card.get_text(" "), href, thumb)

            results.append(
                {
                    "title": clean_title,
                    "subtitle": "",
                    "authors": inferred_author or "Book Mart Edition",
                    "publisher": site.get("default_publisher") or "",
                    "published_date": "",
                    "isbn_13": isbn_13,
                    "isbn_10": isbn_10,
                    "price_amount": price_amt,
                    "price_currency": "PKR" if price_amt is not None else "",
                    "price_display": format_pkr(price_amt) if price_amt is not None else "",
                    "description": "",
                    "categories": site["category"],
                    "page_count": None,
                    "language": "",
                    "thumbnail_url": thumb,
                    "source_url": href,
                    "buy_url": href,
                    "source": f"{site['name']} ({site['domain']})",
                }
            )
    except Exception:
        pass
    return results


async def fetch_pk_publisher_catalog_fallback(
    client: httpx.AsyncClient,
    site: Dict[str, Any],
    query: str,
    limit: int = 8,
) -> List[Dict[str, Any]]:
    """
    For Pakistani publishers whose web storefront uses an SPA or WAF on direct search (e.g., oup.com.pk,
    caravanbookhouse.com), query Open Library & Crossref specifically scoped to that Pakistani publisher
    so authentic ISBN-13s, titles, and authors from that publisher are still indexed cleanly without
    bypassing any anti-bot gate.
    """
    pub_name = site.get("default_publisher") or site["name"]
    results: List[Dict[str, Any]] = []
    try:
        ol_params = {
            "q": f'{query} publisher:"{pub_name.split()[0]}"',
            "limit": limit,
            "fields": "key,title,subtitle,author_name,publisher,first_publish_year,isbn,cover_i",
        }
        resp = await client.get("https://openlibrary.org/search.json", params=ol_params, timeout=9.0)
        if resp.status_code == 200:
            for doc in resp.json().get("docs") or []:
                pubs = doc.get("publisher") or []
                matched_pub = next(
                    (p for p in pubs if any(tok.lower() in p.lower() for tok in pub_name.split()[:2])),
                    "",
                )
                if not matched_pub:
                    continue
                isbns = doc.get("isbn") or []
                i13, i10 = extract_isbn_from_strings(" ".join(isbns[:8]))
                cover_id = doc.get("cover_i")
                thumb = f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg" if cover_id else ""
                results.append(
                    {
                        "title": (doc.get("title") or "").strip(),
                        "subtitle": (doc.get("subtitle") or "").strip(),
                        "authors": ", ".join((doc.get("author_name") or [])[:3]) or "Unknown Author",
                        "publisher": pub_name,
                        "published_date": str(doc.get("first_publish_year") or ""),
                        "isbn_13": i13,
                        "isbn_10": i10,
                        "price_amount": None,
                        "price_currency": "",
                        "price_display": "",
                        "description": "",
                        "categories": site["category"],
                        "page_count": None,
                        "language": "",
                        "thumbnail_url": thumb,
                        "source_url": site["url"],
                        "buy_url": f"{site['url'].rstrip('/')}/catalogsearch/result/?q={quote_plus(query)}"
                        if site["id"] == "oup_pk"
                        else site["url"],
                        "source": f"{site['name']} ({site['domain']})",
                    }
                )
    except Exception:
        pass
    return results


async def fetch_pk_wp_html(
    client: httpx.AsyncClient,
    site: Dict[str, Any],
    query: str,
    limit: int = 8,
) -> List[Dict[str, Any]]:
    base = site["url"].rstrip("/")
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(base, params={"s": query}, timeout=9.0)
        if resp.status_code != 200:
            return results
        soup = BeautifulSoup(resp.text, "html.parser")
        articles = soup.select("article, .post, .product, .search-results li")[:limit]
        for art in articles:
            h_el = art.select_one("h1 a, h2 a, h3 a, .entry-title a")
            if not h_el:
                continue
            title = h_el.get_text(" ", strip=True)
            if not title or len(title) < 3:
                continue
            href = urljoin(base, h_el.get("href") or "")
            snippet = clean_html_text(art.get_text(" "))[:400]
            i13, i10 = extract_isbn_from_strings(snippet, href)
            results.append(
                {
                    "title": title,
                    "subtitle": "",
                    "authors": site.get("default_publisher") or "Pakistani Author",
                    "publisher": site.get("default_publisher") or site["name"],
                    "published_date": "",
                    "isbn_13": i13,
                    "isbn_10": i10,
                    "price_amount": None,
                    "price_currency": "",
                    "price_display": "",
                    "description": snippet,
                    "categories": site["category"],
                    "page_count": None,
                    "language": "",
                    "thumbnail_url": "",
                    "source_url": href,
                    "buy_url": href,
                    "source": f"{site['name']} ({site['domain']})",
                }
            )
    except Exception:
        pass
    return results


async def _collect_single_pk_site(
    sem: asyncio.Semaphore,
    client: httpx.AsyncClient,
    site: Dict[str, Any],
    query: str,
    max_per_site: int,
) -> Tuple[str, List[Dict[str, Any]]]:
    async with sem:
        ctype = site["collector_type"]
        if ctype == "shopify":
            items = await fetch_pk_shopify(client, site, query, max_per_site)
        elif ctype == "woocommerce":
            items = await fetch_pk_woocommerce(client, site, query, max_per_site)
        elif ctype == "opencart":
            items = await fetch_pk_opencart(client, site, query, max_per_site)
        elif ctype == "publisher_catalog":
            items = await fetch_pk_publisher_catalog_fallback(client, site, query, max_per_site)
        elif ctype == "wp_html":
            items = await fetch_pk_wp_html(client, site, query, max_per_site)
        else:
            items = []
        return f"{site['name']} ({site['domain']})", items


async def collect_from_pakistani_sites(
    query: str,
    site_ids: Optional[List[str]] = None,
    max_per_site: int = 8,
) -> Tuple[List[Dict[str, Any]], List[str], int]:
    """
    Concurrently query selected (or all active) Pakistani bookstores and publishers.
    Returns (records, active_source_labels, duration_ms).
    """
    t0 = time.perf_counter()
    q = query.strip()
    if not q:
        return [], [], 0

    if site_ids:
        chosen_sites = [SITE_MAP[sid] for sid in site_ids if sid in SITE_MAP]
    else:
        chosen_sites = PAKISTANI_SITES_REGISTRY

    sem = asyncio.Semaphore(8)
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, text/html;q=0.9,*/*;q=0.8"}

    records: List[Dict[str, Any]] = []
    contributing_sources: List[str] = []

    async with httpx.AsyncClient(headers=headers, verify=False, follow_redirects=True) as client:
        tasks = [
            _collect_single_pk_site(sem, client, site, q, max_per_site)
            for site in chosen_sites
        ]
        outcomes = await asyncio.gather(*tasks, return_exceptions=True)

    for outcome in outcomes:
        if isinstance(outcome, tuple):
            label, items = outcome
            if items:
                contributing_sources.append(label)
                records.extend(items)

    elapsed = int((time.perf_counter() - t0) * 1000)
    return records, contributing_sources, elapsed
