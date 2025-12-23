import { AlertTriangle, CheckCircle } from 'lucide-react'

/**
 * Format timestamp to readable string
 */
function formatTimestamp(timestamp) {
  if (!timestamp) return '--'
  
  const date = new Date(timestamp)
  const now = new Date()
  const diffMs = now - date
  const diffSec = Math.floor(diffMs / 1000)
  
  if (diffSec < 60) return `${diffSec}s ago`
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`
  return date.toLocaleString()
}

/**
 * Format rule name to human readable
 */
function formatRuleName(ruleName) {
  return ruleName
    .replace(/_/g, ' ')
    .replace(/\b\w/g, c => c.toUpperCase())
}

function AlertItem({ alert }) {
  const isFiring = alert.state === 'firing'
  
  return (
    <div className={`alert-item ${alert.severity} ${isFiring ? '' : 'resolved'}`}>
      <div className="alert-header">
        <span className={`alert-severity ${alert.severity}`}>
          {alert.severity}
        </span>
        <span className={`alert-state ${alert.state}`}>
          {isFiring ? (
            <>
              <AlertTriangle size={10} style={{ marginRight: 4 }} />
              Firing
            </>
          ) : (
            <>
              <CheckCircle size={10} style={{ marginRight: 4 }} />
              Resolved
            </>
          )}
        </span>
      </div>
      <div className="alert-device">
        {alert.device_name || `Device ${alert.device_id}`}
        <span style={{ color: '#64748b', marginLeft: 8, fontSize: '0.75rem' }}>
          {alert.site}
        </span>
      </div>
      <div className="alert-message">
        {formatRuleName(alert.rule_name)}
      </div>
      <div className="alert-time">
        {isFiring ? (
          <>Fired {formatTimestamp(alert.fired_at)}</>
        ) : (
          <>
            Fired {formatTimestamp(alert.fired_at)} • 
            Resolved {formatTimestamp(alert.resolved_at)}
          </>
        )}
      </div>
    </div>
  )
}

function AlertsPanel({ alerts }) {
  if (!alerts || alerts.length === 0) {
    return (
      <div className="empty-state">
        <CheckCircle size={32} style={{ color: '#00ff9d', marginBottom: 8 }} />
        <div className="empty-state-title">All Clear</div>
        <div className="empty-state-desc">
          No active or recent alerts
        </div>
      </div>
    )
  }
  
  // Sort: firing first, then by fired_at descending
  const sortedAlerts = [...alerts].sort((a, b) => {
    if (a.state === 'firing' && b.state !== 'firing') return -1
    if (a.state !== 'firing' && b.state === 'firing') return 1
    return new Date(b.fired_at) - new Date(a.fired_at)
  })
  
  // Only show last 20 alerts
  const displayAlerts = sortedAlerts.slice(0, 20)
  
  return (
    <div className="alert-list">
      {displayAlerts.map(alert => (
        <AlertItem key={alert.id} alert={alert} />
      ))}
    </div>
  )
}

export default AlertsPanel
