'use client'

import { useState } from 'react'
import { Search, BarChart3, Bookmark, Activity, Settings, Menu, X } from 'lucide-react'
import Link from 'next/link'

export default function Dashboard() {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const navigation = [
    { name: 'Overview', href: '/', icon: Activity, current: true },
    { name: 'Search', href: '/search', icon: Search, current: false },
    { name: 'Saved Queries', href: '/saved', icon: Bookmark, current: false },
    { name: 'Analytics', href: '/analytics', icon: BarChart3, current: false },
    { name: 'Settings', href: '/settings', icon: Settings, current: false },
  ]

  const stats = [
    { name: 'Total Logs', value: '2.4M', change: '+12%', changeType: 'positive' },
    { name: 'Error Rate', value: '0.8%', change: '-0.2%', changeType: 'negative' },
    { name: 'Active Services', value: '24', change: '+2', changeType: 'positive' },
    { name: 'Avg Response Time', value: '45ms', change: '-5ms', changeType: 'negative' },
  ]

  const recentLogs = [
    {
      id: 1,
      timestamp: '2024-01-15T10:30:00Z',
      level: 'ERROR',
      service: 'web-api',
      message: 'Database connection timeout after 30 seconds',
      traceId: 'abc123',
    },
    {
      id: 2,
      timestamp: '2024-01-15T10:29:45Z',
      level: 'WARN',
      service: 'auth-service',
      message: 'Rate limit exceeded for user 12345',
      traceId: 'def456',
    },
    {
      id: 3,
      timestamp: '2024-01-15T10:29:30Z',
      level: 'INFO',
      service: 'payment-gateway',
      message: 'Payment processed successfully for order 789',
      traceId: 'ghi789',
    },
  ]

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Mobile sidebar */}
      <div className={`fixed inset-0 z-50 lg:hidden ${sidebarOpen ? 'block' : 'hidden'}`}>
        <div className="fixed inset-0 bg-gray-600 bg-opacity-75" onClick={() => setSidebarOpen(false)} />
        <div className="fixed inset-y-0 left-0 flex w-64 flex-col bg-white">
          <div className="flex h-16 items-center justify-between px-4">
            <h1 className="text-xl font-semibold text-gray-900">Log Aggregator</h1>
            <button onClick={() => setSidebarOpen(false)}>
              <X className="h-6 w-6 text-gray-400" />
            </button>
          </div>
          <nav className="flex-1 space-y-1 px-2 py-4">
            {navigation.map((item) => (
              <Link
                key={item.name}
                href={item.href}
                className={`group flex items-center px-2 py-2 text-sm font-medium rounded-md ${
                  item.current
                    ? 'bg-primary-100 text-primary-900'
                    : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                }`}
              >
                <item.icon className="mr-3 h-5 w-5" />
                {item.name}
              </Link>
            ))}
          </nav>
        </div>
      </div>

      {/* Desktop sidebar */}
      <div className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64 lg:flex-col">
        <div className="flex flex-col flex-grow bg-white border-r border-gray-200">
          <div className="flex h-16 items-center px-4">
            <h1 className="text-xl font-semibold text-gray-900">Log Aggregator</h1>
          </div>
          <nav className="flex-1 space-y-1 px-2 py-4">
            {navigation.map((item) => (
              <Link
                key={item.name}
                href={item.href}
                className={`group flex items-center px-2 py-2 text-sm font-medium rounded-md ${
                  item.current
                    ? 'bg-primary-100 text-primary-900'
                    : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                }`}
              >
                <item.icon className="mr-3 h-5 w-5" />
                {item.name}
              </Link>
            ))}
          </nav>
        </div>
      </div>

      {/* Main content */}
      <div className="lg:pl-64">
        {/* Top bar */}
        <div className="sticky top-0 z-40 flex h-16 shrink-0 items-center gap-x-4 border-b border-gray-200 bg-white px-4 shadow-sm sm:gap-x-6 sm:px-6 lg:px-8">
          <button
            type="button"
            className="-m-2.5 p-2.5 text-gray-700 lg:hidden"
            onClick={() => setSidebarOpen(true)}
          >
            <Menu className="h-6 w-6" />
          </button>

          <div className="flex flex-1 gap-x-4 self-stretch lg:gap-x-6">
            <div className="flex flex-1"></div>
            <div className="flex items-center gap-x-4 lg:gap-x-6">
              <span className="text-sm text-gray-500">Tenant: default</span>
            </div>
          </div>
        </div>

        {/* Page content */}
        <main className="py-6">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            {/* Page header */}
            <div className="mb-8">
              <h1 className="text-2xl font-bold text-gray-900">Dashboard Overview</h1>
              <p className="mt-2 text-sm text-gray-600">
                Monitor your system's health and recent activity
              </p>
            </div>

            {/* Stats grid */}
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4 mb-8">
              {stats.map((stat) => (
                <div key={stat.name} className="card">
                  <dt className="text-sm font-medium text-gray-500 truncate">{stat.name}</dt>
                  <dd className="mt-1 text-3xl font-semibold text-gray-900">{stat.value}</dd>
                  <dd className={`text-sm ${
                    stat.changeType === 'positive' ? 'text-green-600' : 'text-red-600'
                  }`}>
                    {stat.change}
                  </dd>
                </div>
              ))}
            </div>

            {/* Recent logs */}
            <div className="card">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-medium text-gray-900">Recent Logs</h2>
                <Link href="/search" className="btn-primary">
                  View All
                </Link>
              </div>
              <div className="space-y-3">
                {recentLogs.map((log) => (
                  <div key={log.id} className={`log-entry ${log.level.toLowerCase()}`}>
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                            log.level === 'ERROR' ? 'bg-red-100 text-red-800' :
                            log.level === 'WARN' ? 'bg-yellow-100 text-yellow-800' :
                            log.level === 'INFO' ? 'bg-blue-100 text-blue-800' :
                            'bg-gray-100 text-gray-800'
                          }`}>
                            {log.level}
                          </span>
                          <span className="text-sm text-gray-500">{log.service}</span>
                          <span className="text-sm text-gray-400">{log.traceId}</span>
                        </div>
                        <p className="text-sm text-gray-900">{log.message}</p>
                      </div>
                      <span className="text-xs text-gray-400">
                        {new Date(log.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Quick actions */}
            <div className="mt-8 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
              <div className="card">
                <h3 className="text-lg font-medium text-gray-900 mb-3">Quick Search</h3>
                <p className="text-sm text-gray-600 mb-4">
                  Search for specific logs or errors across your system
                </p>
                <Link href="/search" className="btn-primary w-full text-center">
                  Search Logs
                </Link>
              </div>

              <div className="card">
                <h3 className="text-lg font-medium text-gray-900 mb-3">Saved Queries</h3>
                <p className="text-sm text-gray-600 mb-4">
                  Access your frequently used search queries and alerts
                </p>
                <Link href="/saved" className="btn-secondary w-full text-center">
                  View Saved
                </Link>
              </div>

              <div className="card">
                <h3 className="text-lg font-medium text-gray-900 mb-3">System Health</h3>
                <p className="text-sm text-gray-600 mb-4">
                  Monitor service status and performance metrics
                </p>
                <Link href="/analytics" className="btn-secondary w-full text-center">
                  View Analytics
                </Link>
              </div>
            </div>
          </div>
        </main>
      </div>
    </div>
  )
}
