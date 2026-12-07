// Serverless search & live browser collector for GitHub Pages static hosting mode

let cachedCatalog = null
const LOCAL_EXTRA_KEY = 'bibliopulse_extra_books_v1'

function loadExtraBooks() {
  try {
    const raw = localStorage.getItem(LOCAL_EXTRA_KEY)
    return raw ? JSON.parse(raw) : []
  } catch {
    return []
  }
}

function saveExtraBooks(list) {
  try {
    localStorage.setItem(LOCAL_EXTRA_KEY, JSON.stringify(list.slice(0, 400)))
  } catch {
    // ignore storage quota errors
  }
}

export async function getStaticCatalog() {
  if (!cachedCatalog) {
    const res = await fetch('./static-data/catalog.json')
    if (!res.ok) throw new Error('Failed to load static catalog')
    cachedCatalog = await res.json()
  }
  const extra = loadExtraBooks()
  const allBooks = extra.length ? [...extra, ...cachedCatalog.books] : cachedCatalog.books
  return {
    books: allBooks,
    pk_sites: cachedCatalog.pk_sites,
    stats: {
      ...cachedCatalog.stats,
      total_books: allBooks.length,
    },
  }
}

export async function searchStaticCatalog(params) {
  const { books } = await getStaticCatalog()
  const q = (params.get('q') || '').trim().toLowerCase()
  const field = params.get('field') || 'all'
  const origin = params.get('origin') || ''
  const titleF = (params.get('title') || '').trim().toLowerCase()
  const authorF = (params.get('author') || '').trim().toLowerCase()
  const pubF = (params.get('publisher') || '').trim().toLowerCase()
  const isbnF = (params.get('isbn') || '').replace(/[^0-9xX]/g, '').toUpperCase()
  const minP = params.get('min_price') ? parseFloat(params.get('min_price')) : null
  const maxP = params.get('max_price') ? parseFloat(params.get('max_price')) : null
  const currency = (params.get('currency') || '').toUpperCase()
  const hasPrice = params.get('has_price') === 'true'
  const hasIsbn = params.get('has_isbn') === 'true'
  const sourceF = (params.get('source') || '').trim().toLowerCase()
  const sortBy = params.get('sort_by') || 'relevance'
  const limit = parseInt(params.get('limit') || '48', 10)
  const offset = parseInt(params.get('offset') || '0', 10)

  const qIsbn = q.replace(/[\s-]/g, '').toUpperCase()
  const isIsbnQuery = /^[0-9]{9}[0-9X]$|^97[89][0-9]{10}$/.test(qIsbn)
  const qTokens = isIsbnQuery ? [qIsbn.toLowerCase()] : q.split(/\s+/).filter(Boolean)

  const scored = []

  for (const b of books) {
    const isPk = (b.sources || '').includes('(') || b.price_currency === 'PKR'
    if (origin === 'pakistan' && !isPk) continue
    if (origin === 'global' && isPk) continue

    if (titleF && !`${b.title || ''} ${b.subtitle || ''}`.toLowerCase().includes(titleF)) continue
    if (authorF && !(b.authors || '').toLowerCase().includes(authorF)) continue
    if (pubF && !(b.publisher || '').toLowerCase().includes(pubF)) continue
    if (isbnF) {
      const bi = `${b.isbn_13 || ''} ${b.isbn_10 || ''}`.toUpperCase()
      if (!bi.includes(isbnF)) continue
    }
    if (currency && (b.price_currency || '').toUpperCase() !== currency) continue
    if (minP !== null && (b.price_amount === null || b.price_amount === undefined || b.price_amount < minP)) continue
    if (maxP !== null && (b.price_amount === null || b.price_amount === undefined || b.price_amount > maxP)) continue
    if (hasPrice && (b.price_amount === null || b.price_amount === undefined)) continue
    if (hasIsbn && !b.isbn_13 && !b.isbn_10) continue
    if (sourceF && !(b.sources || '').toLowerCase().includes(sourceF)) continue

    let score = 0
    if (qTokens.length > 0) {
      const hayMap = {
        title: `${b.title || ''} ${b.subtitle || ''}`.toLowerCase(),
        author: (b.authors || '').toLowerCase(),
        publisher: (b.publisher || '').toLowerCase(),
        isbn: `${b.isbn_13 || ''} ${b.isbn_10 || ''}`.toLowerCase(),
        price: (b.price_display || '').toLowerCase(),
      }
      const fullHay = `${hayMap.title} ${hayMap.author} ${hayMap.publisher} ${hayMap.isbn} ${hayMap.price} ${(b.categories || '').toLowerCase()}`
      const targetHay = field !== 'all' && hayMap[field] !== undefined ? hayMap[field] : fullHay

      let matchedAll = true
      for (const tok of qTokens) {
        if (!targetHay.includes(tok)) {
          matchedAll = false
          break
        }
        if (hayMap.title.includes(tok)) score += 10
        if (hayMap.isbn.includes(tok)) score += 14
        if (hayMap.author.includes(tok)) score += 7
        if (hayMap.publisher.includes(tok)) score += 5
      }
      if (!matchedAll) continue
    }

    if (b.price_currency === 'PKR') score += 3
    if (b.price_amount != null) score += 2
    if (b.isbn_13) score += 2
    scored.push({ book: b, score })
  }

  scored.sort((a, b) => {
    if (sortBy === 'price_asc') {
      const pa = a.book.price_amount ?? Number.POSITIVE_INFINITY
      const pb = b.book.price_amount ?? Number.POSITIVE_INFINITY
      return pa - pb
    }
    if (sortBy === 'price_desc') {
      const pa = a.book.price_amount ?? -1
      const pb = b.book.price_amount ?? -1
      return pb - pa
    }
    if (sortBy === 'title_asc') {
      return (a.book.title || '').localeCompare(b.book.title || '')
    }
    if (sortBy === 'newest') {
      return (b.book.id || 0) - (a.book.id || 0)
    }
    return b.score - a.score
  })

  return {
    total: scored.length,
    limit,
    offset,
    items: scored.slice(offset, offset + limit).map((s) => s.book),
  }
}

export async function crawlBrowserLive(rawQuery) {
  const q = rawQuery.trim()
  if (!q) return null
  const t0 = performance.now()
  const collected = []
  const sourcesUsed = []

  // 1. Open Library CORS API (ISBNs & Publishers)
  const olPromise = fetch(
    `https://openlibrary.org/search.json?q=${encodeURIComponent(q)}&limit=15&fields=key,title,subtitle,author_name,publisher,first_publish_year,isbn,cover_i`
  )
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (!data?.docs?.length) return
      sourcesUsed.push('Open Library')
      for (const doc of data.docs) {
        if (!doc.title) continue
        const isbns = doc.isbn || []
        const i13 = isbns.find((i) => /^97[89]\d{10}$/.test(i.replace(/-/g, '')))?.replace(/-/g, '') || ''
        const i10 = isbns.find((i) => /^\d{9}[\dXx]$/.test(i.replace(/-/g, '')))?.replace(/-/g, '') || ''
        collected.push({
          id: Date.now() + Math.floor(Math.random() * 100000),
          title: doc.title,
          subtitle: doc.subtitle || '',
          authors: (doc.author_name || []).slice(0, 3).join(', ') || 'Unknown Author',
          publisher: (doc.publisher || [])[0] || '',
          published_date: String(doc.first_publish_year || ''),
          isbn_13: i13,
          isbn_10: i10,
          price_amount: null,
          price_currency: '',
          price_display: '',
          description: '',
          categories: '',
          thumbnail_url: doc.cover_i ? `https://covers.openlibrary.org/b/id/${doc.cover_i}-M.jpg` : '',
          source_url: doc.key ? `https://openlibrary.org${doc.key}` : '',
          buy_url: doc.key ? `https://openlibrary.org${doc.key}` : '',
          sources: 'Open Library',
        })
      }
    })
    .catch(() => {})

  // 2. Crossref Books CORS API (Official Publishers & ISBNs)
  const crPromise = fetch(
    `https://api.crossref.org/works?query.bibliographic=${encodeURIComponent(q)}&filter=type:monograph,type:book&rows=12`
  )
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      const items = data?.message?.items || []
      if (!items.length) return
      sourcesUsed.push('Crossref Books')
      for (const it of items) {
        const title = (it.title || [])[0]
        if (!title) continue
        const rawIsbns = (it.ISBN || []).map((x) => String(x).replace(/[^0-9Xx]/g, ''))
        const i13 = rawIsbns.find((x) => x.length === 13) || ''
        const authors = (it.author || [])
          .slice(0, 3)
          .map((a) => `${a.given || ''} ${a.family || ''}`.trim())
          .filter(Boolean)
          .join(', ')
        collected.push({
          id: Date.now() + Math.floor(Math.random() * 100000),
          title,
          subtitle: (it.subtitle || [])[0] || '',
          authors: authors || 'Unknown Author',
          publisher: it.publisher || '',
          published_date: String(it['published-print']?.['date-parts']?.[0]?.[0] || ''),
          isbn_13: i13,
          isbn_10: '',
          price_amount: null,
          price_currency: '',
          price_display: '',
          description: '',
          categories: '',
          thumbnail_url: i13 ? `https://covers.openlibrary.org/b/isbn/${i13}-M.jpg` : '',
          source_url: it.URL || '',
          buy_url: it.URL || '',
          sources: 'Crossref Books',
        })
      }
    })
    .catch(() => {})

  // 3. Apple Books Store CORS API (Retail USD Prices & Covers)
  const abPromise = fetch(
    `https://itunes.apple.com/search?term=${encodeURIComponent(q)}&media=ebook&entity=ebook&country=US&limit=15`
  )
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      const items = data?.results || []
      if (!items.length) return
      sourcesUsed.push('Apple Books')
      for (const item of items) {
        if (!item.trackName) continue
        const rawArt = item.artworkUrl100 || ''
        const m13 = rawArt.match(/(97[89]\d{10})/)
        const price = item.price ?? null
        collected.push({
          id: Date.now() + Math.floor(Math.random() * 100000),
          title: item.trackName,
          subtitle: '',
          authors: item.artistName || 'Unknown Author',
          publisher: '',
          published_date: (item.releaseDate || '').slice(0, 10),
          isbn_13: m13 ? m13[1] : '',
          isbn_10: '',
          price_amount: price,
          price_currency: 'USD',
          price_display: item.formattedPrice || (price != null ? `$${Number(price).toFixed(2)}` : ''),
          description: (item.description || '').replace(/<[^>]+>/g, ' ').slice(0, 360),
          categories: (item.genres || []).join(', '),
          thumbnail_url: rawArt.replace('100x100bb', '400x400bb'),
          source_url: item.trackViewUrl || '',
          buy_url: item.trackViewUrl || '',
          sources: 'Apple Books',
        })
      }
    })
    .catch(() => {})

  await Promise.all([olPromise, crPromise, abPromise])

  const existingExtra = loadExtraBooks()
  const { books: baseBooks } = await getStaticCatalog()
  const seenKeys = new Set(
    baseBooks.map((b) => b.isbn_13 || `${(b.title || '').toLowerCase()}::${(b.authors || '').toLowerCase()}`)
  )
  let inserted = 0
  const newExtras = [...existingExtra]
  for (const item of collected) {
    const k = item.isbn_13 || `${item.title.toLowerCase()}::${item.authors.toLowerCase()}`
    if (!seenKeys.has(k)) {
      seenKeys.add(k)
      newExtras.unshift(item)
      inserted++
    }
  }
  saveExtraBooks(newExtras)

  return {
    triggered: true,
    query: q,
    fetched_count: collected.length,
    inserted_count: inserted,
    updated_count: 0,
    duration_ms: Math.round(performance.now() - t0),
    sources_used: sourcesUsed.length ? sourcesUsed : ['Browser Direct Search'],
  }
}
