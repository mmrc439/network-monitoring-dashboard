"""Demo metrics generator with anomaly injection."""
import asyncio
import random
import logging
from datetime import datetime
from typing import List, Dict, Any

from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import Device, Metric
from .config import settings

logger = logging.getLogger(__name__)

# Demo device configurations
DEMO_DEVICES = [
    # NYC Data Center
    {"name": "nyc-core-rtr-01", "site": "NYC-DC1", "ip_address": "10.1.1.1", "device_type": "router"},
    {"name": "nyc-core-rtr-02", "site": "NYC-DC1", "ip_address": "10.1.1.2", "device_type": "router"},
    {"name": "nyc-dist-sw-01", "site": "NYC-DC1", "ip_address": "10.1.2.1", "device_type": "switch"},
    {"name": "nyc-fw-01", "site": "NYC-DC1", "ip_address": "10.1.3.1", "device_type": "firewall"},
    
    # LA Data Center
    {"name": "la-core-rtr-01", "site": "LA-DC2", "ip_address": "10.2.1.1", "device_type": "router"},
    {"name": "la-core-rtr-02", "site": "LA-DC2", "ip_address": "10.2.1.2", "device_type": "router"},
    {"name": "la-dist-sw-01", "site": "LA-DC2", "ip_address": "10.2.2.1", "device_type": "switch"},
    
    # Chicago Data Center
    {"name": "chi-core-rtr-01", "site": "CHI-DC3", "ip_address": "10.3.1.1", "device_type": "router"},
    {"name": "chi-dist-sw-01", "site": "CHI-DC3", "ip_address": "10.3.2.1", "device_type": "switch"},
    {"name": "chi-fw-01", "site": "CHI-DC3", "ip_address": "10.3.3.1", "device_type": "firewall"},
]

# Track anomaly state per device
device_anomaly_state: Dict[int, Dict[str, Any]] = {}


def seed_devices(db: Session) -> List[Device]:
    """Seed the database with demo devices if empty."""
    existing_count = db.query(Device).count()
    if existing_count > 0:
        logger.info(f"Database already has {existing_count} devices, skipping seed")
        return db.query(Device).all()
    
    devices = []
    for device_data in DEMO_DEVICES:
        device = Device(**device_data)
        db.add(device)
        devices.append(device)
    
    db.commit()
    for device in devices:
        db.refresh(device)
        # Initialize anomaly state
        device_anomaly_state[device.id] = {
            "is_down": False,
            "down_duration": 0,
            "spike_active": False,
            "spike_duration": 0,
            "loss_burst_active": False,
            "loss_burst_duration": 0,
        }
    
    logger.info(f"Seeded {len(devices)} demo devices")
    return devices


def generate_metrics_for_device(device_id: int) -> Dict[str, Any]:
    """Generate realistic metrics for a device with anomaly injection."""
    # Initialize state if not exists
    if device_id not in device_anomaly_state:
        device_anomaly_state[device_id] = {
            "is_down": False,
            "down_duration": 0,
            "spike_active": False,
            "spike_duration": 0,
            "loss_burst_active": False,
            "loss_burst_duration": 0,
        }
    
    state = device_anomaly_state[device_id]
    
    # Base metrics (normal operation)
    base_latency = random.uniform(15, 45)
    base_loss = random.uniform(0, 0.5)
    base_jitter = random.uniform(1, 8)
    status = "Up"
    
    # Check for ongoing anomalies
    if state["is_down"]:
        state["down_duration"] -= 1
        if state["down_duration"] <= 0:
            state["is_down"] = False
            logger.info(f"Device {device_id} recovered from outage")
        else:
            return {
                "latency_ms": 0,
                "loss_pct": 100.0,
                "jitter_ms": 0,
                "status": "Down"
            }
    
    if state["spike_active"]:
        state["spike_duration"] -= 1
        if state["spike_duration"] <= 0:
            state["spike_active"] = False
        else:
            base_latency = random.uniform(200, 500)
            status = "Degraded"
    
    if state["loss_burst_active"]:
        state["loss_burst_duration"] -= 1
        if state["loss_burst_duration"] <= 0:
            state["loss_burst_active"] = False
        else:
            base_loss = random.uniform(5, 15)
            if status == "Up":
                status = "Degraded"
    
    # Random anomaly injection (approximately 1-2 per minute across all devices)
    # With 10 devices and 2-second intervals, we have ~300 samples/minute
    # We want 1-2 anomalies per minute total, so ~0.5% chance per sample
    
    if not state["is_down"] and not state["spike_active"] and not state["loss_burst_active"]:
        anomaly_roll = random.random()
        
        if anomaly_roll < 0.003:  # ~0.3% chance of outage
            state["is_down"] = True
            state["down_duration"] = random.randint(3, 8)  # 6-16 seconds
            logger.warning(f"Device {device_id} going DOWN for {state['down_duration']} samples")
            return {
                "latency_ms": 0,
                "loss_pct": 100.0,
                "jitter_ms": 0,
                "status": "Down"
            }
        elif anomaly_roll < 0.008:  # ~0.5% chance of latency spike
            state["spike_active"] = True
            state["spike_duration"] = random.randint(4, 10)  # 8-20 seconds
            base_latency = random.uniform(200, 500)
            status = "Degraded"
            logger.warning(f"Device {device_id} latency spike: {base_latency:.1f}ms")
        elif anomaly_roll < 0.013:  # ~0.5% chance of loss burst
            state["loss_burst_active"] = True
            state["loss_burst_duration"] = random.randint(4, 8)  # 8-16 seconds
            base_loss = random.uniform(5, 15)
            status = "Degraded"
            logger.warning(f"Device {device_id} loss burst: {base_loss:.1f}%")
    
    # Add some natural variance
    latency = max(1, base_latency + random.uniform(-5, 5))
    loss = max(0, min(100, base_loss + random.uniform(-0.2, 0.2)))
    jitter = max(0, base_jitter + random.uniform(-1, 1))
    
    return {
        "latency_ms": round(latency, 2),
        "loss_pct": round(loss, 2),
        "jitter_ms": round(jitter, 2),
        "status": status
    }


def generate_all_metrics(db: Session) -> List[Metric]:
    """Generate metrics for all devices."""
    devices = db.query(Device).all()
    metrics = []
    
    for device in devices:
        metric_data = generate_metrics_for_device(device.id)
        metric = Metric(
            device_id=device.id,
            timestamp=datetime.utcnow(),
            **metric_data
        )
        db.add(metric)
        metrics.append(metric)
    
    db.commit()
    return metrics


async def run_demo_generator():
    """Async task that generates metrics at regular intervals."""
    logger.info(f"Starting demo generator with {settings.demo_interval_seconds}s interval")
    
    while True:
        try:
            db = SessionLocal()
            try:
                # Ensure devices are seeded
                seed_devices(db)
                # Generate metrics
                metrics = generate_all_metrics(db)
                logger.debug(f"Generated {len(metrics)} metrics")
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error in demo generator: {e}")
        
        await asyncio.sleep(settings.demo_interval_seconds)
