'use client'

import { useState, useEffect } from 'react'
import { Search, Filter, Download, Play, Square, Clock, AlertCircle, Info, X } from 'lucide-react'
import Link from 'next/link'

interface LogEntry {
  id: string
  timestamp: string
  level: 'ERROR' | 'WARN' | 'INFO' | 'DEBUG'
  service: string
  message: string
  traceId?: string
  fields?: Record<string, any>
}

export default function SearchPage() {
  const [query, setQuery] = useState('')
  const [isSearching, setIsSearching] = useState(false)
  const [isLive, setIsLive] = useState(false)
  const [results, setResults] = useState<LogEntry[]>([])
  const [filters, setFilters] = useState({
    level: '',
    service: '',
    fromTime: '',
    toTime: '',
  })
  const [showFilters, setShowFilters] = useState(false)

  // Mock search function - replace with actual API call
  const performSearch = async () => {
    setIsSearching(true)
    // Simulate API delay
    await new Promise(resolve => setTimeout(resolve, 1000))
    
    // Mock results
    const mockResults: LogEntry[] = [
      {
        id: '1',
        timestamp: '2024-01-15T10:30:00Z',
        level: 'ERROR',
        service: 'web-api',
        message: 'Database connection timeout after 30 seconds',
        traceId: 'abc123',
        fields: { userId: '12345', endpoint: '/api/users' }
      },
      {
        id: '2',
        timestamp: '2024-01-15T10:29:45Z',
        level: 'WARN',
        service: 'auth-service',
        message: 'Rate limit exceeded for user 12345',
        traceId: 'def456',
        fields: { userId: '12345', ip: '192.168.1.1' }
      },
      {
        id: '3',
        timestamp: '2024-01-15T10:29:30Z',
        level: 'INFO',
        service: 'payment-gateway',
        message: 'Payment processed successfully for order 789',
        traceId: 'ghi789',
        fields: { orderId: '789', amount: 99.99 }
      },
    ]
    
    setResults(mockResults)
    setIsSearching(false)
  }

  const toggleLive = () => {
    setIsLive(!isLive)
    if (!isLive) {
      // Start live tailing
      console.log('Starting live tail...')
    } else {
      // Stop live tailing
      console.log('Stopping live tail...')
    }
  }

  const exportResults = () => {
    const dataStr = JSON.stringify(results, null, 2)
    const dataBlob = new Blob([dataStr], { type: 'application/json' })
    const url = URL.createObjectURL(dataBlob)
    const link = document.createElement('a')
    link.href = url
    link.download = `logs_${new Date().toISOString().split('T')[0]}.json`
    link.click()
    URL.revokeObjectURL(url)
  }

  const clearFilters = () => {
    setFilters({
      level: '',
      service: '',
      fromTime: '',
      toTime: '',
    })
  }

  const getLevelColor = (level: string) => {
    switch (level) {
      case 'ERROR': return 'bg-red-100 text-red-800'
      case 'WARN': return 'bg-yellow-100 text-yellow-800'
      case 'INFO': return 'bg-blue-100 text-blue-800'
      case 'DEBUG': return 'bg-gray-100 text-gray-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Log Search</h1>
              <p className="mt-1 text-sm text-gray-600">
                Search and filter logs across your system
              </p>
            </div>
            <Link href="/" className="btn-secondary">
              Back to Dashboard
            </Link>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {/* Search controls */}
        <div className="card mb-6">
          <div className="flex flex-col lg:flex-row gap-4">
            <div className="flex-1">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
                <input
                  type="text"
                  placeholder="Enter Lucene query (e.g., level:ERROR AND service:web-api)"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="input-field pl-10"
                />
              </div>
            </div>
            <div className="flex gap-2">
              <button
                onClick={performSearch}
                disabled={isSearching}
                className="btn-primary flex items-center gap-2"
              >
                {isSearching ? (
                  <>
                    <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white"></div>
                    Searching...
                  </>
                ) : (
                  <>
                    <Search className="h-4 w-4" />
                    Search
                  </>
                )}
              </button>
              <button
                onClick={toggleLive}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-colors duration-200 ${
                  isLive 
                    ? 'bg-red-600 hover:bg-red-700 text-white' 
                    : 'bg-green-600 hover:bg-green-700 text-white'
                }`}
              >
                {isLive ? (
                  <>
                    <Square className="h-4 w-4" />
                    Stop Live
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4" />
                    Live Tail
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Filters toggle */}
          <div className="mt-4 flex items-center justify-between">
            <button
              onClick={() => setShowFilters(!showFilters)}
              className="flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900"
            >
              <Filter className="h-4 w-4" />
              {showFilters ? 'Hide' : 'Show'} Filters
            </button>
            {results.length > 0 && (
              <button
                onClick={exportResults}
                className="btn-secondary flex items-center gap-2"
              >
                <Download className="h-4 w-4" />
                Export
              </button>
            )}
          </div>

          {/* Filters */}
          {showFilters && (
            <div className="mt-4 p-4 bg-gray-50 rounded-lg">
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Log Level
                  </label>
                  <select
                    value={filters.level}
                    onChange={(e) => setFilters({ ...filters, level: e.target.value })}
                    className="input-field"
                  >
                    <option value="">All Levels</option>
                    <option value="ERROR">Error</option>
                    <option value="WARN">Warning</option>
                    <option value="INFO">Info</option>
                    <option value="DEBUG">Debug</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Service
                  </label>
                  <input
                    type="text"
                    placeholder="Service name"
                    value={filters.service}
                    onChange={(e) => setFilters({ ...filters, service: e.target.value })}
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    From Time
                  </label>
                  <input
                    type="datetime-local"
                    value={filters.fromTime}
                    onChange={(e) => setFilters({ ...filters, fromTime: e.target.value })}
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    To Time
                  </label>
                  <input
                    type="datetime-local"
                    value={filters.toTime}
                    onChange={(e) => setFilters({ ...filters, toTime: e.target.value })}
                    className="input-field"
                  />
                </div>
              </div>
              <div className="mt-4 flex justify-end">
                <button
                  onClick={clearFilters}
                  className="btn-secondary flex items-center gap-2"
                >
                  <X className="h-4 w-4" />
                  Clear Filters
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Results */}
        {results.length > 0 && (
          <div className="card">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-medium text-gray-900">
                Search Results ({results.length})
              </h2>
              <div className="flex items-center gap-2 text-sm text-gray-500">
                <Clock className="h-4 w-4" />
                Last updated: {new Date().toLocaleTimeString()}
              </div>
            </div>

            <div className="space-y-3">
              {results.map((log) => (
                <div key={log.id} className={`log-entry ${log.level.toLowerCase()}`}>
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${getLevelColor(log.level)}`}>
                          {log.level}
                        </span>
                        <span className="text-sm text-gray-500">{log.service}</span>
                        {log.traceId && (
                          <span className="text-sm text-gray-400 font-mono">
                            {log.traceId}
                          </span>
                        )}
                        <span className="text-sm text-gray-400">
                          {new Date(log.timestamp).toLocaleString()}
                        </span>
                      </div>
                      <p className="text-sm text-gray-900 mb-2">{log.message}</p>
                      {log.fields && Object.keys(log.fields).length > 0 && (
                        <div className="text-xs text-gray-600">
                          <span className="font-medium">Fields:</span>
                          {Object.entries(log.fields).map(([key, value]) => (
                            <span key={key} className="ml-2">
                              {key}: <span className="font-mono">{String(value)}</span>
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* No results */}
        {!isSearching && results.length === 0 && query && (
          <div className="card text-center py-12">
            <Search className="mx-auto h-12 w-12 text-gray-400 mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">No results found</h3>
            <p className="text-gray-600">
              Try adjusting your search query or filters to find what you're looking for.
            </p>
          </div>
        )}

        {/* Search tips */}
        {!query && (
          <div className="card">
            <div className="flex items-start gap-3">
              <Info className="h-5 w-5 text-blue-500 mt-0.5" />
              <div>
                <h3 className="text-sm font-medium text-gray-900 mb-2">Search Tips</h3>
                <ul className="text-sm text-gray-600 space-y-1">
                  <li>• Use <code className="bg-gray-100 px-1 rounded">level:ERROR</code> to find error logs</li>
                  <li>• Use <code className="bg-gray-100 px-1 rounded">service:web-api</code> to filter by service</li>
                  <li>• Use <code className="bg-gray-100 px-1 rounded">message:"connection timeout"</code> to search message content</li>
                  <li>• Combine with <code className="bg-gray-100 px-1 rounded">AND</code>, <code className="bg-gray-100 px-1 rounded">OR</code>, <code className="bg-gray-100 px-1 rounded">NOT</code></li>
                  <li>• Use <code className="bg-gray-100 px-1 rounded">timestamp:[2024-01-01 TO 2024-01-02]</code> for date ranges</li>
                </ul>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
