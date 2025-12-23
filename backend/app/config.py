"""Application configuration settings."""
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database
    database_url: str = "sqlite:///./data/network_monitor.db"
    
    # Demo generator settings
    demo_interval_seconds: int = 2
    metrics_retention_hours: int = 24
    
    # Alert thresholds
    high_latency_threshold_ms: float = 150.0
    high_latency_consecutive: int = 3
    
    packet_loss_threshold_pct: float = 3.0
    packet_loss_consecutive: int = 3
    
    down_consecutive: int = 2
    
    # Alert resolution
    resolution_samples: int = 3
    
    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
