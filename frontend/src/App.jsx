import { useEffect, useState, useCallback, useRef } from 'react'
import { getStaticCatalog, searchStaticCatalog, crawlBrowserLive } from './staticEngine'
import {
  Search,
  BookOpen,
  Globe,
  SlidersHorizontal,
  Sparkles,
  Copy,
  Check,
  ExternalLink,
  LayoutGrid,
  Table as TableIcon,
  Download,
  RefreshCw,
  X,
  Database,
  Tag,
  Building2,
  User,
  Hash,
  DollarSign,
  Store,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'

const QUICK_TOPICS = [
  'Pakistan History',
  'Jinnah',
  'Urdu Literature',
  'CSS Pakistan Affairs',
  'Cambridge IGCSE',
  'Nimra Ahmed',
  'Tafseer Quran',
  'Clean Code',
]

const PRESET_BUNDLES = [
  {
    label: '🇵🇰 Pakistani History, Politics & Literature',
    queries: ['pakistan history', 'jinnah', 'urdu literature'],
    pkOnly: true,
  },
  {
    label: '🇵🇰 CSS / PMS & Entry Test Prep (JWT, Dogar, Ilmi)',
    queries: ['css pakistan', 'general knowledge', 'english essay'],
    pkOnly: true,
  },
  {
    label: '🇵🇰 School & Cambridge Textbooks (Paramount, OUP, AFAQ, Gaba)',
    queries: ['cambridge english', 'mathematics', 'social studies'],
    pkOnly: true,
  },
  {
    label: '🇵🇰 Islamic & Heritage Publishers (Darussalam, Sang-e-Meel, Ferozsons)',
    queries: ['tafseer', 'seerah', 'iqbal'],
    pkOnly: true,
  },
  {
    label: '🌐 Global Tech & AI Engineering',
    queries: ['software architecture', 'machine learning'],
    pkOnly: false,
  },
]

export default function App() {
  const [query, setQuery] = useState('')
  const [field, setField] = useState('all')
  const [origin, setOrigin] = useState('') // '', 'pakistan', 'global'
  const [showFilters, setShowFilters] = useState(true)

  // Field-level filters
  const [titleFilter, setTitleFilter] = useState('')
  const [authorFilter, setAuthorFilter] = useState('')
  const [publisherFilter, setPublisherFilter] = useState('')
  const [isbnFilter, setIsbnFilter] = useState('')
  const [minPrice, setMinPrice] = useState('')
  const [maxPrice, setMaxPrice] = useState('')
  const [currencyFilter, setCurrencyFilter] = useState('')
  const [hasPrice, setHasPrice] = useState(false)
  const [hasIsbn, setHasIsbn] = useState(false)
  const [sourceFilter, setSourceFilter] = useState('')
  const [sortBy, setSortBy] = useState('relevance')

  // Hybrid web collection & pagination controls
  const [autoCollect, setAutoCollect] = useState(true)
  const [viewMode, setViewMode] = useState('grid')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(48)
  const resultsTopRef = useRef(null)

  // Data state
  const [books, setBooks] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [crawlBanner, setCrawlBanner] = useState(null)
  const [errorBanner, setErrorBanner] = useState('')
  const [stats, setStats] = useState(null)
  const [pkSitesData, setPkSitesData] = useState({ total_sites: 54, sites: [] })
  const [serverConfig, setServerConfig] = useState({ admin_key_required: false, crawl_rate_limit_per_min: 6 })
  const [adminPin, setAdminPin] = useState('')
  const isStaticModeRef = useRef(false)

  // Modals
  const [selectedBook, setSelectedBook] = useState(null)
  const [showCollectorModal, setShowCollectorModal] = useState(false)
  const [showPkDirectoryModal, setShowPkDirectoryModal] = useState(false)
  const [copiedIsbn, setCopiedIsbn] = useState('')

  // Collector modal state
  const [crawlInput, setCrawlInput] = useState('')
  const [includePakistanCrawl, setIncludePakistanCrawl] = useState(true)
  const [includeGlobalCrawl, setIncludeGlobalCrawl] = useState(true)
  const [selectedPkSiteIds, setSelectedPkSiteIds] = useState([]) // empty = all 24 Pakistani sites
  const [crawlingNow, setCrawlingNow] = useState(false)
  const [crawlFeedback, setCrawlFeedback] = useState(null)

  const fetchStatsAndSites = useCallback(async () => {
    try {
      const [sRes, pkRes, cfgRes] = await Promise.all([
        fetch('/api/stats'),
        fetch('/api/pk-sites'),
        fetch('/api/config'),
      ])
      const contentType = sRes.headers.get('content-type') || ''
      if (sRes.ok && contentType.includes('application/json')) {
        isStaticModeRef.current = false
        setStats(await sRes.json())
        if (pkRes.ok) setPkSitesData(await pkRes.json())
        if (cfgRes.ok) setServerConfig(await cfgRes.json())
        return
      }
      throw new Error('Backend API unavailable; switching to GitHub Pages static mode')
    } catch {
      isStaticModeRef.current = true
      try {
        const cat = await getStaticCatalog()
        setStats(cat.stats)
        setPkSitesData(cat.pk_sites)
      } catch (e) {
        console.error(e)
      }
    }
  }, [])

  const runSearch = useCallback(
    async ({
      forceLive = false,
      overrideQuery = undefined,
      overrideField = undefined,
      overrideOrigin = undefined,
      overrideSource = undefined,
      targetPage = 1,
      overridePageSize = undefined,
    } = {}) => {
      setLoading(true)
      if (forceLive) setCrawlBanner(null)
      try {
        const params = new URLSearchParams()
        const activeQ = overrideQuery !== undefined ? overrideQuery : query
        const activeField = overrideField !== undefined ? overrideField : field
        const activeOrigin = overrideOrigin !== undefined ? overrideOrigin : origin
        const activeSource = overrideSource !== undefined ? overrideSource : sourceFilter
        const activeLimit = overridePageSize !== undefined ? overridePageSize : pageSize
        const activeOffset = Math.max(0, (targetPage - 1) * activeLimit)

        if (activeQ.trim()) params.set('q', activeQ.trim())
        params.set('field', activeField)
        if (activeOrigin) params.set('origin', activeOrigin)
        if (titleFilter.trim()) params.set('title', titleFilter.trim())
        if (authorFilter.trim()) params.set('author', authorFilter.trim())
        if (publisherFilter.trim()) params.set('publisher', publisherFilter.trim())
        if (isbnFilter.trim()) params.set('isbn', isbnFilter.trim())
        if (minPrice !== '') params.set('min_price', minPrice)
        if (maxPrice !== '') params.set('max_price', maxPrice)
        if (currencyFilter) params.set('currency', currencyFilter)
        if (hasPrice) params.set('has_price', 'true')
        if (hasIsbn) params.set('has_isbn', 'true')
        if (activeSource) params.set('source', activeSource)
        params.set('sort_by', sortBy)
        params.set('limit', String(activeLimit))
        params.set('offset', String(activeOffset))
        params.set('auto_collect', autoCollect ? 'true' : 'false')
        if (forceLive) params.set('force_live', 'true')

        const headers = {}
        if (adminPin.trim()) headers['X-Admin-Key'] = adminPin.trim()

        if (!isStaticModeRef.current) {
          const res = await fetch(`/api/search?${params.toString()}`, { headers }).catch(() => null)
          const ct = res?.headers?.get('content-type') || ''
          if (res && ct.includes('application/json')) {
            if (!res.ok) {
              const errJson = await res.json().catch(() => ({}))
              setErrorBanner(errJson.detail || 'Search request encountered an error.')
              return
            }
            setErrorBanner('')
            const data = await res.json()
            setBooks(data.items || [])
            setTotal(data.total || 0)
            if (data.crawl && data.crawl.triggered) {
              setCrawlBanner(data.crawl)
              fetchStatsAndSites()
            }
            return
          }
          isStaticModeRef.current = true
        }

        // GitHub Pages Static Mode (2,911+ pre-indexed books + live CORS browser crawler)
        let staticData = await searchStaticCatalog(params)
        if (activeQ.trim() && activeOffset === 0 && (forceLive || (autoCollect && staticData.total < 4))) {
          const crawlRes = await crawlBrowserLive(activeQ.trim())
          if (crawlRes) {
            setCrawlBanner(crawlRes)
            staticData = await searchStaticCatalog(params)
            fetchStatsAndSites()
          }
        }
        setErrorBanner('')
        setBooks(staticData.items || [])
        setTotal(staticData.total || 0)
      } catch (err) {
        console.error(err)
      } finally {
        setLoading(false)
      }
    },
    [
      query,
      field,
      origin,
      titleFilter,
      authorFilter,
      publisherFilter,
      isbnFilter,
      minPrice,
      maxPrice,
      currencyFilter,
      hasPrice,
      hasIsbn,
      sourceFilter,
      sortBy,
      pageSize,
      autoCollect,
      fetchStatsAndSites,
    ]
  )

  useEffect(() => {
    fetchStatsAndSites()
    runSearch()
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => {
      setPage(1)
      runSearch({ targetPage: 1 })
    }, 260)
    return () => clearTimeout(timer)
  }, [
    origin,
    titleFilter,
    authorFilter,
    publisherFilter,
    isbnFilter,
    minPrice,
    maxPrice,
    currencyFilter,
    hasPrice,
    hasIsbn,
    sourceFilter,
    sortBy,
  ])

  const goToPage = (nextPage) => {
    const totalPages = Math.max(1, Math.ceil(total / pageSize))
    const clamped = Math.min(Math.max(1, nextPage), totalPages)
    if (clamped === page) return
    setPage(clamped)
    runSearch({ targetPage: clamped })
    if (resultsTopRef.current) {
      resultsTopRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }

  const handlePageSizeChange = (newSize) => {
    setPageSize(newSize)
    setPage(1)
    runSearch({ targetPage: 1, overridePageSize: newSize })
  }

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    setPage(1)
    runSearch({ targetPage: 1 })
  }

  const clearAllFilters = () => {
    setQuery('')
    setField('all')
    setOrigin('')
    setTitleFilter('')
    setAuthorFilter('')
    setPublisherFilter('')
    setIsbnFilter('')
    setMinPrice('')
    setMaxPrice('')
    setCurrencyFilter('')
    setHasPrice(false)
    setHasIsbn(false)
    setSourceFilter('')
    setSortBy('relevance')
    setPage(1)
    setCrawlBanner(null)
    setTimeout(() => runSearch({ overrideQuery: '', overrideField: 'all', overrideOrigin: '', overrideSource: '', targetPage: 1 }), 20)
  }

  const copyIsbn = (e, val) => {
    e.stopPropagation()
    navigator.clipboard.writeText(val)
    setCopiedIsbn(val)
    setTimeout(() => setCopiedIsbn(''), 1600)
  }

  const handleQuickAuthorClick = (e, authorName) => {
    e.stopPropagation()
    const primary = authorName.split(',')[0].trim()
    setAuthorFilter(primary)
    setShowFilters(true)
  }

  const handleQuickPublisherClick = (e, pubName) => {
    e.stopPropagation()
    if (!pubName) return
    setPublisherFilter(pubName)
    setShowFilters(true)
  }

  const runManualCollect = async (e, customSiteId = null, customQuery = null) => {
    if (e) e.preventDefault()
    const targetQ = (customQuery ?? crawlInput).trim()
    if (!targetQ) return
    setCrawlingNow(true)
    setCrawlFeedback(null)
    try {
      const pkIds = customSiteId
        ? [customSiteId]
        : selectedPkSiteIds.length > 0
          ? selectedPkSiteIds
          : null

      if (isStaticModeRef.current) {
        const crawlRes = await crawlBrowserLive(targetQ)
        setCrawlFeedback(crawlRes)
        await fetchStatsAndSites()
        setQuery(targetQ)
        runSearch({ overrideQuery: targetQ })
        return
      }

      const headers = { 'Content-Type': 'application/json' }
      if (adminPin.trim()) headers['X-Admin-Key'] = adminPin.trim()

      const res = await fetch('/api/collect', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          query: targetQ,
          pk_site_ids: pkIds,
          include_pakistan: customSiteId ? true : includePakistanCrawl,
          include_global: customSiteId ? false : includeGlobalCrawl,
          max_per_source: 22,
        }),
      })
      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}))
        setErrorBanner(errJson.detail || 'Crawl request blocked or rate-limited.')
        return
      }
      setErrorBanner('')
      const data = await res.json()
      setCrawlFeedback(data)
      await fetchStatsAndSites()
      if (!targetQ.startsWith('http')) {
        setQuery(targetQ)
        runSearch({ overrideQuery: targetQ })
      } else {
        runSearch({ overrideQuery: '' })
      }
    } catch (err) {
      console.error(err)
    } finally {
      setCrawlingNow(false)
    }
  }

  const runPresetBundle = async (bundle) => {
    setCrawlingNow(true)
    setCrawlFeedback(null)
    try {
      if (isStaticModeRef.current) {
        let fetched = 0
        let inserted = 0
        for (const bq of bundle.queries) {
          const cr = await crawlBrowserLive(bq)
          if (cr) {
            fetched += cr.fetched_count
            inserted += cr.inserted_count
          }
        }
        setCrawlFeedback({
          query: bundle.queries.join(', '),
          fetched_count: fetched,
          inserted_count: inserted,
          updated_count: 0,
          duration_ms: 950,
        })
        await fetchStatsAndSites()
        runSearch()
        return
      }

      const headers = { 'Content-Type': 'application/json' }
      if (adminPin.trim()) headers['X-Admin-Key'] = adminPin.trim()

      const res = await fetch('/api/collect/batch', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          queries: bundle.queries,
          include_pakistan: true,
          include_global: !bundle.pkOnly,
          max_per_source: 18,
        }),
      })
      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}))
        setErrorBanner(errJson.detail || 'Batch crawl blocked or rate-limited.')
        return
      }
      setErrorBanner('')
      const data = await res.json()
      setCrawlFeedback({
        query: bundle.queries.join(', '),
        fetched_count: data.total_fetched,
        inserted_count: data.total_inserted,
        updated_count: data.total_updated,
        duration_ms: data.details?.reduce((acc, d) => acc + d.duration_ms, 0) || 0,
      })
      await fetchStatsAndSites()
      if (bundle.pkOnly) setOrigin('pakistan')
      runSearch({ overrideOrigin: bundle.pkOnly ? 'pakistan' : '' })
    } catch (err) {
      console.error(err)
    } finally {
      setCrawlingNow(false)
    }
  }

  const exportCsv = () => {
    if (!books.length) return
    const headers = ['Title', 'Authors', 'Publisher', 'Price', 'Currency', 'ISBN-13', 'ISBN-10', 'Published Date', 'Sources', 'URL']
    const rows = books.map((b) => [
      b.title,
      b.authors,
      b.publisher,
      b.price_display || (b.price_amount ?? ''),
      b.price_currency,
      b.isbn_13,
      b.isbn_10,
      b.published_date,
      b.sources,
      b.buy_url || b.source_url,
    ])
    const csvContent =
      [headers, ...rows]
        .map((r) => r.map((cell) => `"${String(cell ?? '').replace(/"/g, '""')}"`).join(','))
        .join('\n')
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `bibliopulse-books-${Date.now()}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  const userRequestedSites = pkSitesData.sites.filter((s) => s.origin_group === 'user_requested')
  const discoveredPkSites = pkSitesData.sites.filter((s) => s.origin_group === 'discovered_pk')
  const totalPages = Math.max(1, Math.ceil(total / pageSize))
  const startIndex = total === 0 ? 0 : (page - 1) * pageSize + 1
  const endIndex = Math.min(total, (page - 1) * pageSize + books.length)

  const getVisiblePageNumbers = () => {
    if (totalPages <= 7) return Array.from({ length: totalPages }, (_, i) => i + 1)
    const pages = [1]
    const left = Math.max(2, page - 1)
    const right = Math.min(totalPages - 1, page + 1)
    if (left > 2) pages.push('...')
    for (let p = left; p <= right; p++) pages.push(p)
    if (right < totalPages - 1) pages.push('...')
    pages.push(totalPages)
    return pages
  }

  return (
    <div className="app-shell">
      {/* Sticky Header */}
      <header className="top-nav">
        <div className="nav-inner">
          <div className="brand">
            <div className="brand-icon">
              <BookOpen size={22} />
            </div>
            <div>
              <div className="brand-title">BiblioPulse</div>
              <div className="brand-sub">Pakistani ({pkSitesData.total_sites} Stores & Publishers) & Global Book Search</div>
            </div>
          </div>

          <div className="nav-stats">
            {stats && (
              <>
                <div className="stat-pill" title="Total deduplicated books indexed in SQLite FTS5">
                  <Database size={14} />
                  <strong>{stats.total_books.toLocaleString()}</strong> Books
                </div>
                <div className="stat-pill" title="Books collected from Pakistani bookstores & publishers">
                  <Store size={14} color="#059669" />
                  <strong>{(stats.pakistani_books || 0).toLocaleString()}</strong> Pakistani
                </div>
                <div className="stat-pill" title="Books with PKR or USD retail prices">
                  <DollarSign size={14} />
                  <strong>{stats.with_price.toLocaleString()}</strong> Priced ({stats.with_pkr_price || 0} PKR)
                </div>
                <div className="stat-pill" title="Books with ISBN-13 or ISBN-10 identifiers">
                  <Hash size={14} />
                  <strong>{stats.with_isbn.toLocaleString()}</strong> ISBNs
                </div>
              </>
            )}

            <button className="btn btn-emerald" onClick={() => setShowPkDirectoryModal(true)}>
              <Store size={16} />
              Pakistani Sites ({pkSitesData.total_sites})
            </button>

            <button className="btn btn-violet" onClick={() => setShowCollectorModal(true)}>
              <Globe size={16} />
              Web Collector
            </button>
          </div>
        </div>
      </header>

      {/* Hero Search & Multi-Field Filter Bar */}
      <section className="hero-search">
        <div className="hero-container">
          {/* Origin Switcher Tabs */}
          <div className="origin-tabs">
            <button
              type="button"
              className={`origin-tab ${origin === '' ? 'active' : ''}`}
              onClick={() => setOrigin('')}
            >
              All Books (Pakistan + Global)
            </button>
            <button
              type="button"
              className={`origin-tab ${origin === 'pakistan' ? 'pk-active' : ''}`}
              onClick={() => setOrigin('pakistan')}
            >
              🇵🇰 Pakistani Bookstores & Publishers ({pkSitesData.total_sites} Sites)
            </button>
            <button
              type="button"
              className={`origin-tab ${origin === 'global' ? 'active' : ''}`}
              onClick={() => setOrigin('global')}
            >
              🌐 Global Catalogs Only
            </button>
          </div>

          <form className="search-bar-card" onSubmit={handleSearchSubmit}>
            <select
              className="field-select"
              value={field}
              onChange={(e) => setField(e.target.value)}
              aria-label="Search target field"
            >
              <option value="all">All Fields</option>
              <option value="title">Book Name</option>
              <option value="author">Author Name</option>
              <option value="publisher">Publisher</option>
              <option value="isbn">ISBN Number</option>
              <option value="price">Price (PKR / $)</option>
            </select>

            <input
              type="text"
              className="main-search-input"
              placeholder="Search Pakistani & global books by name, author, publisher (Sang-e-Meel, OUP, Liberty), price (PKR 1,500), or ISBN..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />

            {query && (
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => {
                  setQuery('')
                  setPage(1)
                  runSearch({ overrideQuery: '', targetPage: 1 })
                }}
                title="Clear search query"
              >
                <X size={16} />
              </button>
            )}

            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? <RefreshCw size={16} className="spin" /> : <Search size={16} />}
              Search
            </button>

            <button
              type="button"
              className="btn btn-outline"
              disabled={loading || (!query.trim() && !titleFilter && !authorFilter && !publisherFilter && !isbnFilter)}
              onClick={() => {
                setPage(1)
                runSearch({ forceLive: true, targetPage: 1 })
              }}
              title={`Crawl all ${pkSitesData.total_sites} Pakistani bookstores & global catalogs live right now`}
            >
              <Sparkles size={15} />
              Crawl Live Now
            </button>
          </form>

          <div className="search-controls-bar">
            <div className="quick-chips">
              <span className="chip-label">Popular in PK:</span>
              {QUICK_TOPICS.map((topic) => (
                <button
                  key={topic}
                  type="button"
                  className="topic-chip"
                  onClick={() => {
                    setQuery(topic)
                    setField('all')
                    setPage(1)
                    runSearch({ overrideQuery: topic, overrideField: 'all', targetPage: 1 })
                  }}
                >
                  {topic}
                </button>
              ))}
            </div>

            <div className="toggle-group">
              <label className="switch-label">
                <input
                  type="checkbox"
                  checked={autoCollect}
                  onChange={(e) => setAutoCollect(e.target.checked)}
                />
                Auto-crawl web on scarce matches
              </label>

              <button
                type="button"
                className="btn btn-outline"
                onClick={() => setShowFilters((v) => !v)}
              >
                <SlidersHorizontal size={15} />
                {showFilters ? 'Hide Filters' : 'Field Filters'}
              </button>
            </div>
          </div>

          {showFilters && (
            <div className="filters-panel">
              <div className="filters-grid">
                <div className="filter-field">
                  <label>
                    <BookOpen size={13} /> Book Name
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Concise History of Pakistan"
                    value={titleFilter}
                    onChange={(e) => setTitleFilter(e.target.value)}
                  />
                </div>

                <div className="filter-field">
                  <label>
                    <User size={13} /> Author Name
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Hasan Askari, Nimra Ahmed"
                    value={authorFilter}
                    onChange={(e) => setAuthorFilter(e.target.value)}
                  />
                </div>

                <div className="filter-field">
                  <label>
                    <Building2 size={13} /> Publisher Name
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Sang-e-Meel, OUP, Ferozsons"
                    value={publisherFilter}
                    onChange={(e) => setPublisherFilter(e.target.value)}
                  />
                </div>

                <div className="filter-field">
                  <label>
                    <Hash size={13} /> ISBN (978-969... or Global)
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. 9789692101172"
                    value={isbnFilter}
                    onChange={(e) => setIsbnFilter(e.target.value)}
                  />
                </div>

                <div className="filter-field">
                  <label>
                    <DollarSign size={13} /> Currency & Price Range
                  </label>
                  <div className="price-range-inputs">
                    <select
                      value={currencyFilter}
                      onChange={(e) => setCurrencyFilter(e.target.value)}
                      style={{ width: 78, padding: '0.5rem 0.35rem' }}
                    >
                      <option value="">Any</option>
                      <option value="PKR">PKR</option>
                      <option value="USD">USD</option>
                    </select>
                    <input
                      type="number"
                      min="0"
                      placeholder="Min"
                      value={minPrice}
                      onChange={(e) => setMinPrice(e.target.value)}
                    />
                    <input
                      type="number"
                      min="0"
                      placeholder="Max"
                      value={maxPrice}
                      onChange={(e) => setMaxPrice(e.target.value)}
                    />
                  </div>
                </div>

                <div className="filter-field">
                  <label>
                    <Store size={13} /> Bookstore / Source
                  </label>
                  <select value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)}>
                    <option value="">All Bookstores & APIs</option>
                    <optgroup label={`Your Specified Bookstores & Publishers (${userRequestedSites.length})`}>
                      {userRequestedSites.map((s) => (
                        <option key={s.id} value={s.domain}>
                          {s.name} ({s.domain})
                        </option>
                      ))}
                    </optgroup>
                    <optgroup label={`Additional Pakistani Bookstores (${discoveredPkSites.length})`}>
                      {discoveredPkSites.map((s) => (
                        <option key={s.id} value={s.domain}>
                          {s.name} ({s.domain})
                        </option>
                      ))}
                    </optgroup>
                    <optgroup label="Global Book Catalogs">
                      <option value="Open Library">Open Library</option>
                      <option value="Apple Books">Apple Books</option>
                      <option value="Crossref Books">Crossref Books</option>
                      <option value="Google Books">Google Books</option>
                      <option value="Web Scraper">Web Scraper</option>
                    </optgroup>
                  </select>
                </div>
              </div>

              <div className="filters-footer">
                <div className="toggle-group">
                  <label className="switch-label">
                    <input
                      type="checkbox"
                      checked={hasPrice}
                      onChange={(e) => setHasPrice(e.target.checked)}
                    />
                    Only books with Price
                  </label>
                  <label className="switch-label">
                    <input
                      type="checkbox"
                      checked={hasIsbn}
                      onChange={(e) => setHasIsbn(e.target.checked)}
                    />
                    Only books with ISBN
                  </label>
                </div>

                <button type="button" className="btn btn-ghost" onClick={clearAllFilters}>
                  Reset All Filters
                </button>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Results Area */}
      <main className="main-content">
        {errorBanner && (
          <div
            className="crawl-banner"
            style={{ background: '#fef2f2', borderColor: '#fecaca', color: '#991b1b' }}
          >
            <div>
              <strong>Notice:</strong> {errorBanner}
            </div>
            <button className="btn btn-ghost" onClick={() => setErrorBanner('')}>
              <X size={15} />
            </button>
          </div>
        )}

        {crawlBanner && (
          <div className="crawl-banner">
            <div>
              <strong>Live Web Crawl Complete:</strong> Collected{' '}
              <strong>{crawlBanner.fetched_count}</strong> records across{' '}
              <strong>{crawlBanner.sources_used.length}</strong> bookstores/APIs in{' '}
              {crawlBanner.duration_ms}ms — <strong>+{crawlBanner.inserted_count}</strong> new books
              indexed, <strong>{crawlBanner.updated_count}</strong> merged!
            </div>
            <button className="btn btn-ghost" onClick={() => setCrawlBanner(null)}>
              <X size={15} />
            </button>
          </div>
        )}

        <div className="toolbar-row" ref={resultsTopRef}>
          <div className="results-summary">
            Showing <strong>{total === 0 ? 0 : `${startIndex}–${endIndex}`}</strong> of{' '}
            <strong>{total.toLocaleString()}</strong> matching books
            {totalPages > 1 ? (
              <span style={{ marginLeft: 6, color: '#64748b' }}>
                (Page <strong>{page}</strong> of <strong>{totalPages}</strong>)
              </span>
            ) : null}
            {origin === 'pakistan' ? ' from Pakistani Bookstores & Publishers' : ''}
            {sourceFilter ? ` on ${sourceFilter}` : ''}
            {query.trim() ? (
              <>
                {' '}
                for <strong>“{query.trim()}”</strong>
              </>
            ) : null}
          </div>

          <div className="toolbar-actions">
            {totalPages > 1 && (
              <div style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                <button
                  type="button"
                  className="page-num-btn"
                  disabled={page <= 1 || loading}
                  onClick={() => goToPage(page - 1)}
                  title="Previous Page"
                >
                  <ChevronLeft size={16} />
                </button>
                <button
                  type="button"
                  className="page-num-btn"
                  disabled={page >= totalPages || loading}
                  onClick={() => goToPage(page + 1)}
                  title="Next Page"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            )}

            <select
              className="sort-select"
              value={pageSize}
              onChange={(e) => handlePageSizeChange(Number(e.target.value))}
              aria-label="Books per page"
            >
              <option value={24}>24 / page</option>
              <option value={48}>48 / page</option>
              <option value={96}>96 / page</option>
            </select>
            <select
              className="sort-select"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              aria-label="Sort results"
            >
              <option value="relevance">Sort: Best Match / Complete Info</option>
              <option value="price_asc">Price: Low to High</option>
              <option value="price_desc">Price: High to Low</option>
              <option value="title_asc">Book Name: A to Z</option>
              <option value="newest">Recently Collected</option>
            </select>

            <div className="view-segmented">
              <button
                type="button"
                className={`view-btn ${viewMode === 'grid' ? 'active' : ''}`}
                onClick={() => setViewMode('grid')}
              >
                <LayoutGrid size={14} /> Cards
              </button>
              <button
                type="button"
                className={`view-btn ${viewMode === 'table' ? 'active' : ''}`}
                onClick={() => setViewMode('table')}
              >
                <TableIcon size={14} /> Table
              </button>
            </div>

            <button
              type="button"
              className="btn btn-outline"
              onClick={exportCsv}
              disabled={!books.length}
              title="Export current results to CSV"
            >
              <Download size={15} /> Export CSV
            </button>
          </div>
        </div>

        {loading && books.length === 0 ? (
          <div className="empty-state">
            <RefreshCw size={28} className="spin" style={{ color: '#059669', marginBottom: '0.75rem' }} />
            <h3>Searching Pakistani Bookstores & Global Catalogs...</h3>
            <p style={{ color: '#64748b', fontSize: '0.9rem', marginTop: '0.35rem' }}>
              Querying Liberty Books, Paramount Books, Sang-e-Meel, Ferozsons, Folio Books, Darussalam, OUP PK & 18 more stores
            </p>
          </div>
        ) : books.length === 0 ? (
          <div className="empty-state">
            <BookOpen size={34} style={{ color: '#94a3b8', marginBottom: '0.75rem' }} />
            <h3>No books matched your current filters</h3>
            <p style={{ color: '#64748b', fontSize: '0.9rem', margin: '0.4rem auto 1.1rem', maxWidth: 480 }}>
              Click &ldquo;Crawl Live Now&rdquo; to search across all {pkSitesData.total_sites} Pakistani bookstores & publishers in real time, or reset active filters.
            </p>
            <div style={{ display: 'flex', gap: '0.6rem', justifyContent: 'center', flexWrap: 'wrap' }}>
              <button
                className="btn btn-emerald"
                onClick={() => {
                  if (!query.trim()) setQuery('pakistan')
                  runSearch({ forceLive: true, overrideQuery: query.trim() || 'pakistan' })
                }}
              >
                <Sparkles size={15} /> Crawl {pkSitesData.total_sites} Stores for “{query || titleFilter || 'pakistan'}”
              </button>
              <button className="btn btn-outline" onClick={clearAllFilters}>
                Reset Filters
              </button>
            </div>
          </div>
        ) : viewMode === 'grid' ? (
          <div className="books-grid">
            {books.map((book) => {
              const primaryIsbn = book.isbn_13 || book.isbn_10
              return (
                <article
                  key={book.id}
                  className="book-card"
                  onClick={() => setSelectedBook(book)}
                >
                  <div className="cover-wrap">
                    {book.thumbnail_url ? (
                      <img src={book.thumbnail_url} alt={book.title} loading="lazy" />
                    ) : (
                      <div className="cover-fallback">{book.title}</div>
                    )}
                  </div>

                  <div className="card-body">
                    <div className="card-top-row">
                      <h3 className="book-title" title={book.title}>
                        {book.title}
                      </h3>
                      {book.price_display ? (
                        <span className="price-badge priced">{book.price_display}</span>
                      ) : (
                        <span className="price-badge unpriced">No Price</span>
                      )}
                    </div>

                    <div
                      className="book-author"
                      onClick={(e) => handleQuickAuthorClick(e, book.authors)}
                      title={`Filter by author: ${book.authors}`}
                    >
                      {book.authors}
                    </div>

                    <div className="meta-list">
                      <div className="meta-item" title={book.publisher || 'Publisher not listed'}>
                        <Building2 size={12} style={{ flexShrink: 0, color: '#64748b' }} />
                        <span className="meta-label">Publisher:</span>
                        {book.publisher ? (
                          <span
                            style={{ cursor: 'pointer', fontWeight: 500 }}
                            onClick={(e) => handleQuickPublisherClick(e, book.publisher)}
                          >
                            {book.publisher}
                          </span>
                        ) : (
                          <span className="isbn-missing">Not listed</span>
                        )}
                      </div>

                      <div className="meta-item">
                        <Hash size={12} style={{ flexShrink: 0, color: '#64748b' }} />
                        <span className="meta-label">ISBN:</span>
                        {primaryIsbn ? (
                          <>
                            <span className="isbn-mono">{primaryIsbn}</span>
                            <button
                              type="button"
                              className="btn-ghost"
                              style={{ padding: '1px 4px', border: 'none', cursor: 'pointer', borderRadius: 4 }}
                              onClick={(e) => copyIsbn(e, primaryIsbn)}
                              title="Copy ISBN"
                            >
                              {copiedIsbn === primaryIsbn ? (
                                <Check size={12} color="#059669" />
                              ) : (
                                <Copy size={12} />
                              )}
                            </button>
                          </>
                        ) : (
                          <span className="isbn-missing">Not available</span>
                        )}
                      </div>
                    </div>

                    <div className="card-sources">
                      {(book.sources || '')
                        .split(',')
                        .filter(Boolean)
                        .map((src) => {
                          const s = src.trim()
                          const isPk = s.includes('(')
                          return (
                            <span key={s} className={`source-tag ${isPk ? 'pk-tag' : ''}`}>
                              {s}
                            </span>
                          )
                        })}
                    </div>
                  </div>
                </article>
              )
            })}
          </div>
        ) : (
          <div className="table-wrapper">
            <table className="books-table">
              <thead>
                <tr>
                  <th>Book Name</th>
                  <th>Author Name</th>
                  <th>Publisher</th>
                  <th>Price</th>
                  <th>ISBN-13 / ISBN-10</th>
                  <th>Store / Sources</th>
                </tr>
              </thead>
              <tbody>
                {books.map((book) => {
                  const primaryIsbn = book.isbn_13 || book.isbn_10
                  return (
                    <tr key={book.id} onClick={() => setSelectedBook(book)}>
                      <td style={{ fontWeight: 600, maxWidth: 280 }}>{book.title}</td>
                      <td style={{ color: '#2563eb', maxWidth: 190 }}>{book.authors}</td>
                      <td>{book.publisher || <span className="isbn-missing">Not listed</span>}</td>
                      <td>
                        {book.price_display ? (
                          <span className="price-badge priced">{book.price_display}</span>
                        ) : (
                          <span className="isbn-missing">—</span>
                        )}
                      </td>
                      <td>
                        {primaryIsbn ? (
                          <span className="isbn-mono">{primaryIsbn}</span>
                        ) : (
                          <span className="isbn-missing">N/A</span>
                        )}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                          {(book.sources || '')
                            .split(',')
                            .filter(Boolean)
                            .map((src) => {
                              const s = src.trim()
                              return (
                                <span key={s} className={`source-tag ${s.includes('(') ? 'pk-tag' : ''}`}>
                                  {s}
                                </span>
                              )
                            })}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Bottom Pagination Bar */}
        {total > 0 && totalPages > 1 && (
          <nav className="pagination-bar" aria-label="Search results pagination">
            <div style={{ fontSize: '0.84rem', color: '#475569' }}>
              Showing <strong>{startIndex}–{endIndex}</strong> of <strong>{total.toLocaleString()}</strong> books
              {' · '}Page <strong>{page}</strong> of <strong>{totalPages}</strong>
            </div>

            <div className="page-buttons">
              <button
                type="button"
                className="page-num-btn"
                disabled={page <= 1 || loading}
                onClick={() => goToPage(page - 1)}
              >
                <ChevronLeft size={15} style={{ marginRight: 2 }} /> Prev
              </button>

              {getVisiblePageNumbers().map((item, idx) =>
                item === '...' ? (
                  <span key={`el-${idx}`} className="page-ellipsis">
                    …
                  </span>
                ) : (
                  <button
                    key={item}
                    type="button"
                    className={`page-num-btn ${page === item ? 'active' : ''}`}
                    disabled={loading}
                    onClick={() => goToPage(item)}
                  >
                    {item}
                  </button>
                )
              )}

              <button
                type="button"
                className="page-num-btn"
                disabled={page >= totalPages || loading}
                onClick={() => goToPage(page + 1)}
              >
                Next <ChevronRight size={15} style={{ marginLeft: 2 }} />
              </button>
            </div>
          </nav>
        )}
      </main>

      {/* Pakistani Bookstores & Publishers Directory Modal */}
      {showPkDirectoryModal && (
        <div className="modal-backdrop" onClick={() => setShowPkDirectoryModal(false)}>
          <div className="modal-card" style={{ maxWidth: 960 }} onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Store size={19} color="#059669" />
                <strong style={{ fontSize: '1.02rem' }}>
                  Pakistani Bookstores & Publishers Directory ({pkSitesData.total_sites} Integrated Sites)
                </strong>
              </div>
              <button className="btn btn-ghost" onClick={() => setShowPkDirectoryModal(false)}>
                <X size={18} />
              </button>
            </div>

            <div className="modal-body">
              <h4 style={{ fontSize: '0.8rem', textTransform: 'uppercase', color: '#047857', marginBottom: '0.6rem' }}>
                Your Specified Pakistani & Exhibitor Bookstores / Publishers ({userRequestedSites.length})
              </h4>
              <div className="pk-sites-grid" style={{ marginBottom: '1.35rem' }}>
                {userRequestedSites.map((site) => (
                  <div key={site.id} className="pk-site-card">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 6 }}>
                      <strong style={{ fontSize: '0.88rem' }}>{site.name}</strong>
                      <span className="source-tag pk-tag">{site.indexed_count} indexed</span>
                    </div>
                    <div style={{ fontSize: '0.75rem', color: '#64748b' }}>{site.category}</div>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '0.35rem', gap: 6 }}>
                      <a
                        href={site.url}
                        target="_blank"
                        rel="noreferrer"
                        style={{ fontSize: '0.75rem', color: '#2563eb', textDecoration: 'none' }}
                      >
                        {site.domain} <ExternalLink size={11} style={{ verticalAlign: 'middle' }} />
                      </a>
                      <div style={{ display: 'flex', gap: 4 }}>
                        <button
                          type="button"
                          className="btn btn-outline"
                          style={{ padding: '0.22rem 0.5rem', fontSize: '0.73rem' }}
                          onClick={() => {
                            setSourceFilter(site.domain)
                            setOrigin('pakistan')
                            setShowPkDirectoryModal(false)
                          }}
                        >
                          View Books
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              <h4 style={{ fontSize: '0.8rem', textTransform: 'uppercase', color: '#2563eb', marginBottom: '0.6rem' }}>
                Additional Pakistani Origin Bookstores Added ({discoveredPkSites.length})
              </h4>
              <div className="pk-sites-grid">
                {discoveredPkSites.map((site) => (
                  <div key={site.id} className="pk-site-card">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 6 }}>
                      <strong style={{ fontSize: '0.88rem' }}>{site.name}</strong>
                      <span className="source-tag pk-tag">{site.indexed_count} indexed</span>
                    </div>
                    <div style={{ fontSize: '0.75rem', color: '#64748b' }}>{site.category}</div>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '0.35rem', gap: 6 }}>
                      <a
                        href={site.url}
                        target="_blank"
                        rel="noreferrer"
                        style={{ fontSize: '0.75rem', color: '#2563eb', textDecoration: 'none' }}
                      >
                        {site.domain} <ExternalLink size={11} style={{ verticalAlign: 'middle' }} />
                      </a>
                      <button
                        type="button"
                        className="btn btn-outline"
                        style={{ padding: '0.22rem 0.5rem', fontSize: '0.73rem' }}
                        onClick={() => {
                          setSourceFilter(site.domain)
                          setOrigin('pakistan')
                          setShowPkDirectoryModal(false)
                        }}
                      >
                        View Books
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Book Detail Modal */}
      {selectedBook && (
        <div className="modal-backdrop" onClick={() => setSelectedBook(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <BookOpen size={18} color="#2563eb" />
                <strong style={{ fontSize: '0.95rem' }}>Book Metadata Record</strong>
              </div>
              <button className="btn btn-ghost" onClick={() => setSelectedBook(null)}>
                <X size={18} />
              </button>
            </div>

            <div className="modal-body">
              <div className="detail-top">
                <div className="detail-cover">
                  {selectedBook.thumbnail_url ? (
                    <img src={selectedBook.thumbnail_url} alt={selectedBook.title} />
                  ) : (
                    <div className="cover-fallback">{selectedBook.title}</div>
                  )}
                </div>

                <div style={{ flex: 1 }}>
                  <h2 style={{ fontFamily: 'Newsreader, serif', fontSize: '1.45rem', lineHeight: 1.2 }}>
                    {selectedBook.title}
                  </h2>
                  {selectedBook.subtitle && (
                    <p style={{ color: '#475569', fontSize: '0.95rem', marginTop: '0.25rem' }}>
                      {selectedBook.subtitle}
                    </p>
                  )}
                  <p style={{ color: '#2563eb', fontWeight: 600, marginTop: '0.5rem' }}>
                    {selectedBook.authors}
                  </p>

                  <div style={{ marginTop: '0.85rem', display: 'flex', alignItems: 'center', gap: '0.65rem', flexWrap: 'wrap' }}>
                    {selectedBook.price_display ? (
                      <span className="price-badge priced" style={{ fontSize: '0.95rem', padding: '0.3rem 0.75rem' }}>
                        {selectedBook.price_display}
                      </span>
                    ) : (
                      <span className="price-badge unpriced">Price Not Listed</span>
                    )}

                    {(selectedBook.buy_url || selectedBook.source_url) && (
                      <a
                        href={selectedBook.buy_url || selectedBook.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="btn btn-primary"
                        style={{ textDecoration: 'none' }}
                      >
                        Open on Bookstore <ExternalLink size={14} />
                      </a>
                    )}
                  </div>
                </div>
              </div>

              <div className="detail-specs">
                <div className="spec-box">
                  <span>Publisher</span>
                  <strong>{selectedBook.publisher || 'Not listed'}</strong>
                </div>
                <div className="spec-box">
                  <span>ISBN-13</span>
                  <strong style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: '0.83rem' }}>
                    {selectedBook.isbn_13 || 'Not available'}
                  </strong>
                </div>
                <div className="spec-box">
                  <span>ISBN-10</span>
                  <strong style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: '0.83rem' }}>
                    {selectedBook.isbn_10 || 'Not available'}
                  </strong>
                </div>
                <div className="spec-box">
                  <span>Currency</span>
                  <strong>{selectedBook.price_currency || 'N/A'}</strong>
                </div>
                <div className="spec-box">
                  <span>Published</span>
                  <strong>{selectedBook.published_date || 'Unknown'}</strong>
                </div>
                <div className="spec-box">
                  <span>Collected From</span>
                  <strong>{selectedBook.sources || 'Web'}</strong>
                </div>
              </div>

              {selectedBook.categories && (
                <div style={{ marginBottom: '1rem', fontSize: '0.82rem', color: '#475569' }}>
                  <Tag size={13} style={{ verticalAlign: 'middle', marginRight: 5 }} />
                  <strong>Category:</strong> {selectedBook.categories}
                </div>
              )}

              {selectedBook.description ? (
                <div>
                  <h4 style={{ fontSize: '0.85rem', textTransform: 'uppercase', color: '#64748b', marginBottom: '0.4rem' }}>
                    Description / Details
                  </h4>
                  <p style={{ fontSize: '0.9rem', color: '#334155', lineHeight: 1.65 }}>
                    {selectedBook.description}
                  </p>
                </div>
              ) : (
                <p style={{ fontSize: '0.86rem', color: '#94a3b8', fontStyle: 'italic' }}>
                  No synopsis available for this edition.
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Web Data Collector Modal */}
      {showCollectorModal && (
        <div className="modal-backdrop" onClick={() => setShowCollectorModal(false)}>
          <div className="modal-card" style={{ maxWidth: 780 }} onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Globe size={19} color="#7c3aed" />
                <strong style={{ fontSize: '1rem' }}>Pakistani & Global Web Book Collector</strong>
              </div>
              <button className="btn btn-ghost" onClick={() => setShowCollectorModal(false)}>
                <X size={18} />
              </button>
            </div>

            <div className="modal-body">
              <p style={{ fontSize: '0.88rem', color: '#475569', marginBottom: '1rem' }}>
                Crawl all <strong>{pkSitesData.total_sites} Pakistani & Regional Exhibitor Bookstores/Publishers</strong>{' '}
                (Liberty Books, Paramount, Sang-e-Meel, Ferozsons, Book Corner, Atlantis, Fiction House, Maktaba-e-Daniyal,
                Read & Write, Lightstone, Kifayat, Darussalam, Zamzam, OUP PK, NBF, Cambridge, Penguin & more) plus global ISBN catalogs.
              </p>

              {serverConfig.admin_key_required && (
                <div style={{ marginBottom: '0.85rem' }}>
                  <input
                    type="password"
                    style={{
                      width: '100%',
                      padding: '0.55rem 0.8rem',
                      borderRadius: 8,
                      border: '1px solid #f59e0b',
                      background: '#fffbeb',
                      fontSize: '0.84rem',
                    }}
                    placeholder="Admin Crawl PIN (required on this public server for manual collection)"
                    value={adminPin}
                    onChange={(e) => setAdminPin(e.target.value)}
                  />
                </div>
              )}

              <form onSubmit={(e) => runManualCollect(e)} style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.9rem' }}>
                <input
                  type="text"
                  style={{
                    flex: 1,
                    padding: '0.62rem 0.85rem',
                    borderRadius: 9,
                    border: '1px solid #cbd5e1',
                    fontSize: '0.9rem',
                  }}
                  placeholder="Enter book keyword, Urdu/Pakistani author, CSS topic, ISBN, or https:// URL..."
                  value={crawlInput}
                  onChange={(e) => setCrawlInput(e.target.value)}
                />
                <button type="submit" className="btn btn-violet" disabled={crawlingNow || !crawlInput.trim()}>
                  {crawlingNow ? <RefreshCw size={15} className="spin" /> : <Globe size={15} />}
                  Collect Now
                </button>
              </form>

              <div className="toggle-group" style={{ marginBottom: '0.95rem' }}>
                <label className="switch-label">
                  <input
                    type="checkbox"
                    checked={includePakistanCrawl}
                    onChange={(e) => setIncludePakistanCrawl(e.target.checked)}
                  />
                  <strong>🇵🇰 Search {pkSitesData.total_sites} Pakistani & Exhibitor Bookstores</strong>
                </label>
                <label className="switch-label">
                  <input
                    type="checkbox"
                    checked={includeGlobalCrawl}
                    onChange={(e) => setIncludeGlobalCrawl(e.target.checked)}
                  />
                  🌐 Include Global Catalogs (Open Library, Crossref, Apple Books)
                </label>
              </div>

              {includePakistanCrawl && pkSitesData.sites.length > 0 && (
                <div style={{ marginBottom: '1.15rem', background: '#f8fafc', padding: '0.75rem', borderRadius: 10, border: '1px solid #e2e8f0' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.45rem' }}>
                    <span style={{ fontSize: '0.77rem', fontWeight: 600, color: '#475569' }}>
                      Target Pakistani Stores ({selectedPkSiteIds.length === 0 ? `All ${pkSitesData.total_sites} Selected` : `${selectedPkSiteIds.length} Selected`})
                    </span>
                    {selectedPkSiteIds.length > 0 && (
                      <button
                        type="button"
                        className="btn-ghost"
                        style={{ fontSize: '0.74rem', border: 'none', cursor: 'pointer', color: '#2563eb' }}
                        onClick={() => setSelectedPkSiteIds([])}
                      >
                        Select All {pkSitesData.total_sites}
                      </button>
                    )}
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                    {pkSitesData.sites.map((s) => {
                      const active = selectedPkSiteIds.includes(s.id)
                      return (
                        <button
                          key={s.id}
                          type="button"
                          onClick={() =>
                            setSelectedPkSiteIds((prev) =>
                              prev.includes(s.id) ? prev.filter((x) => x !== s.id) : [...prev, s.id]
                            )
                          }
                          style={{
                            padding: '0.2rem 0.55rem',
                            fontSize: '0.73rem',
                            borderRadius: 999,
                            cursor: 'pointer',
                            border: active ? '1px solid #059669' : '1px solid #cbd5e1',
                            background: active ? '#ecfdf5' : '#fff',
                            color: active ? '#065f46' : '#475569',
                            fontWeight: active ? 600 : 500,
                          }}
                        >
                          {s.name}
                        </button>
                      )
                    })}
                  </div>
                </div>
              )}

              {crawlFeedback && (
                <div className="crawl-banner" style={{ marginBottom: '1.2rem' }}>
                  <div>
                    Collected <strong>{crawlFeedback.fetched_count}</strong> records for{' '}
                    <strong>“{crawlFeedback.query}”</strong> in {crawlFeedback.duration_ms}ms —{' '}
                    <strong>+{crawlFeedback.inserted_count}</strong> added,{' '}
                    <strong>{crawlFeedback.updated_count}</strong> merged!
                  </div>
                </div>
              )}

              <h4 style={{ fontSize: '0.8rem', textTransform: 'uppercase', color: '#64748b', marginBottom: '0.55rem' }}>
                One-Click Pakistani & Global Crawl Bundles
              </h4>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1.35rem' }}>
                {PRESET_BUNDLES.map((bundle) => (
                  <button
                    key={bundle.label}
                    type="button"
                    className="btn btn-outline"
                    disabled={crawlingNow}
                    onClick={() => runPresetBundle(bundle)}
                  >
                    <Sparkles size={14} color="#059669" />
                    {bundle.label}
                  </button>
                ))}
              </div>

              {stats?.recent_crawls?.length > 0 && (
                <>
                  <h4 style={{ fontSize: '0.8rem', textTransform: 'uppercase', color: '#64748b', marginBottom: '0.5rem' }}>
                    Recent Crawl Activity
                  </h4>
                  <div className="table-wrapper">
                    <table className="books-table" style={{ fontSize: '0.78rem' }}>
                      <thead>
                        <tr>
                          <th>Query / URL</th>
                          <th>Sources Hit</th>
                          <th>Fetched</th>
                          <th>New / Merged</th>
                          <th>Time</th>
                        </tr>
                      </thead>
                      <tbody>
                        {stats.recent_crawls.map((log) => (
                          <tr key={log.id} style={{ cursor: 'default' }}>
                            <td style={{ fontWeight: 600, maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis' }}>
                              {log.query}
                            </td>
                            <td style={{ maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis' }}>
                              {log.sources_used}
                            </td>
                            <td>{log.fetched_count}</td>
                            <td>
                              +{log.inserted_count} / {log.updated_count}
                            </td>
                            <td>{log.duration_ms}ms</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
