import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend
} from 'recharts'
import StatusBadge from './StatusBadge'

/**
 * Custom tooltip for charts
 */
function CustomTooltip({ active, payload, label }) {
  if (!active || !payload || !payload.length) return null
  
  return (
    <div className="custom-tooltip">
      <div className="tooltip-label">{formatTime(label)}</div>
      {payload.map((entry, index) => (
        <div key={index} className="tooltip-value" style={{ color: entry.color }}>
          {entry.name}: {entry.value?.toFixed(2)} {entry.name === 'Latency' ? 'ms' : '%'}
        </div>
      ))}
    </div>
  )
}

/**
 * Format timestamp for chart display
 */
function formatTime(timestamp) {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  return date.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  })
}

/**
 * Format X-axis tick
 */
function formatXAxisTick(timestamp) {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  return date.toLocaleTimeString('en-US', {
    minute: '2-digit',
    second: '2-digit'
  })
}

function DeviceDetail({ device, metrics }) {
  if (!device) {
    return (
      <div className="empty-state">
        <div className="empty-state-title">Select a device</div>
        <div className="empty-state-desc">
          Click on a device in the table to view details
        </div>
      </div>
    )
  }
  
  // Prepare chart data
  const chartData = metrics.map(m => ({
    timestamp: m.timestamp,
    latency: m.latency_ms,
    loss: m.loss_pct
  }))
  
  return (
    <div className="device-detail">
      <div className="device-detail-header">
        <div className="device-detail-name">{device.name}</div>
        <div className="device-detail-meta">
          <span>{device.site}</span>
          <span>•</span>
          <span>{device.ip_address}</span>
          <span>•</span>
          <StatusBadge status={device.latest_status} />
        </div>
      </div>
      
      <div className="chart-container">
        <div className="chart-title">Latency & Packet Loss (Last 5 Minutes)</div>
        {chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={chartData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
              <XAxis
                dataKey="timestamp"
                tickFormatter={formatXAxisTick}
                stroke="#64748b"
                tick={{ fontSize: 10 }}
                interval="preserveStartEnd"
              />
              <YAxis
                yAxisId="latency"
                orientation="left"
                stroke="#00d4ff"
                tick={{ fontSize: 10 }}
                tickFormatter={(v) => `${v}ms`}
                domain={[0, 'auto']}
              />
              <YAxis
                yAxisId="loss"
                orientation="right"
                stroke="#ff7b00"
                tick={{ fontSize: 10 }}
                tickFormatter={(v) => `${v}%`}
                domain={[0, 'auto']}
              />
              <Tooltip content={<CustomTooltip />} />
              <Legend
                wrapperStyle={{ fontSize: '11px', color: '#94a3b8' }}
              />
              <Line
                yAxisId="latency"
                type="monotone"
                dataKey="latency"
                name="Latency"
                stroke="#00d4ff"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4, fill: '#00d4ff' }}
              />
              <Line
                yAxisId="loss"
                type="monotone"
                dataKey="loss"
                name="Loss"
                stroke="#ff7b00"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4, fill: '#ff7b00' }}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="empty-state">
            <div className="empty-state-desc">No metrics data available</div>
          </div>
        )}
      </div>
      
      <div className="chart-container" style={{ marginTop: '16px' }}>
        <div className="chart-title">Current Metrics</div>
        <div className="stats-summary">
          <div className="stat-item">
            <div className={`stat-value ${device.latest_latency_ms > 150 ? 'down' : device.latest_latency_ms > 100 ? 'degraded' : ''}`}>
              {device.latest_latency_ms?.toFixed(1) || '--'}
            </div>
            <div className="stat-label">Latency (ms)</div>
          </div>
          <div className="stat-item">
            <div className={`stat-value ${device.latest_loss_pct > 3 ? 'down' : device.latest_loss_pct > 1 ? 'degraded' : ''}`}>
              {device.latest_loss_pct?.toFixed(2) || '--'}
            </div>
            <div className="stat-label">Loss (%)</div>
          </div>
          <div className="stat-item">
            <div className={`stat-value ${device.latest_jitter_ms > 20 ? 'down' : device.latest_jitter_ms > 10 ? 'degraded' : ''}`}>
              {device.latest_jitter_ms?.toFixed(1) || '--'}
            </div>
            <div className="stat-label">Jitter (ms)</div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default DeviceDetail
