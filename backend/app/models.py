"""SQLAlchemy models for the network monitor."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Enum, ForeignKey, Index
from sqlalchemy.orm import relationship
import enum

from .database import Base


class DeviceStatus(str, enum.Enum):
    """Device status enumeration."""
    UP = "Up"
    DEGRADED = "Degraded"
    DOWN = "Down"


class AlertState(str, enum.Enum):
    """Alert state enumeration."""
    FIRING = "firing"
    RESOLVED = "resolved"


class AlertSeverity(str, enum.Enum):
    """Alert severity enumeration."""
    WARNING = "warning"
    CRITICAL = "critical"


class Device(Base):
    """Network device model."""
    __tablename__ = "devices"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    site = Column(String(100), nullable=False, index=True)
    ip_address = Column(String(45), nullable=False)
    device_type = Column(String(50), nullable=False, default="router")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    metrics = relationship("Metric", back_populates="device", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="device", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Device(name={self.name}, site={self.site})>"


class Metric(Base):
    """Network metrics model."""
    __tablename__ = "metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    latency_ms = Column(Float, nullable=False)
    loss_pct = Column(Float, nullable=False)
    jitter_ms = Column(Float, nullable=False)
    status = Column(String(20), nullable=False, default="Up")
    
    # Relationships
    device = relationship("Device", back_populates="metrics")
    
    # Composite index for efficient queries
    __table_args__ = (
        Index("idx_metrics_device_timestamp", "device_id", "timestamp"),
    )
    
    def __repr__(self):
        return f"<Metric(device_id={self.device_id}, latency={self.latency_ms}ms)>"


class Alert(Base):
    """Alert model."""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    rule_name = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False, default="warning")
    state = Column(String(20), nullable=False, default="firing", index=True)
    message = Column(String(500), nullable=False)
    fired_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)
    consecutive_count = Column(Integer, default=1)
    
    # Relationships
    device = relationship("Device", back_populates="alerts")
    
    # Composite index for efficient queries
    __table_args__ = (
        Index("idx_alerts_device_rule_state", "device_id", "rule_name", "state"),
    )
    
    def __repr__(self):
        return f"<Alert(device_id={self.device_id}, rule={self.rule_name}, state={self.state})>"


class Notification(Base):
    """Notification attempt log model."""
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(Integer, ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False)
    channel = Column(String(50), nullable=False, default="console")
    message = Column(String(500), nullable=False)
    sent_at = Column(DateTime, default=datetime.utcnow)
    success = Column(Integer, default=1)  # SQLite doesn't have boolean
    
    def __repr__(self):
        return f"<Notification(alert_id={self.alert_id}, channel={self.channel})>"
