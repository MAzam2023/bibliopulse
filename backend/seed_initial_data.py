import asyncio
from collectors import collect_books_from_web
from database import get_stats, init_db, log_crawl, upsert_books

INITIAL_TOPICS = [
    "clean code software engineering",
    "artificial intelligence machine learning",
    "classic literature penguin",
    "science fiction dune foundation",
    "psychology economics thinking fast and slow",
]


async def main():
    init_db()
    for topic in INITIAL_TOPICS:
        records, sources, elapsed = await collect_books_from_web(topic, max_per_source=22)
        inserted, updated = upsert_books(records)
        log_crawl(topic, sources, len(records), inserted, updated, elapsed)
        print(
            f"[{topic}] Fetched={len(records)} | Inserted={inserted} | Enriched={updated} | {elapsed}ms"
        )
    stats = get_stats()
    print("\nCatalog Summary:", stats["total_books"], "books |", stats["with_price"], "with price |", stats["with_isbn"], "with ISBN |", stats["unique_publishers"], "publishers")


if __name__ == "__main__":
    asyncio.run(main())
