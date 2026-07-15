from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime

# --- Pydantic Models (For API Input/Output) ---

class Proxy(BaseModel):
    ip_address: str = Field(..., description="The IP address provided by NodeMaven")
    port: int = Field(..., description="The proxy port")
    protocol: str = Field("http", description="HTTP or SOCKS5")

class SessionMetrics(BaseModel):
    session_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    status: str  # e.g., "SUCCESS", "FAILED_TIMEOUT", "FAILED_JS"
    traffic_generated: int # Number of monetag impressions/clicks simulated
    geo_location: Optional[str] = None
    fingerprint_hash: str

class SystemHealth(BaseModel):
    cpu_load: float
    memory_usage_percent: float
    active_workers: int
    queue_depth: int

# --- SQLAlchemy Models (For Neon DB) ---

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

Base = declarative_base()

class TrafficLog(Base):
    __tablename__ = 'traffic_logs'
    id = Column(Integer, primary_key=True)
    session_id = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    status = Column(String, index=True, nullable=False)
    traffic_generated = Column(Integer, default=0)
    geo_location = Column(String, nullable=True)
    fingerprint_hash = Column(String, index=True, unique=True)

class IpUsageLog(Base):
    __tablename__ = 'ip_usage_logs'
    id = Column(Integer, primary_key=True)
    ip_address = Column(String, index=True, nullable=False)
    used_at = Column(DateTime, default=datetime.utcnow)
    is_successful = Column(Boolean, default=True)

# --- Base Models for External APIs (CyberNeurova/Nvidia Reporting) ---

class CyberNeurovaReport(BaseModel):
    total_traffic: int
    failure_rate: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class NvidiaMetrics(BaseModel):
    gpu_utilization: float = 0.0
    memory_used_gb: float = 0.0