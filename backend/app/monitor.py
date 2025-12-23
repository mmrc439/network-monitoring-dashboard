"""
Network Monitor - Real Device Monitoring with Demo Fallback
============================================================

This module handles both real device monitoring (via ICMP ping) and 
simulated demo data generation. It automatically falls back to demo 
mode if no real devices are configured.
"""

import asyncio
import logging
import random
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

import yaml
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import Device, Metric
from .config import settings

logger = logging.getLogger(__name__)

# ============================================================
# Configuration Loading
# ============================================================

class MonitorConfig:
    """Load and manage device configuration."""
    
    def __init__(self, config_path: str = None):
        self.config_path = config_path or self._find_config()
        self.mode = "auto"
        self.ping_count = 3
        self.ping_timeout = 2
        self.interval = 2
        self.devices: List[Dict[str, Any]] = []
        self._load_config()
    
    def _find_config(self) -> str:
        """Find the devices.yml config file."""
        possible_paths = [
            "/app/devices.yml",
            "/app/config/devices.yml",
            "./devices.yml",
            "./config/devices.yml",
        ]
        for path in possible_paths:
            if os.path.exists(path):
                return path
        return "/app/devices.yml"
    
    def _load_config(self):
        """Load configuration from YAML file."""
        if not os.path.exists(self.config_path):
            logger.warning(f"Config file not found: {self.config_path}, using demo mode")
            return
        
        try:
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f) or {}
            
            self.mode = config.get('mode', 'auto')
            
            ping_config = config.get('ping', {})
            self.ping_count = ping_config.get('count', 3)
            self.ping_timeout = ping_config.get('timeout', 2)
            self.interval = ping_config.get('interval', 2)
            
            # Load devices (filter out disabled ones)
            devices = config.get('devices', []) or []
            self.devices = [
                d for d in devices 
                if d.get('enabled', True) and d.get('ip_address')
            ]
            
            logger.info(f"Loaded config: mode={self.mode}, devices={len(self.devices)}")
            
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            self.devices = []
    
    def should_use_real_monitoring(self) -> bool:
        """Determine if we should use real monitoring."""
        if self.mode == "demo":
            return False
        if self.mode == "real":
            return True
        # Auto mode: use real if devices are defined
        return len(self.devices) > 0


# Global config instance
monitor_config = MonitorConfig()


# ============================================================
# Real Device Monitoring (Ping)
# ============================================================

class RealMonitor:
    """Monitor real devices using ICMP ping."""
    
    def __init__(self, config: MonitorConfig):
        self.config = config
        self._ping_available = self._check_ping_available()
    
    def _check_ping_available(self) -> bool:
        """Check if ping3 is available and working."""
        try:
            from ping3 import ping
            # Try a quick ping to localhost to verify it works
            result = ping("127.0.0.1", timeout=1)
            return result is not None or result == 0
        except PermissionError:
            logger.warning(
                "Ping requires elevated privileges. "
                "Run container with --cap-add=NET_RAW or use demo mode."
            )
            return False
        except Exception as e:
            logger.warning(f"Ping not available: {e}")
            return False
    
    def ping_device(self, ip_address: str) -> Dict[str, Any]:
        """Ping a device and return metrics."""
        if not self._ping_available:
            return self._fallback_metrics(ip_address)
        
        try:
            from ping3 import ping
            
            latencies = []
            successes = 0
            
            for _ in range(self.config.ping_count):
                try:
                    result = ping(ip_address, timeout=self.config.ping_timeout)
                    if result is not None and result is not False:
                        latencies.append(result * 1000)  # Convert to ms
                        successes += 1
                except Exception:
                    pass
            
            total_pings = self.config.ping_count
            loss_pct = ((total_pings - successes) / total_pings) * 100
            
            if latencies:
                avg_latency = sum(latencies) / len(latencies)
                # Calculate jitter as variance in latency
                if len(latencies) > 1:
                    jitter = max(latencies) - min(latencies)
                else:
                    jitter = 0
                
                # Determine status
                if loss_pct >= 100:
                    status = "Down"
                elif loss_pct > 10 or avg_latency > 200:
                    status = "Degraded"
                else:
                    status = "Up"
                
                return {
                    "latency_ms": round(avg_latency, 2),
                    "loss_pct": round(loss_pct, 2),
                    "jitter_ms": round(jitter, 2),
                    "status": status
                }
            else:
                # All pings failed
                return {
                    "latency_ms": 0,
                    "loss_pct": 100.0,
                    "jitter_ms": 0,
                    "status": "Down"
                }
                
        except Exception as e:
            logger.error(f"Error pinging {ip_address}: {e}")
            return self._fallback_metrics(ip_address)
    
    def _fallback_metrics(self, ip_address: str) -> Dict[str, Any]:
        """Generate fallback metrics when ping fails."""
        return {
            "latency_ms": 0,
            "loss_pct": 100.0,
            "jitter_ms": 0,
            "status": "Down"
        }


# ============================================================
# Demo Mode (Simulated Data)
# ============================================================

# Demo device configurations
DEMO_DEVICES = [
    {"name": "nyc-core-rtr-01", "site": "NYC-DC1", "ip_address": "10.1.1.1", "device_type": "router"},
    {"name": "nyc-core-rtr-02", "site": "NYC-DC1", "ip_address": "10.1.1.2", "device_type": "router"},
    {"name": "nyc-dist-sw-01", "site": "NYC-DC1", "ip_address": "10.1.2.1", "device_type": "switch"},
    {"name": "nyc-fw-01", "site": "NYC-DC1", "ip_address": "10.1.3.1", "device_type": "firewall"},
    {"name": "la-core-rtr-01", "site": "LA-DC2", "ip_address": "10.2.1.1", "device_type": "router"},
    {"name": "la-core-rtr-02", "site": "LA-DC2", "ip_address": "10.2.1.2", "device_type": "router"},
    {"name": "la-dist-sw-01", "site": "LA-DC2", "ip_address": "10.2.2.1", "device_type": "switch"},
    {"name": "chi-core-rtr-01", "site": "CHI-DC3", "ip_address": "10.3.1.1", "device_type": "router"},
    {"name": "chi-dist-sw-01", "site": "CHI-DC3", "ip_address": "10.3.2.1", "device_type": "switch"},
    {"name": "chi-fw-01", "site": "CHI-DC3", "ip_address": "10.3.3.1", "device_type": "firewall"},
]

# Track anomaly state per device for demo mode
demo_anomaly_state: Dict[int, Dict[str, Any]] = {}


class DemoMonitor:
    """Generate simulated metrics for demo mode."""
    
    def __init__(self):
        self.anomaly_state: Dict[int, Dict[str, Any]] = {}
    
    def get_demo_devices(self) -> List[Dict[str, Any]]:
        """Return the list of demo devices."""
        return DEMO_DEVICES
    
    def generate_metrics(self, device_id: int) -> Dict[str, Any]:
        """Generate realistic simulated metrics for a device."""
        # Initialize state if not exists
        if device_id not in self.anomaly_state:
            self.anomaly_state[device_id] = {
                "is_down": False,
                "down_duration": 0,
                "spike_active": False,
                "spike_duration": 0,
                "loss_burst_active": False,
                "loss_burst_duration": 0,
            }
        
        state = self.anomaly_state[device_id]
        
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
                logger.info(f"[DEMO] Device {device_id} recovered from outage")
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
        
        # Random anomaly injection
        if not state["is_down"] and not state["spike_active"] and not state["loss_burst_active"]:
            anomaly_roll = random.random()
            
            if anomaly_roll < 0.003:  # ~0.3% chance of outage
                state["is_down"] = True
                state["down_duration"] = random.randint(3, 8)
                logger.warning(f"[DEMO] Device {device_id} going DOWN")
                return {
                    "latency_ms": 0,
                    "loss_pct": 100.0,
                    "jitter_ms": 0,
                    "status": "Down"
                }
            elif anomaly_roll < 0.008:  # ~0.5% chance of latency spike
                state["spike_active"] = True
                state["spike_duration"] = random.randint(4, 10)
                base_latency = random.uniform(200, 500)
                status = "Degraded"
                logger.warning(f"[DEMO] Device {device_id} latency spike: {base_latency:.1f}ms")
            elif anomaly_roll < 0.013:  # ~0.5% chance of loss burst
                state["loss_burst_active"] = True
                state["loss_burst_duration"] = random.randint(4, 8)
                base_loss = random.uniform(5, 15)
                status = "Degraded"
                logger.warning(f"[DEMO] Device {device_id} loss burst: {base_loss:.1f}%")
        
        # Add natural variance
        latency = max(1, base_latency + random.uniform(-5, 5))
        loss = max(0, min(100, base_loss + random.uniform(-0.2, 0.2)))
        jitter = max(0, base_jitter + random.uniform(-1, 1))
        
        return {
            "latency_ms": round(latency, 2),
            "loss_pct": round(loss, 2),
            "jitter_ms": round(jitter, 2),
            "status": status
        }


# ============================================================
# Unified Monitor (Main Entry Point)
# ============================================================

class NetworkMonitor:
    """
    Unified network monitor that handles both real and demo monitoring.
    Automatically selects mode based on configuration.
    """
    
    def __init__(self):
        self.config = monitor_config
        self.real_monitor = RealMonitor(self.config)
        self.demo_monitor = DemoMonitor()
        self.use_real = self.config.should_use_real_monitoring()
        
        mode_str = "REAL" if self.use_real else "DEMO"
        logger.info(f"Network Monitor initialized in {mode_str} mode")
        
        if self.use_real:
            logger.info(f"Monitoring {len(self.config.devices)} real devices")
            for device in self.config.devices:
                logger.info(f"  - {device['name']} ({device['ip_address']})")
    
    def get_devices_to_seed(self) -> List[Dict[str, Any]]:
        """Get the list of devices to seed into the database."""
        if self.use_real:
            return [
                {
                    "name": d["name"],
                    "ip_address": d["ip_address"],
                    "site": d.get("site", "Default"),
                    "device_type": d.get("device_type", "router")
                }
                for d in self.config.devices
            ]
        else:
            return self.demo_monitor.get_demo_devices()
    
    def collect_metrics(self, device: Device) -> Dict[str, Any]:
        """Collect metrics for a device (real or simulated)."""
        if self.use_real:
            return self.real_monitor.ping_device(device.ip_address)
        else:
            return self.demo_monitor.generate_metrics(device.id)
    
    def get_interval(self) -> int:
        """Get the monitoring interval in seconds."""
        return self.config.interval


# Global monitor instance
network_monitor: Optional[NetworkMonitor] = None


def get_monitor() -> NetworkMonitor:
    """Get or create the global monitor instance."""
    global network_monitor
    if network_monitor is None:
        network_monitor = NetworkMonitor()
    return network_monitor


# ============================================================
# Database Operations
# ============================================================

def seed_devices(db: Session) -> List[Device]:
    """Seed the database with devices (real or demo)."""
    monitor = get_monitor()
    
    existing_count = db.query(Device).count()
    if existing_count > 0:
        # Check if we need to re-seed (mode changed)
        existing_devices = {d.name for d in db.query(Device).all()}
        new_devices = {d["name"] for d in monitor.get_devices_to_seed()}
        
        if existing_devices == new_devices:
            logger.debug(f"Database already has {existing_count} devices, skipping seed")
            return db.query(Device).all()
        else:
            # Clear existing devices and re-seed
            logger.info("Device configuration changed, re-seeding database")
            db.query(Device).delete()
            db.commit()
    
    devices = []
    for device_data in monitor.get_devices_to_seed():
        device = Device(**device_data)
        db.add(device)
        devices.append(device)
    
    db.commit()
    for device in devices:
        db.refresh(device)
    
    mode_str = "real" if monitor.use_real else "demo"
    logger.info(f"Seeded {len(devices)} {mode_str} devices")
    return devices


def collect_all_metrics(db: Session) -> List[Metric]:
    """Collect metrics for all devices."""
    monitor = get_monitor()
    devices = db.query(Device).all()
    metrics = []
    
    for device in devices:
        metric_data = monitor.collect_metrics(device)
        metric = Metric(
            device_id=device.id,
            timestamp=datetime.utcnow(),
            **metric_data
        )
        db.add(metric)
        metrics.append(metric)
    
    db.commit()
    return metrics


# ============================================================
# Async Runner
# ============================================================

async def run_monitor():
    """Async task that monitors devices at regular intervals."""
    monitor = get_monitor()
    interval = monitor.get_interval()
    
    mode_str = "REAL" if monitor.use_real else "DEMO"
    logger.info(f"Starting network monitor ({mode_str} mode) with {interval}s interval")
    
    while True:
        try:
            db = SessionLocal()
            try:
                # Ensure devices are seeded
                seed_devices(db)
                # Collect metrics
                metrics = collect_all_metrics(db)
                logger.debug(f"Collected {len(metrics)} metrics")
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error in monitor: {e}")
        
        await asyncio.sleep(interval)
