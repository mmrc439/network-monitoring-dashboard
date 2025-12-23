"""Pydantic schemas for API request/response validation."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


# Device schemas
class DeviceBase(BaseModel):
    """Base device schema."""
    name: str
    site: str
    ip_address: str
    device_type: str = "router"


class DeviceCreate(DeviceBase):
    """Schema for creating a device."""
    pass


class DeviceResponse(DeviceBase):
    """Schema for device response."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    created_at: datetime


class DeviceWithLatestMetrics(DeviceResponse):
    """Device with latest metrics attached."""
    latest_latency_ms: Optional[float] = None
    latest_loss_pct: Optional[float] = None
    latest_jitter_ms: Optional[float] = None
    latest_status: str = "Unknown"
    last_updated: Optional[datetime] = None


# Metric schemas
class MetricBase(BaseModel):
    """Base metric schema."""
    latency_ms: float
    loss_pct: float
    jitter_ms: float
    status: str = "Up"


class MetricCreate(MetricBase):
    """Schema for creating a metric."""
    device_id: int


class MetricResponse(MetricBase):
    """Schema for metric response."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    device_id: int
    timestamp: datetime


# Alert schemas
class AlertBase(BaseModel):
    """Base alert schema."""
    rule_name: str
    severity: str
    message: str


class AlertResponse(AlertBase):
    """Schema for alert response."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    device_id: int
    state: str
    fired_at: datetime
    resolved_at: Optional[datetime] = None
    consecutive_count: int
    device_name: Optional[str] = None
    site: Optional[str] = None


# WebSocket message schemas
class WSDeviceSnapshot(BaseModel):
    """WebSocket message for device snapshot."""
    type: str = "device_snapshot"
    devices: List[DeviceWithLatestMetrics]
    timestamp: datetime


class WSAlertUpdate(BaseModel):
    """WebSocket message for alert updates."""
    type: str = "alert_update"
    alert: AlertResponse
    timestamp: datetime


class WSMessage(BaseModel):
    """Generic WebSocket message."""
    type: str
    data: dict
    timestamp: datetime


# Health check schema
class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "healthy"
    version: str = "1.0.0"
    database: str = "connected"
    demo_mode: bool = True
    device_count: int = 0
    active_alerts: int = 0
