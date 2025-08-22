'use client'

import { useState } from 'react'
import { Bookmark, Plus, Edit, Trash2, Bell, Clock, Search, AlertCircle, Play, Pause } from 'lucide-react'
import Link from 'next/link'

interface SavedQuery {
  id: string
  name: string
  description: string
  query: string
  schedule: string
  threshold: number
  isActive: boolean
  lastRun?: string
  notificationType: 'webhook' | 'email' | 'both'
  webhookUrl?: string
  email?: string
}

export default function SavedQueriesPage() {
  const [queries, setQueries] = useState<SavedQuery[]>([
    {
      id: '1',
      name: 'High Error Rate',
      description: 'Alert when error rate exceeds threshold',
      query: 'level:ERROR',
      schedule: '*/5 * * * *',
      threshold: 10,
      isActive: true,
      lastRun: '2024-01-15T10:25:00Z',
      notificationType: 'webhook',
      webhookUrl: 'https://hooks.slack.com/...'
    },
    {
      id: '2',
      name: 'Database Connection Issues',
      description: 'Monitor database connection failures',
      query: 'message:"connection timeout" OR message:"connection refused"',
      schedule: '*/10 * * * *',
      threshold: 5,
      isActive: true,
      lastRun: '2024-01-15T10:20:00Z',
      notificationType: 'both',
      webhookUrl: 'https://hooks.slack.com/...',
      email: 'admin@company.com'
    },
    {
      id: '3',
      name: 'Authentication Failures',
      description: 'Track failed login attempts',
      query: 'message:"authentication failed" OR message:"login failed"',
      schedule: '*/15 * * * *',
      threshold: 20,
      isActive: false,
      lastRun: '2024-01-15T09:45:00Z',
      notificationType: 'email',
      email: 'security@company.com'
    }
  ])

  const [showCreateForm, setShowCreateForm] = useState(false)
  const [editingQuery, setEditingQuery] = useState<SavedQuery | null>(null)

  const toggleQueryStatus = (id: string) => {
    setQueries(queries.map(q => 
      q.id === id ? { ...q, isActive: !q.isActive } : q
    ))
  }

  const deleteQuery = (id: string) => {
    if (confirm('Are you sure you want to delete this saved query?')) {
      setQueries(queries.filter(q => q.id !== id))
    }
  }

  const formatSchedule = (schedule: string) => {
    // Simple schedule formatting - in production, use a proper cron parser
    if (schedule === '*/5 * * * *') return 'Every 5 minutes'
    if (schedule === '*/10 * * * *') return 'Every 10 minutes'
    if (schedule === '*/15 * * * *') return 'Every 15 minutes'
    if (schedule === '0 * * * *') return 'Every hour'
    if (schedule === '0 0 * * *') return 'Daily at midnight'
    return schedule
  }

  const getNotificationIcon = (type: string) => {
    switch (type) {
      case 'webhook': return <Bell className="h-4 w-4 text-blue-500" />
      case 'email': return <AlertCircle className="h-4 w-4 text-green-500" />
      case 'both': return <div className="flex gap-1"><Bell className="h-4 w-4 text-blue-500" /><AlertCircle className="h-4 w-4 text-green-500" /></div>
      default: return null
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Saved Queries</h1>
              <p className="mt-1 text-sm text-gray-600">
                Manage your saved searches and alert queries
              </p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => setShowCreateForm(true)}
                className="btn-primary flex items-center gap-2"
              >
                <Plus className="h-4 w-4" />
                New Query
              </button>
              <Link href="/" className="btn-secondary">
                Back to Dashboard
              </Link>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {/* Queries list */}
        <div className="space-y-4">
          {queries.map((query) => (
            <div key={query.id} className="card">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-3 mb-2">
                    <h3 className="text-lg font-medium text-gray-900">{query.name}</h3>
                    <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                      query.isActive ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-800'
                    }`}>
                      {query.isActive ? 'Active' : 'Inactive'}
                    </span>
                    {getNotificationIcon(query.notificationType)}
                  </div>
                  
                  <p className="text-sm text-gray-600 mb-3">{query.description}</p>
                  
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
                    <div>
                      <label className="block text-xs font-medium text-gray-500 mb-1">Query</label>
                      <code className="text-sm bg-gray-100 px-2 py-1 rounded block break-all">
                        {query.query}
                      </code>
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-gray-500 mb-1">Schedule</label>
                      <div className="flex items-center gap-2">
                        <Clock className="h-4 w-4 text-gray-400" />
                        <span className="text-sm text-gray-900">{formatSchedule(query.schedule)}</span>
                      </div>
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-gray-500 mb-1">Threshold</label>
                      <span className="text-sm text-gray-900">{query.threshold} logs</span>
                    </div>
                  </div>

                  {query.lastRun && (
                    <div className="text-xs text-gray-500">
                      Last run: {new Date(query.lastRun).toLocaleString()}
                    </div>
                  )}

                  {query.webhookUrl && (
                    <div className="mt-2 text-xs text-gray-500">
                      Webhook: <span className="font-mono">{query.webhookUrl}</span>
                    </div>
                  )}

                  {query.email && (
                    <div className="mt-1 text-xs text-gray-500">
                      Email: <span className="font-mono">{query.email}</span>
                    </div>
                  )}
                </div>

                <div className="flex flex-col gap-2 ml-4">
                  <button
                    onClick={() => toggleQueryStatus(query.id)}
                    className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors duration-200 ${
                      query.isActive
                        ? 'bg-yellow-100 text-yellow-800 hover:bg-yellow-200'
                        : 'bg-green-100 text-green-800 hover:bg-green-200'
                    }`}
                  >
                    {query.isActive ? (
                      <>
                        <Pause className="h-4 w-4" />
                        Pause
                      </>
                    ) : (
                      <>
                        <Play className="h-4 w-4" />
                        Activate
                      </>
                    )}
                  </button>

                  <button
                    onClick={() => setEditingQuery(query)}
                    className="btn-secondary flex items-center gap-2 px-3 py-2"
                  >
                    <Edit className="h-4 w-4" />
                    Edit
                  </button>

                  <button
                    onClick={() => deleteQuery(query.id)}
                    className="btn-danger flex items-center gap-2 px-3 py-2"
                  >
                    <Trash2 className="h-4 w-4" />
                    Delete
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Empty state */}
        {queries.length === 0 && (
          <div className="card text-center py-12">
            <Bookmark className="mx-auto h-12 w-12 text-gray-400 mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">No saved queries</h3>
            <p className="text-gray-600 mb-4">
              Create your first saved query to start monitoring your system automatically.
            </p>
            <button
              onClick={() => setShowCreateForm(true)}
              className="btn-primary"
            >
              Create Query
            </button>
          </div>
        )}

        {/* Create/Edit form modal */}
        {(showCreateForm || editingQuery) && (
          <div className="fixed inset-0 bg-gray-600 bg-opacity-75 flex items-center justify-center p-4 z-50">
            <div className="bg-white rounded-lg shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
              <div className="px-6 py-4 border-b border-gray-200">
                <h3 className="text-lg font-medium text-gray-900">
                  {editingQuery ? 'Edit Query' : 'Create New Query'}
                </h3>
              </div>

              <form className="px-6 py-4 space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Query Name
                  </label>
                  <input
                    type="text"
                    defaultValue={editingQuery?.name || ''}
                    className="input-field"
                    placeholder="e.g., High Error Rate"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Description
                  </label>
                  <textarea
                    defaultValue={editingQuery?.description || ''}
                    className="input-field"
                    rows={2}
                    placeholder="Describe what this query monitors"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Lucene Query
                  </label>
                  <input
                    type="text"
                    defaultValue={editingQuery?.query || ''}
                    className="input-field"
                    placeholder="level:ERROR AND service:web-api"
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Schedule (Cron)
                    </label>
                    <input
                      type="text"
                      defaultValue={editingQuery?.schedule || ''}
                      className="input-field"
                      placeholder="*/5 * * * *"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Threshold
                    </label>
                    <input
                      type="number"
                      defaultValue={editingQuery?.threshold || 10}
                      className="input-field"
                      min="1"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Webhook URL (optional)
                  </label>
                  <input
                    type="url"
                    defaultValue={editingQuery?.webhookUrl || ''}
                    className="input-field"
                    placeholder="https://hooks.slack.com/..."
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Email (optional)
                  </label>
                  <input
                    type="email"
                    defaultValue={editingQuery?.email || ''}
                    className="input-field"
                    placeholder="admin@company.com"
                  />
                </div>
              </form>

              <div className="px-6 py-4 border-t border-gray-200 flex justify-end gap-2">
                <button
                  onClick={() => {
                    setShowCreateForm(false)
                    setEditingQuery(null)
                  }}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button className="btn-primary">
                  {editingQuery ? 'Update Query' : 'Create Query'}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
