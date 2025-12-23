import { useState, useEffect, useCallback } from 'react'
import { Activity } from 'lucide-react'
import DeviceTable from './components/DeviceTable'
import DeviceDetail from './components/DeviceDetail'
import AlertsPanel from './components/AlertsPanel'
import useWebSocket from './hooks/useWebSocket'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000'

function App() {
  const [devices, setDevices] = useState([])
  const [selectedDevice, setSelectedDevice] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [metrics, setMetrics] = useState([])
  const [loading, setLoading] = useState(true)
  
  // WebSocket connection
  const { isConnected, lastMessage } = useWebSocket(`${WS_URL}/ws/stream`)
  
  // Fetch initial data
  useEffect(() => {
    const fetchInitialData = async () => {
      try {
        const [devicesRes, alertsRes] = await Promise.all([
          fetch(`${API_URL}/devices`),
          fetch(`${API_URL}/alerts`)
        ])
        
        if (devicesRes.ok) {
          const devicesData = await devicesRes.json()
          setDevices(devicesData)
        }
        
        if (alertsRes.ok) {
          const alertsData = await alertsRes.json()
          setAlerts(alertsData)
        }
      } catch (error) {
        console.error('Failed to fetch initial data:', error)
      } finally {
        setLoading(false)
      }
    }
    
    fetchInitialData()
  }, [])
  
  // Handle WebSocket messages
  useEffect(() => {
    if (!lastMessage) return
    
    try {
      const data = JSON.parse(lastMessage)
      
      if (data.type === 'device_snapshot') {
        setDevices(data.devices)
      } else if (data.type === 'alert_update') {
        setAlerts(prev => {
          const existing = prev.findIndex(a => a.id === data.alert.id)
          if (existing >= 0) {
            const updated = [...prev]
            updated[existing] = data.alert
            return updated
          }
          return [data.alert, ...prev]
        })
      }
    } catch (error) {
      console.error('Failed to parse WebSocket message:', error)
    }
  }, [lastMessage])
  
  // Fetch metrics for selected device
  useEffect(() => {
    if (!selectedDevice) {
      setMetrics([])
      return
    }
    
    const fetchMetrics = async () => {
      try {
        const res = await fetch(
          `${API_URL}/metrics?device_id=${selectedDevice.id}&since_minutes=5`
        )
        if (res.ok) {
          const data = await res.json()
          setMetrics(data)
        }
      } catch (error) {
        console.error('Failed to fetch metrics:', error)
      }
    }
    
    fetchMetrics()
    
    // Refresh metrics every 2 seconds
    const interval = setInterval(fetchMetrics, 2000)
    return () => clearInterval(interval)
  }, [selectedDevice])
  
  // Calculate summary stats
  const stats = {
    up: devices.filter(d => d.latest_status === 'Up').length,
    degraded: devices.filter(d => d.latest_status === 'Degraded').length,
    down: devices.filter(d => d.latest_status === 'Down').length
  }
  
  const activeAlerts = alerts.filter(a => a.state === 'firing')
  
  if (loading) {
    return (
      <div className="app">
        <div className="loading">
          <div className="loading-spinner" />
        </div>
      </div>
    )
  }
  
  return (
    <div className="app">
      <header className="header">
        <div className="header-title">
          <div className="logo-icon">
            <Activity size={18} color="#0a0e14" />
          </div>
          <h1>Network Monitor</h1>
        </div>
        <div className="connection-status">
          <span className={`status-dot ${isConnected ? '' : 'disconnected'}`} />
          <span>{isConnected ? 'Live' : 'Disconnected'}</span>
        </div>
      </header>
      
      <main className="main-content">
        <div className="device-table-container panel">
          <div className="panel-header">
            <span className="panel-title">Devices</span>
            <div className="stats-summary">
              <div className="stat-item">
                <div className="stat-value up">{stats.up}</div>
                <div className="stat-label">Up</div>
              </div>
              <div className="stat-item">
                <div className="stat-value degraded">{stats.degraded}</div>
                <div className="stat-label">Degraded</div>
              </div>
              <div className="stat-item">
                <div className="stat-value down">{stats.down}</div>
                <div className="stat-label">Down</div>
              </div>
            </div>
          </div>
          <div className="panel-content">
            <DeviceTable
              devices={devices}
              selectedDevice={selectedDevice}
              onSelectDevice={setSelectedDevice}
            />
          </div>
        </div>
        
        <div className="device-detail-container panel">
          <div className="panel-header">
            <span className="panel-title">Device Details</span>
          </div>
          <div className="panel-content">
            <DeviceDetail
              device={selectedDevice}
              metrics={metrics}
            />
          </div>
        </div>
        
        <div className="alerts-container panel">
          <div className="panel-header">
            <span className="panel-title">
              Alerts {activeAlerts.length > 0 && `(${activeAlerts.length} active)`}
            </span>
          </div>
          <div className="panel-content">
            <AlertsPanel alerts={alerts} />
          </div>
        </div>
      </main>
    </div>
  )
}

export default App
