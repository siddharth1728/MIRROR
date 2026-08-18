from sqlalchemy import Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import relationship
from backend.database import Base

class SystemModel(Base):
    __tablename__ = "systems"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, index=True)

    services = relationship("ServiceModel", back_populates="system", cascade="all, delete-orphan")
    dependencies = relationship("DependencyModel", back_populates="system", cascade="all, delete-orphan")


class ServiceModel(Base):
    __tablename__ = "services"

    pk = Column(Integer, primary_key=True, index=True, autoincrement=True)
    id_str = Column(String, index=True) # The string id like "api"
    system_id = Column(String, ForeignKey("systems.id"))
    name = Column(String)
    capacity = Column(Float)
    latency = Column(Float)
    health = Column(String, default="healthy")

    system = relationship("SystemModel", back_populates="services")


class DependencyModel(Base):
    __tablename__ = "dependencies"

    pk = Column(Integer, primary_key=True, index=True, autoincrement=True)
    system_id = Column(String, ForeignKey("systems.id"))
    source = Column(String)
    target = Column(String)

    system = relationship("SystemModel", back_populates="dependencies")


class EventModel(Base):
    __tablename__ = "events"

    id = Column(String, primary_key=True, index=True)
    type = Column(String, index=True)
    message = Column(String)
    timestamp = Column(Float)
    service = Column(String, nullable=True)


class SimulationRunModel(Base):
    __tablename__ = "simulation_runs"
    
    id = Column(String, primary_key=True, index=True)
    system_id = Column(String, index=True)
    started_at = Column(Float, index=True)
    completed_at = Column(Float)
    traffic = Column(Float)
    system_health = Column(String)
    average_latency = Column(Float)
    error_rate = Column(Float)
    status = Column(String, default="completed")

