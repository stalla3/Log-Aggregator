"""
Database models and connection management for the Distributed Log Aggregator.

Uses SQLAlchemy for ORM and Alembic for migrations.
"""

import asyncio
from datetime import datetime
from typing import AsyncGenerator, Optional

from sqlalchemy import (
    Boolean, Column, DateTime, Integer, String, Text, 
    ForeignKey, Index, create_engine, MetaData
)
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from sqlalchemy.sql import text

from .config import get_settings

# Database configuration
settings = get_settings()

# Create base class for models
Base = declarative_base()

# Metadata for Alembic
metadata = MetaData()


class TenantModel(Base):
    """Tenant database model."""
    
    __tablename__ = "tenants"
    
    id = Column(String(50), primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    api_key = Column(String(255), unique=True, nullable=False, index=True)
    rate_limit_per_minute = Column(Integer, default=1000)
    rate_limit_burst = Column(Integer, default=100)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    retention_days = Column(Integer, default=30)
    
    # Relationships
    saved_queries = relationship("SavedQueryModel", back_populates="tenant")
    
    def __repr__(self):
        return f"<Tenant(id='{self.id}', name='{self.name}')>"


class SavedQueryModel(Base):
    """Saved query database model."""
    
    __tablename__ = "saved_queries"
    
    id = Column(String(36), primary_key=True, index=True)
    tenant_id = Column(String(50), ForeignKey("tenants.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    query_string = Column(Text, nullable=False)
    schedule = Column(String(100))  # Cron expression
    notification_webhook = Column(String(500))
    notification_email = Column(String(255))
    threshold = Column(Integer)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_run = Column(DateTime)
    
    # Relationships
    tenant = relationship("TenantModel", back_populates="saved_queries")
    
    def __repr__(self):
        return f"<SavedQuery(id='{self.id}', name='{self.name}', tenant='{self.tenant_id}')>"


class LogMetadataModel(Base):
    """Log metadata for tracking ingestion and indexing."""
    
    __tablename__ = "log_metadata"
    
    id = Column(String(36), primary_key=True, index=True)
    tenant_id = Column(String(50), nullable=False, index=True)
    stream_id = Column(String(255), unique=True, nullable=False, index=True)
    index_name = Column(String(255), nullable=False, index=True)
    ingested_at = Column(DateTime, default=datetime.utcnow)
    indexed_at = Column(DateTime)
    status = Column(String(50), default="ingested")  # ingested, indexed, failed
    
    def __repr__(self):
        return f"<LogMetadata(id='{self.id}', stream_id='{self.stream_id}', status='{self.status}')>"


# Create indexes for better performance
Index("idx_tenants_api_key", TenantModel.api_key)
Index("idx_tenants_active", TenantModel.is_active)
Index("idx_saved_queries_tenant", SavedQueryModel.tenant_id)
Index("idx_saved_queries_active", SavedQueryModel.is_active)
Index("idx_log_metadata_tenant", LogMetadataModel.tenant_id)
Index("idx_log_metadata_stream", LogMetadataModel.stream_id)
Index("idx_log_metadata_status", LogMetadataModel.status)


# Database connection management
class DatabaseManager:
    """Manages database connections and sessions."""
    
    def __init__(self):
        self.engine = None
        self.async_engine = None
        self.session_factory = None
        self.async_session_factory = None
    
    def init_sync(self):
        """Initialize synchronous database connection."""
        self.engine = create_engine(
            settings.postgres_url,
            pool_size=settings.db_pool_size,
            max_overflow=0,
            echo=settings.debug
        )
        self.session_factory = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False
        )
    
    def init_async(self):
        """Initialize asynchronous database connection."""
        # Convert postgresql:// to postgresql+asyncpg:// for async
        async_url = settings.postgres_url.replace(
            "postgresql://", "postgresql+asyncpg://"
        )
        
        self.async_engine = create_async_engine(
            async_url,
            pool_size=settings.db_pool_size,
            max_overflow=0,
            echo=settings.debug
        )
        self.async_session_factory = async_sessionmaker(
            bind=self.async_engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
    
    def get_sync_session(self):
        """Get a synchronous database session."""
        if not self.session_factory:
            self.init_sync()
        return self.session_factory()
    
    async def get_async_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get an asynchronous database session."""
        if not self.async_session_factory:
            self.init_async()
        
        async with self.async_session_factory() as session:
            try:
                yield session
            finally:
                await session.close()
    
    def create_tables(self):
        """Create all database tables."""
        if not self.engine:
            self.init_sync()
        Base.metadata.create_all(bind=self.engine)
    
    async def create_tables_async(self):
        """Create all database tables asynchronously."""
        if not self.async_engine:
            self.init_async()
        
        async with self.async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    
    def drop_tables(self):
        """Drop all database tables."""
        if not self.engine:
            self.init_sync()
        Base.metadata.drop_all(bind=self.engine)
    
    async def drop_tables_async(self):
        """Drop all database tables asynchronously."""
        if not self.async_engine:
            self.init_async()
        
        async with self.async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    
    def close(self):
        """Close database connections."""
        if self.engine:
            self.engine.dispose()
        if self.async_engine:
            asyncio.create_task(self.async_engine.dispose())


# Global database manager instance
db_manager = DatabaseManager()


def get_db():
    """Dependency for getting database session."""
    db = db_manager.get_sync_session()
    try:
        yield db
    finally:
        db.close()


async def get_async_db():
    """Dependency for getting async database session."""
    async for session in db_manager.get_async_session():
        yield session


def init_database():
    """Initialize the database with tables."""
    db_manager.create_tables()


async def init_database_async():
    """Initialize the database with tables asynchronously."""
    await db_manager.create_tables_async()


def close_database():
    """Close database connections."""
    db_manager.close()


# Database utilities
async def check_database_health() -> bool:
    """Check if the database is healthy."""
    try:
        async for session in db_manager.get_async_session():
            result = await session.execute(text("SELECT 1"))
            return result.scalar() == 1
    except Exception:
        return False


async def get_database_stats() -> dict:
    """Get database statistics."""
    try:
        async for session in db_manager.get_async_session():
            # Get table counts
            tenant_count = await session.execute(
                text("SELECT COUNT(*) FROM tenants")
            )
            saved_query_count = await session.execute(
                text("SELECT COUNT(*) FROM saved_queries")
            )
            log_metadata_count = await session.execute(
                text("SELECT COUNT(*) FROM log_metadata")
            )
            
            return {
                "tenants": tenant_count.scalar(),
                "saved_queries": saved_query_count.scalar(),
                "log_metadata": log_metadata_count.scalar(),
                "status": "healthy"
            }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }
