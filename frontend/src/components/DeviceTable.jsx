import StatusBadge from './StatusBadge'

/**
 * Format a metric value with appropriate styling
 */
function formatMetric(value, unit, warningThreshold, criticalThreshold) {
  if (value === null || value === undefined) {
    return <span className="metric-value">--</span>
  }
  
  let className = 'metric-value'
  if (criticalThreshold && value >= criticalThreshold) {
    className += ' critical'
  } else if (warningThreshold && value >= warningThreshold) {
    className += ' warning'
  }
  
  return (
    <span className={className}>
      {typeof value === 'number' ? value.toFixed(1) : value}
      <span className="metric-unit">{unit}</span>
    </span>
  )
}

/**
 * Format timestamp to relative time
 */
function formatTimestamp(timestamp) {
  if (!timestamp) return '--'
  
  const date = new Date(timestamp)
  const now = new Date()
  const diffMs = now - date
  const diffSec = Math.floor(diffMs / 1000)
  
  if (diffSec < 5) return 'just now'
  if (diffSec < 60) return `${diffSec}s ago`
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`
  return `${Math.floor(diffSec / 3600)}h ago`
}

function DeviceTable({ devices, selectedDevice, onSelectDevice }) {
  if (!devices || devices.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-state-title">No devices found</div>
        <div className="empty-state-desc">
          Waiting for devices to be discovered...
        </div>
      </div>
    )
  }
  
  // Group devices by site
  const sites = [...new Set(devices.map(d => d.site))].sort()
  
  return (
    <table className="device-table">
      <thead>
        <tr>
          <th>Device</th>
          <th>Status</th>
          <th>Latency</th>
          <th>Loss</th>
          <th>Jitter</th>
          <th>Updated</th>
        </tr>
      </thead>
      <tbody>
        {devices.map(device => (
          <tr
            key={device.id}
            className={selectedDevice?.id === device.id ? 'selected' : ''}
            onClick={() => onSelectDevice(device)}
          >
            <td>
              <div className="device-name">{device.name}</div>
              <div className="device-site">{device.site}</div>
            </td>
            <td>
              <StatusBadge status={device.latest_status} />
            </td>
            <td>
              {formatMetric(device.latest_latency_ms, 'ms', 100, 150)}
            </td>
            <td>
              {formatMetric(device.latest_loss_pct, '%', 1, 3)}
            </td>
            <td>
              {formatMetric(device.latest_jitter_ms, 'ms', 10, 20)}
            </td>
            <td>
              <span className="timestamp">
                {formatTimestamp(device.last_updated)}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default DeviceTable
