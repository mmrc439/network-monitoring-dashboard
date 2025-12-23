"""Alert engine with rule evaluation and lifecycle management."""
import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional, Callable

from sqlalchemy.orm import Session
from sqlalchemy import desc

from .database import SessionLocal
from .models import Device, Metric, Alert, Notification
from .config import settings

logger = logging.getLogger(__name__)

# Track consecutive violations per (device_id, rule_name)
violation_tracker: Dict[str, int] = {}
# Track consecutive clear samples for resolution
resolution_tracker: Dict[str, int] = {}


class AlertRule:
    """Base class for alert rules."""
    
    def __init__(
        self,
        name: str,
        severity: str,
        threshold_samples: int,
        check_fn: Callable[[Metric], bool],
        message_fn: Callable[[Device, Metric], str]
    ):
        self.name = name
        self.severity = severity
        self.threshold_samples = threshold_samples
        self.check_fn = check_fn
        self.message_fn = message_fn
    
    def evaluate(self, device: Device, metric: Metric) -> Optional[Dict[str, Any]]:
        """Evaluate the rule against a metric. Returns alert info if should fire."""
        key = f"{device.id}:{self.name}"
        
        if self.check_fn(metric):
            # Increment violation counter
            violation_tracker[key] = violation_tracker.get(key, 0) + 1
            # Reset resolution counter
            resolution_tracker[key] = 0
            
            if violation_tracker[key] >= self.threshold_samples:
                return {
                    "rule_name": self.name,
                    "severity": self.severity,
                    "message": self.message_fn(device, metric),
                    "consecutive_count": violation_tracker[key]
                }
        else:
            # Clear violation counter, increment resolution counter
            violation_tracker[key] = 0
            resolution_tracker[key] = resolution_tracker.get(key, 0) + 1
        
        return None
    
    def should_resolve(self, device_id: int) -> bool:
        """Check if an active alert should be resolved."""
        key = f"{device_id}:{self.name}"
        return resolution_tracker.get(key, 0) >= settings.resolution_samples


# Define alert rules
ALERT_RULES = [
    AlertRule(
        name="high_latency",
        severity="warning",
        threshold_samples=settings.high_latency_consecutive,
        check_fn=lambda m: m.latency_ms > settings.high_latency_threshold_ms,
        message_fn=lambda d, m: f"High latency detected on {d.name}: {m.latency_ms:.1f}ms (threshold: {settings.high_latency_threshold_ms}ms)"
    ),
    AlertRule(
        name="packet_loss",
        severity="warning",
        threshold_samples=settings.packet_loss_consecutive,
        check_fn=lambda m: m.loss_pct > settings.packet_loss_threshold_pct,
        message_fn=lambda d, m: f"Packet loss detected on {d.name}: {m.loss_pct:.1f}% (threshold: {settings.packet_loss_threshold_pct}%)"
    ),
    AlertRule(
        name="device_down",
        severity="critical",
        threshold_samples=settings.down_consecutive,
        check_fn=lambda m: m.status == "Down",
        message_fn=lambda d, m: f"Device {d.name} is DOWN - no response from {d.ip_address}"
    ),
]


def log_notification(db: Session, alert: Alert, action: str):
    """Log a notification attempt to console and database."""
    message = f"[ALERT {action.upper()}] {alert.severity.upper()}: {alert.message}"
    
    if action == "fired":
        logger.warning(message)
    else:
        logger.info(message)
    
    # Store in database
    notification = Notification(
        alert_id=alert.id,
        channel="console",
        message=message,
        success=1
    )
    db.add(notification)
    db.commit()


def evaluate_rules_for_metric(db: Session, device: Device, metric: Metric) -> List[Alert]:
    """Evaluate all rules for a new metric and manage alert lifecycle."""
    updated_alerts = []
    
    for rule in ALERT_RULES:
        # Check if there's an active alert for this device/rule
        active_alert = db.query(Alert).filter(
            Alert.device_id == device.id,
            Alert.rule_name == rule.name,
            Alert.state == "firing"
        ).first()
        
        # Evaluate the rule
        alert_info = rule.evaluate(device, metric)
        
        if alert_info:
            if active_alert:
                # Update consecutive count
                active_alert.consecutive_count = alert_info["consecutive_count"]
                db.commit()
            else:
                # Create new alert
                alert = Alert(
                    device_id=device.id,
                    rule_name=rule.name,
                    severity=alert_info["severity"],
                    state="firing",
                    message=alert_info["message"],
                    consecutive_count=alert_info["consecutive_count"]
                )
                db.add(alert)
                db.commit()
                db.refresh(alert)
                
                # Log notification
                log_notification(db, alert, "fired")
                updated_alerts.append(alert)
                logger.info(f"Alert fired: {rule.name} for device {device.name}")
        
        elif active_alert and rule.should_resolve(device.id):
            # Resolve the alert
            active_alert.state = "resolved"
            active_alert.resolved_at = datetime.utcnow()
            db.commit()
            
            # Log notification
            log_notification(db, active_alert, "resolved")
            updated_alerts.append(active_alert)
            logger.info(f"Alert resolved: {rule.name} for device {device.name}")
    
    return updated_alerts


def get_latest_metrics_per_device(db: Session) -> Dict[int, Metric]:
    """Get the most recent metric for each device."""
    devices = db.query(Device).all()
    latest_metrics = {}
    
    for device in devices:
        metric = db.query(Metric).filter(
            Metric.device_id == device.id
        ).order_by(desc(Metric.timestamp)).first()
        
        if metric:
            latest_metrics[device.id] = metric
    
    return latest_metrics


async def run_alert_engine():
    """Async task that evaluates alert rules continuously."""
    logger.info("Starting alert engine")
    
    last_processed: Dict[int, datetime] = {}
    
    while True:
        try:
            db = SessionLocal()
            try:
                devices = db.query(Device).all()
                
                for device in devices:
                    # Get latest metric
                    latest_metric = db.query(Metric).filter(
                        Metric.device_id == device.id
                    ).order_by(desc(Metric.timestamp)).first()
                    
                    if latest_metric:
                        # Only process new metrics
                        last_time = last_processed.get(device.id)
                        if last_time is None or latest_metric.timestamp > last_time:
                            evaluate_rules_for_metric(db, device, latest_metric)
                            last_processed[device.id] = latest_metric.timestamp
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error in alert engine: {e}")
        
        # Check slightly more frequently than metric generation
        await asyncio.sleep(1)
