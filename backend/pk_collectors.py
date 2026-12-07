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

# Registry of 54 Pakistani & Regional Exhibitor Bookstores & Publishers (deduplicated)
PAKISTANI_SITES_REGISTRY: List[Dict[str, Any]] = [
    # =========================================================================
    # 1. Major General Booksellers & Multi-Genre Publishers
    # =========================================================================
    {
        "id": "libertybooks",
        "name": "Liberty Books",
        "domain": "libertybooks.com",
        "url": "https://libertybooks.com",
        "origin_group": "user_requested",
        "category": "Major General Booksellers",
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
        "category": "Major General Booksellers",
        "collector_type": "shopify",
        "default_publisher": "Paramount Books",
        "vendor_is_author": False,
    },
    {
        "id": "readings",
        "name": "Readings Pakistan",
        "domain": "readings.com.pk",
        "url": "https://www.readings.com.pk",
        "origin_group": "user_requested",
        "category": "Major General Booksellers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Readings",
        "publisher_query": "Readings",
    },
    {
        "id": "ferozsons",
        "name": "Ferozsons",
        "domain": "ferozsons.com.pk",
        "url": "https://ferozsons.com.pk",
        "origin_group": "user_requested",
        "category": "Major General Booksellers",
        "collector_type": "shopify",
        "default_publisher": "Ferozsons",
        "vendor_is_author": False,
    },
    {
        "id": "saypublishing",
        "name": "Say Publishing",
        "domain": "saypublishing.com",
        "url": "https://saypublishing.com",
        "origin_group": "user_requested",
        "category": "Major General Booksellers",
        "collector_type": "woocommerce",
        "default_publisher": "Say Publishing",
    },
    {
        "id": "progressivebooks",
        "name": "Progressive International Agencies",
        "domain": "progressivebooks.net",
        "url": "https://progressivebooks.net",
        "origin_group": "user_requested",
        "category": "Major General Booksellers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Progressive",
        "publisher_query": "Progressive Publishers",
    },
    {
        "id": "vanguardbooks",
        "name": "Vanguard Books",
        "domain": "vanguardbooks.com",
        "url": "https://vanguardbooks.com",
        "origin_group": "discovered_pk",
        "category": "Major General Booksellers",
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
        "category": "Major General Booksellers",
        "collector_type": "woocommerce",
        "default_publisher": "",
    },
    {
        "id": "bookpoint",
        "name": "City Book Point (BookPoint.pk)",
        "domain": "bookpoint.pk",
        "url": "https://bookpoint.pk",
        "origin_group": "user_requested",
        "category": "Major General Booksellers",
        "collector_type": "shopify",
        "default_publisher": "",
        "vendor_is_author": False,
    },
    {
        "id": "katib",
        "name": "Katib.pk Bookstore",
        "domain": "katib.pk",
        "url": "https://katib.pk",
        "origin_group": "user_requested",
        "category": "Major General Booksellers",
        "collector_type": "shopify",
        "default_publisher": "",
        "vendor_is_author": False,
    },
    {
        "id": "bookmart",
        "name": "Book Mart Pakistan",
        "domain": "bookmart.com.pk",
        "url": "https://www.bookmart.com.pk",
        "origin_group": "discovered_pk",
        "category": "Major General Booksellers",
        "collector_type": "opencart",
        "default_publisher": "",
    },
    {
        "id": "studentstore",
        "name": "StudentStore.pk",
        "domain": "studentstore.pk",
        "url": "https://studentstore.pk",
        "origin_group": "discovered_pk",
        "category": "Major General Booksellers",
        "collector_type": "shopify",
        "default_publisher": "",
        "vendor_is_author": False,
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

    # =========================================================================
    # 2. Urdu Literature, Fiction & Cultural Institutions
    # =========================================================================
    {
        "id": "sangemeel",
        "name": "Sang-e-Meel Publications",
        "domain": "sangemeel.shop",
        "url": "https://sangemeel.shop",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "shopify",
        "default_publisher": "Sang-e-Meel Publications",
        "vendor_is_author": False,
    },
    {
        "id": "bookcorner",
        "name": "Book Corner (Jhelum)",
        "domain": "bookcorner.shop",
        "url": "https://www.bookcorner.shop",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "shopify_prefixed",
        "shopify_host": "https://libertybooks.com",
        "query_prefix": "Book Corner",
        "default_publisher": "Book Corner Jhelum",
    },
    {
        "id": "atlantis",
        "name": "Atlantis Publications (Ishtiaq Ahmed & Urdu Classics)",
        "domain": "atlantispublications.com.pk",
        "url": "https://atlantispublications.com.pk",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "woocommerce",
        "default_publisher": "Atlantis Publications",
    },
    {
        "id": "fictionhouse",
        "name": "Fiction House (Lahore)",
        "domain": "fictionhouselahore.com",
        "url": "https://fictionhouselahore.com",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "shopify",
        "default_publisher": "Fiction House",
        "vendor_is_author": False,
    },
    {
        "id": "maktabahdanyal",
        "name": "Maktaba-e-Daniyal (Karachi)",
        "domain": "maktabahdanyal.com",
        "url": "https://maktabahdanyal.com",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "shopify",
        "default_publisher": "Maktaba-e-Daniyal",
        "vendor_is_author": False,
    },
    {
        "id": "foliobooks",
        "name": "Folio Books",
        "domain": "foliobooks.pk",
        "url": "https://foliobooks.pk",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "woocommerce",
        "default_publisher": "Folio Books",
    },
    {
        "id": "auraq",
        "name": "Auraq Publications",
        "domain": "auraqpublications.com",
        "url": "https://auraqpublications.com",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "woocommerce",
        "default_publisher": "Auraq Publications",
    },
    {
        "id": "booksturner",
        "name": "Books Turner Pakistan",
        "domain": "booksturner.pk",
        "url": "https://booksturner.pk",
        "origin_group": "discovered_pk",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "shopify",
        "default_publisher": "",
        "vendor_is_author": False,
    },
    {
        "id": "acpkhi",
        "name": "Arts Council of Pakistan, Karachi",
        "domain": "acpkhi.com",
        "url": "https://acpkhi.com",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Arts Council of Pakistan",
        "publisher_query": "Arts Council of Pakistan",
    },
    {
        "id": "iap",
        "name": "Iqbal Academy Pakistan",
        "domain": "iap.gov.pk",
        "url": "https://iap.gov.pk",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Iqbal Academy Pakistan",
        "publisher_query": "Iqbal Academy",
    },
    {
        "id": "majlis_adab",
        "name": "Majlis-e-Taraqqi-e-Adab",
        "domain": "majlis-taraqqi-adab.pk",
        "url": "https://www.bookcorner.shop",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Majlis-e-Taraqqi-e-Adab",
        "publisher_query": "Majlis-e-Taraqqi-e-Adab",
    },
    {
        "id": "anjuman_urdu",
        "name": "Anjuman Taraqqi-e-Urdu Pakistan & Qirtas",
        "domain": "anjuman-taraqqi-urdu.pk",
        "url": "https://libertybooks.com",
        "origin_group": "user_requested",
        "category": "Urdu Literature & Cultural Publishers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Anjuman Taraqqi-e-Urdu",
        "publisher_query": "Anjuman Taraqqi-e-Urdu",
    },

    # =========================================================================
    # 3. Academic, School Curriculum & Exam-Prep Publishers
    # =========================================================================
    {
        "id": "oup_pk",
        "name": "Oxford University Press Pakistan (OUP)",
        "domain": "oup.com.pk",
        "url": "https://oup.com.pk",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "publisher_catalog",
        "default_publisher": "Oxford University Press Pakistan",
        "publisher_query": "Oxford University Press",
    },
    {
        "id": "nbf",
        "name": "National Book Foundation (NBF)",
        "domain": "nbf.org.pk",
        "url": "https://www.nbf.org.pk",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "publisher_catalog",
        "default_publisher": "National Book Foundation",
        "publisher_query": "National Book Foundation",
    },
    {
        "id": "lightstone",
        "name": "Lightstone Publishers",
        "domain": "lightstonepublishers.com.pk",
        "url": "https://lightstonepublishers.com.pk",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "woocommerce",
        "default_publisher": "Lightstone Publishers",
    },
    {
        "id": "emkaybooks",
        "name": "Emkay Books International",
        "domain": "emkaybooks.com",
        "url": "https://www.emkaybooks.com",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "publisher_catalog",
        "default_publisher": "Emkay Books",
        "publisher_query": "Emkay",
    },
    {
        "id": "gabaedu",
        "name": "Gaba Educational Books",
        "domain": "gabaedu.com",
        "url": "https://gabaedu.com",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "shopify",
        "default_publisher": "Gaba Educational Books",
        "vendor_is_author": False,
    },
    {
        "id": "afaq",
        "name": "AFAQ (Association for Academic Quality)",
        "domain": "afaq.edu.pk",
        "url": "https://afaq.edu.pk",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "woocommerce",
        "default_publisher": "AFAQ",
    },
    {
        "id": "kifayat",
        "name": "Kifayat Publishers",
        "domain": "kifayatpublishers.com",
        "url": "https://kifayatpublishers.com",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "woocommerce",
        "default_publisher": "Kifayat Publishers",
    },
    {
        "id": "javedpublishers",
        "name": "Javed Publishers (Bolti Kitaben)",
        "domain": "javedpublishers.com",
        "url": "https://javedpublishers.com",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "woocommerce",
        "default_publisher": "Javed Publishers",
    },
    {
        "id": "readnwrite",
        "name": "Read & Write Publications (O/A Level & IGCSE)",
        "domain": "readnwrite.org",
        "url": "https://readnwrite.org",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "shopify",
        "default_publisher": "Read & Write Publications",
        "vendor_is_author": False,
    },
    {
        "id": "dogar",
        "name": "Dogar Brothers (CSS, MDCAT, ECAT)",
        "domain": "dogar.com.pk",
        "url": "https://dogar.com.pk",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "shopify",
        "default_publisher": "Dogar Brothers",
        "vendor_is_author": False,
    },
    {
        "id": "worldtimes",
        "name": "World Times Publications (JWT)",
        "domain": "worldtimespublications.com",
        "url": "https://worldtimespublications.com",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "woocommerce",
        "default_publisher": "World Times Publications",
    },
    {
        "id": "caravan",
        "name": "Caravan Book House",
        "domain": "caravanbookhouse.com",
        "url": "https://www.caravanbookhouse.com",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "publisher_catalog",
        "default_publisher": "Caravan Book House",
        "publisher_query": "Caravan Book House",
    },
    {
        "id": "thebookgroup",
        "name": "The Book Group (via Paramount Books)",
        "domain": "paramountbooks.com.pk/collections/the-book-group",
        "url": "https://paramountbooks.com.pk/collections/the-book-group",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "shopify_prefixed",
        "shopify_host": "https://paramountbooks.com.pk",
        "query_prefix": "The Book Group",
        "default_publisher": "The Book Group",
    },
    {
        "id": "goharpublishers",
        "name": "Gohar Publishers (via Katib.pk)",
        "domain": "goharpublishers.com",
        "url": "https://katib.pk/collections/school-books/gohar-publishers",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "shopify_prefixed",
        "shopify_host": "https://katib.pk",
        "query_prefix": "Gohar",
        "default_publisher": "Gohar Publishers",
    },
    {
        "id": "tcf",
        "name": "The Citizens Foundation (TCF)",
        "domain": "tcf.org.pk",
        "url": "https://www.tcf.org.pk",
        "origin_group": "user_requested",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "wp_html",
        "default_publisher": "The Citizens Foundation",
    },
    {
        "id": "ilmibookhouse",
        "name": "Ilmi Book House (Ilmi Kitab Khana)",
        "domain": "ilmibookhouse.com",
        "url": "https://www.ilmibookhouse.com",
        "origin_group": "discovered_pk",
        "category": "Academic, Curriculum & Exam-Prep",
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
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "woocommerce",
        "default_publisher": "",
    },
    {
        "id": "onlinebookshop",
        "name": "Online Book Shop Pakistan",
        "domain": "onlinebookshop.pk",
        "url": "https://onlinebookshop.pk",
        "origin_group": "discovered_pk",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "woocommerce",
        "default_publisher": "",
    },
    {
        "id": "iftikharbookdepot",
        "name": "Iftikhar Book Depot (Urdu Bazar)",
        "domain": "iftikharbookdepot.com",
        "url": "https://www.iftikharbookdepot.com",
        "origin_group": "discovered_pk",
        "category": "Academic, Curriculum & Exam-Prep",
        "collector_type": "shopify",
        "default_publisher": "Iftikhar Book Depot",
        "vendor_is_author": False,
    },

    # =========================================================================
    # 4. Islamic & Spiritual Publishers
    # =========================================================================
    {
        "id": "darussalam",
        "name": "Darussalam Publishers & Distributors",
        "domain": "darussalam.pk",
        "url": "https://darussalam.pk",
        "origin_group": "user_requested",
        "category": "Islamic & Spiritual Publishers",
        "collector_type": "shopify",
        "default_publisher": "Darussalam",
        "vendor_is_author": False,
    },
    {
        "id": "zamzam",
        "name": "Zamzam Publishers",
        "domain": "zamzampublishers.com.pk",
        "url": "https://zamzampublishers.com.pk",
        "origin_group": "user_requested",
        "category": "Islamic & Spiritual Publishers",
        "collector_type": "woocommerce",
        "default_publisher": "Zamzam Publishers",
    },
    {
        "id": "maktabatulmadinah",
        "name": "Maktaba-tul-Madinah",
        "domain": "maktabatulmadinah.com",
        "url": "https://maktabatulmadinah.com",
        "origin_group": "user_requested",
        "category": "Islamic & Spiritual Publishers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Maktaba-tul-Madinah",
        "publisher_query": "Maktaba-tul-Madinah",
    },
    {
        "id": "almawrid",
        "name": "Al-Mawrid (Institute of Islamic Sciences)",
        "domain": "al-mawrid.org",
        "url": "https://www.al-mawrid.org",
        "origin_group": "user_requested",
        "category": "Islamic & Spiritual Publishers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Al-Mawrid",
        "publisher_query": "Al-Mawrid",
    },
    {
        "id": "minhaj",
        "name": "Minhaj-ul-Quran Publications",
        "domain": "minhaj.org",
        "url": "https://www.minhaj.org",
        "origin_group": "user_requested",
        "category": "Islamic & Spiritual Publishers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Minhaj-ul-Quran Publications",
        "publisher_query": "Minhaj",
    },
    {
        "id": "sultanulfaqr",
        "name": "Sultan-ul-Faqr Publications",
        "domain": "sultan-ul-faqr-publications.com",
        "url": "https://www.sultan-ul-faqr-publications.com",
        "origin_group": "user_requested",
        "category": "Islamic & Spiritual Publishers",
        "collector_type": "shopify",
        "default_publisher": "Sultan-ul-Faqr Publications",
        "vendor_is_author": False,
    },
    {
        "id": "cpsglobal",
        "name": "Centre for Peace and Spirituality (CPS)",
        "domain": "cpsglobal.org",
        "url": "https://cpsglobal.org",
        "origin_group": "user_requested",
        "category": "Islamic & Spiritual Publishers",
        "collector_type": "publisher_catalog",
        "default_publisher": "Goodword / CPS International",
        "publisher_query": "Goodword Books",
    },

    # =========================================================================
    # 5. International Exhibitors & Global Publishers Represented in Pakistan
    # =========================================================================
    {
        "id": "cambridge",
        "name": "Cambridge University Press & Assessment",
        "domain": "cambridge.org",
        "url": "https://www.cambridge.org",
        "origin_group": "user_requested",
        "category": "International Exhibitors Represented in PK",
        "collector_type": "publisher_catalog",
        "default_publisher": "Cambridge University Press",
        "publisher_query": "Cambridge University Press",
    },
    {
        "id": "mceducation",
        "name": "Marshall Cavendish Education",
        "domain": "mceducation.com",
        "url": "https://www.mceducation.com",
        "origin_group": "user_requested",
        "category": "International Exhibitors Represented in PK",
        "collector_type": "publisher_catalog",
        "default_publisher": "Marshall Cavendish Education",
        "publisher_query": "Marshall Cavendish",
    },
    {
        "id": "penguin",
        "name": "Penguin Random House (Global & UK)",
        "domain": "penguinrandomhouse.com",
        "url": "https://www.penguinrandomhouse.com",
        "origin_group": "user_requested",
        "category": "International Exhibitors Represented in PK",
        "collector_type": "publisher_catalog",
        "default_publisher": "Penguin Random House",
        "publisher_query": "Penguin",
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
    out = {"author": "", "publisher": "", "isbn": ""}
    if not raw_html:
        return out

    soup = BeautifulSoup(raw_html, "html.parser")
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
    t = clean_html_text(raw_title)
    m_by = re.match(r"^(.{4,}?)\s+[Bb][Yy]\s+([A-Z][A-Za-z.\s'’-]{2,50}?)(?:\s*\(Author\))?$", t)
    if m_by:
        return m_by.group(1).strip(" -–—"), m_by.group(2).strip()

    if " - " in t or " – " in t:
        parts = re.split(r"\s+[-–]\s+", t)
        if len(parts) >= 2:
            candidate = parts[-1].strip()
            noise_words = (
                "edition", "vol", "class", "grade", "book", "part",
                "paper", "year", "pack", "set", "local", "import", "deals"
            )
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
    limit: int = 8,
    host_override: str = "",
) -> List[Dict[str, Any]]:
    base = (host_override or site["url"]).rstrip("/")
    url = f"{base}/search/suggest.json"
    params = {
        "q": query,
        "resources[type]": "product",
        "resources[limit]": min(limit, 10),
    }
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=8.0)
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

            # If using shopify_prefixed on a multi-publisher host, verify relevance to the target imprint
            if host_override and site.get("query_prefix"):
                pref_low = site["query_prefix"].lower()
                combined_check = f"{raw_title} {vendor} {tags_str} {body_html}".lower()
                if pref_low not in combined_check and pref_low.split()[0] not in combined_check:
                    continue

            author = parsed_body["author"]
            if not author and site.get("vendor_is_author") and vendor and vendor.lower() != site["name"].lower():
                author = vendor
            if not author and inferred_author:
                author = inferred_author
            if not author:
                author = site.get("default_publisher") or "Pakistani Edition"

            publisher = parsed_body["publisher"]
            if not publisher:
                if site.get("default_publisher"):
                    publisher = site["default_publisher"]
                elif not site.get("vendor_is_author") and vendor and vendor.lower() not in ("all", "book", "books", site["id"]):
                    publisher = vendor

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

            raw_price = prod.get("price")
            price_amt: Optional[float] = None
            if raw_price is not None:
                try:
                    price_amt = float(str(raw_price).replace(",", ""))
                except ValueError:
                    price_amt = None

            prod_url = urljoin(base, prod.get("url") or "")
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
    limit: int = 8,
) -> List[Dict[str, Any]]:
    base = site["url"].rstrip("/")
    url = f"{base}/wp-json/wc/store/v1/products"
    params = {"search": query, "per_page": min(limit, 14)}
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=8.5)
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
                    price_amt = round(val, 2)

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
    limit: int = 8,
) -> List[Dict[str, Any]]:
    base = site["url"].rstrip("/")
    url = f"{base}/index.php"
    params = {"route": "product/search", "search": query}
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(url, params=params, timeout=8.5)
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
    Query Open Library and Crossref scoped to a specific publisher imprint (for institutions,
    cultural academies, and publishers with WAF-protected storefronts like OUP PK, Cambridge,
    Penguin, Marshall Cavendish, NBF, Iqbal Academy, Al-Mawrid, Minhaj, etc.).
    """
    pub_name = site.get("default_publisher") or site["name"]
    pub_query = site.get("publisher_query") or pub_name
    results: List[Dict[str, Any]] = []

    async def _from_open_library() -> None:
        try:
            ol_params = {
                "q": f'{query} "{pub_query}"',
                "limit": limit,
                "fields": "key,title,subtitle,author_name,publisher,first_publish_year,isbn,cover_i",
            }
            resp = await client.get("https://openlibrary.org/search.json", params=ol_params, timeout=8.0)
            if resp.status_code == 200:
                for doc in resp.json().get("docs") or []:
                    title = (doc.get("title") or "").strip()
                    if not title:
                        continue
                    isbns = doc.get("isbn") or []
                    i13, i10 = extract_isbn_from_strings(" ".join(isbns[:8]))
                    cover_id = doc.get("cover_i")
                    thumb = f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg" if cover_id else ""
                    key = doc.get("key") or ""
                    results.append(
                        {
                            "title": title,
                            "subtitle": (doc.get("subtitle") or "").strip(),
                            "authors": ", ".join((doc.get("author_name") or [])[:3]) or pub_name,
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
                            "source_url": f"https://openlibrary.org{key}" if key else site["url"],
                            "buy_url": site["url"],
                            "source": f"{site['name']} ({site['domain']})",
                        }
                    )
        except Exception:
            pass

    async def _from_crossref() -> None:
        try:
            cr_params = {
                "query.bibliographic": query,
                "query.publisher-name": pub_query,
                "filter": "type:monograph,type:book,type:edited-book",
                "rows": min(limit, 8),
            }
            resp = await client.get("https://api.crossref.org/works", params=cr_params, timeout=8.0)
            if resp.status_code == 200:
                items = (resp.json().get("message") or {}).get("items") or []
                for it in items:
                    pub_actual = (it.get("publisher") or "").strip()
                    if pub_query.split()[0].lower() not in pub_actual.lower():
                        continue
                    titles = it.get("title") or []
                    title = (titles[0] if titles else "").strip()
                    if not title:
                        continue
                    isbns = " ".join(str(x) for x in (it.get("ISBN") or []))
                    i13, i10 = extract_isbn_from_strings(isbns)
                    authors = [
                        f"{a.get('given', '')} {a.get('family', '')}".strip()
                        for a in (it.get("author") or [])[:3]
                    ]
                    year_parts = (
                        (it.get("published-print") or it.get("issued") or {}).get("date-parts", [[]])[0]
                    )
                    results.append(
                        {
                            "title": title,
                            "subtitle": ((it.get("subtitle") or [""])[0] or "").strip(),
                            "authors": ", ".join(x for x in authors if x) or pub_name,
                            "publisher": pub_name,
                            "published_date": str(year_parts[0]) if year_parts else "",
                            "isbn_13": i13,
                            "isbn_10": i10,
                            "price_amount": None,
                            "price_currency": "",
                            "price_display": "",
                            "description": "",
                            "categories": site["category"],
                            "page_count": None,
                            "language": "",
                            "thumbnail_url": f"https://covers.openlibrary.org/b/isbn/{i13}-M.jpg" if i13 else "",
                            "source_url": it.get("URL") or site["url"],
                            "buy_url": site["url"],
                            "source": f"{site['name']} ({site['domain']})",
                        }
                    )
        except Exception:
            pass

    await asyncio.gather(_from_open_library(), _from_crossref(), return_exceptions=True)
    return results[:limit]


async def fetch_pk_wp_html(
    client: httpx.AsyncClient,
    site: Dict[str, Any],
    query: str,
    limit: int = 6,
) -> List[Dict[str, Any]]:
    base = site["url"].rstrip("/")
    results: List[Dict[str, Any]] = []
    try:
        resp = await client.get(base, params={"s": query}, timeout=8.0)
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
        elif ctype == "shopify_prefixed":
            prefixed_q = f"{site.get('query_prefix', '')} {query}".strip()
            items = await fetch_pk_shopify(
                client,
                site,
                prefixed_q,
                max_per_site,
                host_override=site.get("shopify_host", ""),
            )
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
    max_per_site: int = 6,
) -> Tuple[List[Dict[str, Any]], List[str], int]:
    """
    Concurrently query selected (or all 54) Pakistani & regional exhibitor bookstores and publishers.
    """
    t0 = time.perf_counter()
    q = query.strip()
    if not q:
        return [], [], 0

    if site_ids:
        chosen_sites = [SITE_MAP[sid] for sid in site_ids if sid in SITE_MAP]
    else:
        chosen_sites = PAKISTANI_SITES_REGISTRY

    sem = asyncio.Semaphore(14)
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
