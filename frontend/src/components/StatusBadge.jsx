/**
 * Status badge component for device status display
 */
function StatusBadge({ status }) {
  const normalizedStatus = (status || 'Unknown').toLowerCase()
  
  let className = 'status-badge '
  switch (normalizedStatus) {
    case 'up':
      className += 'up'
      break
    case 'degraded':
      className += 'degraded'
      break
    case 'down':
      className += 'down'
      break
    default:
      className += 'unknown'
  }
  
  return (
    <span className={className}>
      <span className="status-indicator" />
      {status || 'Unknown'}
    </span>
  )
}

export default StatusBadge
