"""
PostgreSQL database integration for MCP context storage
"""

import os
import asyncpg
import json
from typing import List, Optional, Dict, Any
from datetime import datetime
from .schemas.context_packet import ContextPacket, ServiceStatus
from .logging_config import setup_logging

logger = setup_logging("mcp_database")

class ContextDatabase:
    """PostgreSQL database for context storage"""
    
    def __init__(self, database_url: str = None):
        self.database_url = database_url or os.getenv(
            "DATABASE_URL", 
            "postgresql://postgres:postgres@localhost/mcp_contexts"
        )
        self.pool = None
    
    async def initialize(self):
        """Initialize database connection pool"""
        try:
            self.pool = await asyncpg.create_pool(self.database_url)
            await self.create_tables()
            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.error(f"Failed to initialize database: {str(e)}")
            # Fallback to in-memory storage for development
            self.pool = None
    
    async def create_tables(self):
        """Create necessary database tables"""
        if not self.pool:
            return
        
        async with self.pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS contexts (
                    id UUID PRIMARY KEY,
                    service VARCHAR(50) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    data JSONB NOT NULL DEFAULT '{}',
                    metadata JSONB DEFAULT '{}',
                    parent_context UUID REFERENCES contexts(id),
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                );
                
                CREATE INDEX IF NOT EXISTS idx_contexts_service ON contexts(service);
                CREATE INDEX IF NOT EXISTS idx_contexts_status ON contexts(status);
                CREATE INDEX IF NOT EXISTS idx_contexts_created_at ON contexts(created_at);
                CREATE INDEX IF NOT EXISTS idx_contexts_parent ON contexts(parent_context);
            """)
            
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS context_children (
                    parent_id UUID REFERENCES contexts(id),
                    child_id UUID REFERENCES contexts(id),
                    PRIMARY KEY (parent_id, child_id)
                );
            """)
    
    async def store_context(self, context: ContextPacket) -> bool:
        """Store context in database"""
        if not self.pool:
            logger.warning("Database not available, using in-memory storage")
            return False
        
        try:
            async with self.pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO contexts (id, service, status, data, metadata, parent_context, created_at, updated_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $7)
                    ON CONFLICT (id) DO UPDATE SET
                        status = EXCLUDED.status,
                        data = EXCLUDED.data,
                        metadata = EXCLUDED.metadata,
                        updated_at = EXCLUDED.updated_at
                """, 
                context.id, 
                context.service, 
                context.status.value,
                json.dumps(context.data),
                json.dumps(context.metadata or {}),
                context.parent_context,
                context.timestamp
                )
                
                # Store children relationships
                for child_id in context.children:
                    await conn.execute("""
                        INSERT INTO context_children (parent_id, child_id)
                        VALUES ($1, $2)
                        ON CONFLICT DO NOTHING
                    """, context.id, child_id)
                
                logger.debug(f"Stored context {context.id} in database")
                return True
                
        except Exception as e:
            logger.error(f"Failed to store context {context.id}: {str(e)}")
            return False
    
    async def get_context(self, context_id: str) -> Optional[ContextPacket]:
        """Retrieve context from database"""
        if not self.pool:
            return None
        
        try:
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow("""
                    SELECT id, service, status, data, metadata, parent_context, created_at
                    FROM contexts WHERE id = $1
                """, context_id)
                
                if not row:
                    return None
                
                # Get children
                children_rows = await conn.fetch("""
                    SELECT child_id FROM context_children WHERE parent_id = $1
                """, context_id)
                children = [str(row['child_id']) for row in children_rows]
                
                return ContextPacket(
                    id=str(row['id']),
                    service=row['service'],
                    status=ServiceStatus(row['status']),
                    data=row['data'] or {},
                    metadata=row['metadata'],
                    parent_context=str(row['parent_context']) if row['parent_context'] else None,
                    children=children,
                    timestamp=row['created_at']
                )
                
        except Exception as e:
            logger.error(f"Failed to retrieve context {context_id}: {str(e)}")
            return None
    
    async def list_contexts(self, 
                          service: Optional[str] = None, 
                          status: Optional[str] = None,
                          limit: int = 100) -> List[ContextPacket]:
        """List contexts with optional filters"""
        if not self.pool:
            return []
        
        try:
            query = "SELECT id, service, status, data, metadata, parent_context, created_at FROM contexts WHERE 1=1"
            params = []
            
            if service:
                query += " AND service = $" + str(len(params) + 1)
                params.append(service)
            
            if status:
                query += " AND status = $" + str(len(params) + 1)
                params.append(status)
            
            query += " ORDER BY created_at DESC LIMIT $" + str(len(params) + 1)
            params.append(limit)
            
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(query, *params)
                
                contexts = []
                for row in rows:
                    # Get children for each context
                    children_rows = await conn.fetch("""
                        SELECT child_id FROM context_children WHERE parent_id = $1
                    """, row['id'])
                    children = [str(child_row['child_id']) for child_row in children_rows]
                    
                    contexts.append(ContextPacket(
                        id=str(row['id']),
                        service=row['service'],
                        status=ServiceStatus(row['status']),
                        data=row['data'] or {},
                        metadata=row['metadata'],
                        parent_context=str(row['parent_context']) if row['parent_context'] else None,
                        children=children,
                        timestamp=row['created_at']
                    ))
                
                return contexts
                
        except Exception as e:
            logger.error(f"Failed to list contexts: {str(e)}")
            return []
    
    async def update_context_status(self, context_id: str, status: ServiceStatus) -> bool:
        """Update context status"""
        if not self.pool:
            return False
        
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute("""
                    UPDATE contexts SET status = $1, updated_at = NOW()
                    WHERE id = $2
                """, status.value, context_id)
                
                return "UPDATE 1" in result
                
        except Exception as e:
            logger.error(f"Failed to update context {context_id} status: {str(e)}")
            return False
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        if not self.pool:
            return {"database": "unavailable"}
        
        try:
            async with self.pool.acquire() as conn:
                total = await conn.fetchval("SELECT COUNT(*) FROM contexts")
                
                service_stats = await conn.fetch("""
                    SELECT service, status, COUNT(*) as count
                    FROM contexts
                    GROUP BY service, status
                """)
                
                stats = {
                    "total_contexts": total,
                    "service_breakdown": {}
                }
                
                for row in service_stats:
                    service = row['service']
                    if service not in stats["service_breakdown"]:
                        stats["service_breakdown"][service] = {}
                    stats["service_breakdown"][service][row['status']] = row['count']
                
                return stats
                
        except Exception as e:
            logger.error(f"Failed to get database stats: {str(e)}")
            return {"error": str(e)}
    
    async def cleanup_old_contexts(self, days: int = 30) -> int:
        """Cleanup contexts older than specified days"""
        if not self.pool:
            return 0
        
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute("""
                    DELETE FROM contexts 
                    WHERE created_at < NOW() - INTERVAL '%s days'
                    AND status IN ('completed', 'failed', 'cancelled')
                """, days)
                
                deleted_count = int(result.split()[-1])
                logger.info(f"Cleaned up {deleted_count} old contexts")
                return deleted_count
                
        except Exception as e:
            logger.error(f"Failed to cleanup old contexts: {str(e)}")
            return 0
    
    async def close(self):
        """Close database connection pool"""
        if self.pool:
            await self.pool.close()
            logger.info("Database connection pool closed")

# Global database instance
context_db = ContextDatabase()