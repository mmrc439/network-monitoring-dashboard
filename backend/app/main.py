"""FastAPI application with REST API and WebSocket support."""
import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import desc

from .database import get_db, init_db, SessionLocal
from .models import Device, Metric, Alert
from .schemas import (
    DeviceResponse, DeviceWithLatestMetrics, MetricResponse,
    AlertResponse, HealthResponse
)
from .monitor import run_monitor, seed_devices, get_monitor
from .alert_engine import run_alert_engine
from .cleanup import run_cleanup_job

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# WebSocket connection manager
class ConnectionManager:
    """Manages WebSocket connections."""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """Send message to all connected clients."""
        if not self.active_connections:
            return
        
        message_text = json.dumps(message, default=str)
        disconnected = []
        
        for connection in self.active_connections:
            try:
                await connection.send_text(message_text)
            except Exception as e:
                logger.warning(f"Failed to send to WebSocket: {e}")
                disconnected.append(connection)
        
        # Clean up disconnected clients
        for conn in disconnected:
            self.disconnect(conn)


manager = ConnectionManager()


async def broadcast_device_snapshot():
    """Broadcast device snapshot to all WebSocket clients."""
    while True:
        try:
            db = SessionLocal()
            try:
                devices_with_metrics = get_devices_with_latest_metrics(db)
                
                message = {
                    "type": "device_snapshot",
                    "devices": [
                        {
                            "id": d.id,
                            "name": d.name,
                            "site": d.site,
                            "ip_address": d.ip_address,
                            "device_type": d.device_type,
                            "latest_latency_ms": d.latest_latency_ms,
                            "latest_loss_pct": d.latest_loss_pct,
                            "latest_jitter_ms": d.latest_jitter_ms,
                            "latest_status": d.latest_status,
                            "last_updated": d.last_updated.isoformat() if d.last_updated else None
                        }
                        for d in devices_with_metrics
                    ],
                    "timestamp": datetime.utcnow().isoformat()
                }
                
                await manager.broadcast(message)
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error broadcasting device snapshot: {e}")
        
        await asyncio.sleep(2)


async def broadcast_alert_updates():
    """Broadcast alert state changes to all WebSocket clients."""
    last_check: Dict[int, str] = {}  # alert_id -> state
    
    while True:
        try:
            db = SessionLocal()
            try:
                # Check for new or updated alerts
                alerts = db.query(Alert).all()
                
                for alert in alerts:
                    last_state = last_check.get(alert.id)
                    current_state = alert.state
                    
                    if last_state != current_state:
                        # State changed or new alert
                        device = db.query(Device).filter(Device.id == alert.device_id).first()
                        
                        message = {
                            "type": "alert_update",
                            "alert": {
                                "id": alert.id,
                                "device_id": alert.device_id,
                                "device_name": device.name if device else "Unknown",
                                "site": device.site if device else "Unknown",
                                "rule_name": alert.rule_name,
                                "severity": alert.severity,
                                "state": alert.state,
                                "message": alert.message,
                                "fired_at": alert.fired_at.isoformat(),
                                "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
                                "consecutive_count": alert.consecutive_count
                            },
                            "timestamp": datetime.utcnow().isoformat()
                        }
                        
                        await manager.broadcast(message)
                        last_check[alert.id] = current_state
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error broadcasting alert updates: {e}")
        
        await asyncio.sleep(1)


# Need to import Dict for type hints
from typing import Dict


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting Network Monitor Backend...")
    
    # Initialize database
    init_db()
    
    # Seed demo devices
    db = SessionLocal()
    try:
        seed_devices(db)
    finally:
        db.close()
    
    # Start background tasks
    monitor_task = asyncio.create_task(run_monitor())
    alert_task = asyncio.create_task(run_alert_engine())
    cleanup_task = asyncio.create_task(run_cleanup_job())
    broadcast_devices_task = asyncio.create_task(broadcast_device_snapshot())
    broadcast_alerts_task = asyncio.create_task(broadcast_alert_updates())
    
    logger.info("All background tasks started")
    
    yield
    
    # Shutdown
    logger.info("Shutting down...")
    monitor_task.cancel()
    alert_task.cancel()
    cleanup_task.cancel()
    broadcast_devices_task.cancel()
    broadcast_alerts_task.cancel()


app = FastAPI(
    title="Network Monitor API",
    description="Real-time network monitoring dashboard API",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Helper functions
def get_devices_with_latest_metrics(db: Session) -> List[DeviceWithLatestMetrics]:
    """Get all devices with their latest metrics attached."""
    devices = db.query(Device).all()
    result = []
    
    for device in devices:
        latest_metric = db.query(Metric).filter(
            Metric.device_id == device.id
        ).order_by(desc(Metric.timestamp)).first()
        
        device_data = DeviceWithLatestMetrics(
            id=device.id,
            name=device.name,
            site=device.site,
            ip_address=device.ip_address,
            device_type=device.device_type,
            created_at=device.created_at,
            latest_latency_ms=latest_metric.latency_ms if latest_metric else None,
            latest_loss_pct=latest_metric.loss_pct if latest_metric else None,
            latest_jitter_ms=latest_metric.jitter_ms if latest_metric else None,
            latest_status=latest_metric.status if latest_metric else "Unknown",
            last_updated=latest_metric.timestamp if latest_metric else None
        )
        result.append(device_data)
    
    return result


# REST API Endpoints
@app.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    """Health check endpoint."""
    device_count = db.query(Device).count()
    active_alerts = db.query(Alert).filter(Alert.state == "firing").count()
    
    # Get monitoring mode
    monitor = get_monitor()
    is_demo = not monitor.use_real
    
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        database="connected",
        demo_mode=is_demo,
        device_count=device_count,
        active_alerts=active_alerts
    )


@app.get("/devices", response_model=List[DeviceWithLatestMetrics])
def list_devices(db: Session = Depends(get_db)):
    """List all devices with latest metrics."""
    return get_devices_with_latest_metrics(db)


@app.get("/metrics", response_model=List[MetricResponse])
def get_metrics(
    device_id: Optional[int] = Query(None, description="Filter by device ID"),
    since_minutes: int = Query(5, description="Get metrics from last N minutes"),
    db: Session = Depends(get_db)
):
    """Get recent metrics, optionally filtered by device."""
    since = datetime.utcnow() - timedelta(minutes=since_minutes)
    
    query = db.query(Metric).filter(Metric.timestamp >= since)
    
    if device_id:
        query = query.filter(Metric.device_id == device_id)
    
    metrics = query.order_by(Metric.timestamp.asc()).all()
    return metrics


@app.get("/alerts", response_model=List[AlertResponse])
def list_alerts(
    state: Optional[str] = Query(None, description="Filter by state: active, resolved"),
    db: Session = Depends(get_db)
):
    """List alerts, optionally filtered by state."""
    query = db.query(Alert)
    
    if state:
        if state == "active":
            query = query.filter(Alert.state == "firing")
        elif state == "resolved":
            query = query.filter(Alert.state == "resolved")
    
    alerts = query.order_by(desc(Alert.fired_at)).all()
    
    # Add device info to each alert
    result = []
    for alert in alerts:
        device = db.query(Device).filter(Device.id == alert.device_id).first()
        alert_response = AlertResponse(
            id=alert.id,
            device_id=alert.device_id,
            rule_name=alert.rule_name,
            severity=alert.severity,
            state=alert.state,
            message=alert.message,
            fired_at=alert.fired_at,
            resolved_at=alert.resolved_at,
            consecutive_count=alert.consecutive_count,
            device_name=device.name if device else None,
            site=device.site if device else None
        )
        result.append(alert_response)
    
    return result


# WebSocket endpoint
@app.websocket("/ws/stream")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates."""
    await manager.connect(websocket)
    
    try:
        while True:
            # Keep connection alive and handle incoming messages
            try:
                data = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=30.0
                )
                # Handle ping/pong or other messages if needed
                if data == "ping":
                    await websocket.send_text("pong")
            except asyncio.TimeoutError:
                # Send heartbeat
                try:
                    await websocket.send_text(json.dumps({"type": "heartbeat"}))
                except Exception:
                    break
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)
