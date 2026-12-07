import asyncio
from pk_collectors import collect_from_pakistani_sites
from database import get_stats, init_db, log_crawl, upsert_books

PK_TOPICS = [
    "pakistan",
    "history",
    "english",
    "urdu",
    "jinnah",
    "islamic",
]


async def main():
    init_db()
    for topic in PK_TOPICS:
        records, sources, elapsed = await collect_from_pakistani_sites(topic, max_per_site=8)
        inserted, updated = upsert_books(records)
        log_crawl(f"[PK Crawl] {topic}", sources[:10], len(records), inserted, updated, elapsed)
        print(
            f"[{topic}] StoresHit={len(sources)} | Fetched={len(records)} | Inserted={inserted} | Enriched={updated} | {elapsed}ms"
        )
    s = get_stats()
    print(
        f"\nUpdated Catalog: {s['total_books']} total | {s['pakistani_books']} Pakistani | "
        f"{s['with_pkr_price']} priced in PKR | {s['with_isbn']} with ISBN | {s['unique_publishers']} publishers"
    )


if __name__ == "__main__":
    asyncio.run(main())
