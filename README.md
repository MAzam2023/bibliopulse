# BiblioPulse — Pakistani & Global Book Search Engine

A full-stack hybrid Book Search Engine that crawls **24 Pakistani Bookstores & Publishers** alongside global book catalogs, merges records across sources, and indexes them into a fast local **SQLite FTS5** search database.

## Searchable & Filterable Fields
- **Book Name** (Title & Subtitle)
- **Author Name**
- **Publisher Name**
- **Price & Currency** (`PKR` & `USD` exact text search, currency filter, numeric min/max range filter, and price sorting)
- **ISBN Number** (`ISBN-13` including Pakistani `978-969-...` editions and `ISBN-10`, with or without hyphens, when available)

## 24 Integrated Pakistani Bookstores & Publishers

### Specified Pakistani Bookstores & Publishers (13)
1. **Liberty Books** (`libertybooks.com`)
2. **Paramount Books** (`paramountbooks.com.pk`)
3. **Oxford University Press Pakistan** (`oup.com.pk`)
4. **Sang-e-Meel Publications** (`sangemeel.shop`)
5. **Ferozsons** (`ferozsons.com.pk`)
6. **Folio Books** (`foliobooks.pk`)
7. **Darussalam Pakistan** (`darussalam.pk`)
8. **Gaba Educational Books** (`gabaedu.com`)
9. **AFAQ Education** (`afaq.edu.pk`)
10. **World Times Publications / JWT** (`worldtimespublications.com`)
11. **Auraq Publications** (`auraqpublications.com`)
12. **Caravan Book House** (`caravanbookhouse.com`)
13. **Papercraft Publishers** (`papercraftpublishers.com`)

### Additional Pakistani Origin Bookstores & Publishers Added (11)
14. **Vanguard Books** (`vanguardbooks.com`) — South Asian History, Politics & Law
15. **KitaabNow Pakistan** (`kitaabnow.com`) — Academic & Imported Books with ISBNs
16. **Dogar Brothers Publishers** (`dogar.com.pk`) — CSS / PMS / MDCAT / ECAT Exam Prep
17. **Ilmi Book House / Ilmi Kitab Khana** (`ilmibookhouse.com`) — College & University Textbooks
18. **CBPBook Pakistan** (`cbpbook.com`) — Multi-Publisher Academic & Board Exam Store
19. **Online Book Shop Pakistan** (`onlinebookshop.pk`) — Law, CSS & University Textbooks
20. **StudentStore.pk** (`studentstore.pk`) — Student & General Bookstore
21. **Books Turner Pakistan** (`booksturner.pk`) — Urdu Novels & Fiction Bookstore
22. **Iftikhar Book Depot** (`iftikharbookdepot.com`) — Urdu Bazar Lahore Textbooks & Guides
23. **Book Mart Pakistan** (`bookmart.com.pk`) — Children's, School & General Bookstore
24. **Readings Pakistan** (`readings.com.pk`) — Lahore Mega Bookstore & Publisher

## Global Metadata & ISBN Catalogs
- **Open Library API** — ISBN-10/13 identifiers & publisher records
- **Apple Books Store API** — Global USD retail pricing & embedded ISBN-13 cover extraction
- **Crossref Books API** — Commercial & academic publisher editions and ISBNs
- **Google Books API** — Metadata & regional books (optional `GOOGLE_BOOKS_API_KEY`)
- **Web Bookstore URL Scraper** — Extracts `schema.org/Book` JSON-LD and HTML catalog cards from any URL

## Quick Start (Windows PowerShell)
Run `.\start-dev.ps1` or start manually:
```powershell
# Backend (Port 8000)
cd C:\Users\Admin\.gemini\antigravity\scratch\book-search-engine\backend
.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload

# Frontend (Port 5173)
cd C:\Users\Admin\.gemini\antigravity\scratch\book-search-engine\frontend
npm run dev
```
