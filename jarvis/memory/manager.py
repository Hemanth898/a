"""Memory system - short-term, long-term (vector), and episodic."""
from __future__ import annotations
import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import logging
import threading

logger = logging.getLogger(__name__)


@dataclass
class ConversationMessage:
    """A single message in conversation history."""
    role: str  # user, assistant, system, tool
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    tokens: int = 0
    message_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])


@dataclass
class MemoryEntry:
    """Long-term memory entry."""
    content: str
    embedding: List[float] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    memory_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    importance: float = 1.0
    access_count: int = 0
    last_accessed: datetime = field(default_factory=datetime.now)


@dataclass
class EpisodicMemory:
    """Episodic memory - events with context."""
    event_type: str
    description: str
    context: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    episode_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])


class ShortTermMemory:
    """Conversation buffer with token management."""
    
    def __init__(self, max_messages: int = 20, max_tokens: int = 4000):
        self.max_messages = max_messages
        self.max_tokens = max_tokens
        self.messages: List[ConversationMessage] = []
        self._lock = threading.Lock()
        self.system_prompt: str = ""
    
    def add(self, role: str, content: str, metadata: Dict = None, tokens: int = 0) -> ConversationMessage:
        with self._lock:
            msg = ConversationMessage(
                role=role,
                content=content,
                metadata=metadata or {},
                tokens=tokens or self._estimate_tokens(content)
            )
            self.messages.append(msg)
            self._trim()
            return msg
    
    def add_user(self, content: str, metadata: Dict = None) -> ConversationMessage:
        return self.add("user", content, metadata)
    
    def add_assistant(self, content: str, metadata: Dict = None) -> ConversationMessage:
        return self.add("assistant", content, metadata)
    
    def add_tool(self, content: str, tool_name: str, metadata: Dict = None) -> ConversationMessage:
        meta = metadata or {}
        meta["tool"] = tool_name
        return self.add("tool", content, meta)
    
    def set_system_prompt(self, prompt: str):
        with self._lock:
            self.system_prompt = prompt
    
    def get_messages(self, include_system: bool = True) -> List[ConversationMessage]:
        with self._lock:
            msgs = []
            if include_system and self.system_prompt:
                msgs.append(ConversationMessage(role="system", content=self.system_prompt))
            msgs.extend(self.messages)
            return msgs
    
    def get_recent(self, n: int = 10) -> List[ConversationMessage]:
        with self._lock:
            return self.messages[-n:]
    
    def clear(self, keep_system: bool = True):
        with self._lock:
            if keep_system:
                system_msgs = [m for m in self.messages if m.role == "system"]
                self.messages = system_msgs
            else:
                self.messages.clear()
    
    def _trim(self):
        """Trim to stay within limits."""
        # Trim by message count
        while len(self.messages) > self.max_messages:
            self.messages.pop(0)
        
        # Trim by tokens (rough estimate)
        total_tokens = sum(m.tokens for m in self.messages)
        while total_tokens > self.max_tokens and self.messages:
            removed = self.messages.pop(0)
            total_tokens -= removed.tokens
    
    def _estimate_tokens(self, text: str) -> int:
        # Rough estimate: ~4 chars per token
        return len(text) // 4
    
    def get_token_count(self) -> int:
        with self._lock:
            return sum(m.tokens for m in self.messages)
    
    def to_llm_format(self) -> List[Dict[str, str]]:
        """Convert to LLM API format."""
        msgs = self.get_messages()
        return [{"role": m.role, "content": m.content} for m in msgs]


class LongTermMemory:
    """Vector-based long-term memory using ChromaDB or SQLite fallback."""
    
    def __init__(self, path: str = "data/chroma", collection: str = "jarvis_memory", 
                 embedding_model: str = "nomic-embed-text", max_results: int = 5):
        self.path = Path(path)
        self.collection_name = collection
        self.embedding_model = embedding_model
        self.max_results = max_results
        self._client = None
        self._collection = None
        self._use_chroma = False
        self._sqlite_conn = None
        self._init_storage()
    
    def _init_storage(self):
        """Initialize ChromaDB or fallback to SQLite."""
        self.path.mkdir(parents=True, exist_ok=True)
        
        try:
            import chromadb
            from chromadb.config import Settings
            self._client = chromadb.PersistentClient(
                path=str(self.path),
                settings=Settings(anonymized_telemetry=False)
            )
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"}
            )
            self._use_chroma = True
            logger.info("Long-term memory: ChromaDB initialized")
        except ImportError:
            logger.warning("ChromaDB not available, using SQLite fallback")
            self._init_sqlite()
        except Exception as e:
            logger.error(f"ChromaDB init failed: {e}, using SQLite fallback")
            self._init_sqlite()
    
    def _init_sqlite(self):
        """Initialize SQLite fallback with FTS."""
        db_path = self.path / "memory.db"
        self._sqlite_conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._sqlite_conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                embedding TEXT,
                metadata TEXT,
                timestamp TEXT,
                importance REAL,
                access_count INTEGER DEFAULT 0,
                last_accessed TEXT
            )
        """)
        self._sqlite_conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp ON memories(timestamp)
        """)
        self._sqlite_conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_importance ON memories(importance)
        """)
        self._sqlite_conn.commit()
        logger.info("Long-term memory: SQLite initialized")
    
    def _get_embedding(self, text: str) -> List[float]:
        """Get embedding for text. Override with actual embedding model."""
        # Placeholder - in production, use sentence-transformers or Ollama embeddings
        import hashlib
        hash_obj = hashlib.md5(text.encode())
        # Deterministic pseudo-embedding for demo
        return [float(b) / 255.0 for b in hash_obj.digest()[:384]]
    
    async def add(self, content: str, metadata: Dict = None, importance: float = 1.0) -> MemoryEntry:
        """Store a memory."""
        embedding = self._get_embedding(content)
        entry = MemoryEntry(
            content=content,
            embedding=embedding,
            metadata=metadata or {},
            importance=importance
        )
        
        if self._use_chroma:
            self._collection.add(
                ids=[entry.memory_id],
                documents=[content],
                embeddings=[embedding],
                metadatas=[{**entry.metadata, "timestamp": entry.timestamp.isoformat(), 
                           "importance": importance, "access_count": 0}]
            )
        else:
            self._sqlite_conn.execute("""
                INSERT INTO memories (id, content, embedding, metadata, timestamp, importance, access_count, last_accessed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                entry.memory_id, content, json.dumps(embedding), 
                json.dumps(entry.metadata), entry.timestamp.isoformat(),
                importance, 0, entry.timestamp.isoformat()
            ))
            self._sqlite_conn.commit()
        
        logger.debug(f"Stored memory: {entry.memory_id}")
        return entry
    
    async def search(self, query: str, limit: int = None, filter_metadata: Dict = None) -> List[MemoryEntry]:
        """Search memories by semantic similarity."""
        limit = limit or self.max_results
        query_embedding = self._get_embedding(query)
        
        if self._use_chroma:
            where = filter_metadata or {}
            results = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=limit,
                where=where if where else None
            )
            
            entries = []
            for i, doc_id in enumerate(results["ids"][0]):
                metadata = results["metadatas"][0][i]
                entries.append(MemoryEntry(
                    memory_id=doc_id,
                    content=results["documents"][0][i],
                    embedding=results["embeddings"][0][i] if "embeddings" in results else [],
                    metadata=metadata,
                    timestamp=datetime.fromisoformat(metadata.get("timestamp", datetime.now().isoformat())),
                    importance=metadata.get("importance", 1.0),
                    access_count=metadata.get("access_count", 0)
                ))
                # Update access count
                self._collection.update(
                    ids=[doc_id],
                    metadatas=[{**metadata, "access_count": metadata.get("access_count", 0) + 1,
                               "last_accessed": datetime.now().isoformat()}]
                )
            return entries
        
        else:
            # SQLite fallback - simple text search (no vector similarity)
            cursor = self._sqlite_conn.execute("""
                SELECT id, content, embedding, metadata, timestamp, importance, access_count, last_accessed
                FROM memories
                WHERE content LIKE ?
                ORDER BY importance DESC, timestamp DESC
                LIMIT ?
            """, (f"%{query}%", limit))
            
            entries = []
            for row in cursor.fetchall():
                metadata = json.loads(row[3]) if row[3] else {}
                entries.append(MemoryEntry(
                    memory_id=row[0],
                    content=row[1],
                    embedding=json.loads(row[2]) if row[2] else [],
                    metadata=metadata,
                    timestamp=datetime.fromisoformat(row[4]),
                    importance=row[5],
                    access_count=row[6],
                    last_accessed=datetime.fromisoformat(row[7]) if row[7] else datetime.now()
                ))
                # Update access count
                self._sqlite_conn.execute("""
                    UPDATE memories SET access_count = access_count + 1, last_accessed = ?
                    WHERE id = ?
                """, (datetime.now().isoformat(), row[0]))
            self._sqlite_conn.commit()
            return entries
    
    async def get_recent(self, hours: int = 24, limit: int = 20) -> List[MemoryEntry]:
        """Get recent memories."""
        cutoff = datetime.now() - timedelta(hours=hours)
        
        if self._use_chroma:
            results = self._collection.query(
                query_embeddings=[[0.0] * 384],  # Dummy
                n_results=limit,
                where={"timestamp": {"$gte": cutoff.isoformat()}}
            )
            # Chroma doesn't support timestamp filtering well, fallback
            return []
        else:
            cursor = self._sqlite_conn.execute("""
                SELECT id, content, embedding, metadata, timestamp, importance, access_count, last_accessed
                FROM memories
                WHERE timestamp >= ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (cutoff.isoformat(), limit))
            
            entries = []
            for row in cursor.fetchall():
                metadata = json.loads(row[3]) if row[3] else {}
                entries.append(MemoryEntry(
                    memory_id=row[0], content=row[1],
                    embedding=json.loads(row[2]) if row[2] else [],
                    metadata=metadata,
                    timestamp=datetime.fromisoformat(row[4]),
                    importance=row[5], access_count=row[6],
                    last_accessed=datetime.fromisoformat(row[7]) if row[7] else datetime.now()
                ))
            return entries
    
    async def delete(self, memory_id: str) -> bool:
        """Delete a memory."""
        if self._use_chroma:
            self._collection.delete(ids=[memory_id])
        else:
            cursor = self._sqlite_conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            self._sqlite_conn.commit()
            return cursor.rowcount > 0
        return True
    
    def close(self):
        if self._sqlite_conn:
            self._sqlite_conn.close()


class EpisodicMemoryStore:
    """Stores episodic memories - what happened, when, with what context."""
    
    def __init__(self, path: str = "data/episodic.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._episodes: List[EpisodicMemory] = []
        self._load()
    
    def _load(self):
        if self.path.exists():
            with open(self.path, "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        data["timestamp"] = datetime.fromisoformat(data["timestamp"])
                        self._episodes.append(EpisodicMemory(**data))
                    except Exception as e:
                        logger.warning(f"Failed to load episode: {e}")
    
    def _save(self, episode: EpisodicMemory):
        with open(self.path, "a") as f:
            data = {
                "episode_id": episode.episode_id,
                "event_type": episode.event_type,
                "description": episode.description,
                "context": episode.context,
                "timestamp": episode.timestamp.isoformat()
            }
            f.write(json.dumps(data) + "\n")
    
    def add(self, event_type: str, description: str, context: Dict = None) -> EpisodicMemory:
        episode = EpisodicMemory(
            event_type=event_type,
            description=description,
            context=context or {}
        )
        self._episodes.append(episode)
        self._save(episode)
        logger.debug(f"Recorded episode: {event_type} - {description}")
        return episode
    
    def get_recent(self, hours: int = 24, limit: int = 50) -> List[EpisodicMemory]:
        cutoff = datetime.now() - timedelta(hours=hours)
        return [e for e in self._episodes if e.timestamp >= cutoff][-limit:]
    
    def get_by_type(self, event_type: str, limit: int = 20) -> List[EpisodicMemory]:
        return [e for e in self._episodes if e.event_type == event_type][-limit:]
    
    def search(self, query: str, limit: int = 10) -> List[EpisodicMemory]:
        query_lower = query.lower()
        matches = [
            e for e in self._episodes 
            if query_lower in e.description.lower() or 
               any(query_lower in str(v).lower() for v in e.context.values())
        ]
        return matches[-limit:]


class MemoryManager:
    """Unified memory interface."""
    
    def __init__(self, config=None):
        if config:
            short_term_cfg = config.memory.short_term
            long_term_cfg = config.memory.long_term
            episodic_cfg = config.memory.episodic
        else:
            short_term_cfg = None
            long_term_cfg = None
            episodic_cfg = None
        
        self.short_term = ShortTermMemory(
            max_messages=short_term_cfg.max_messages if short_term_cfg else 20,
            max_tokens=short_term_cfg.max_tokens if short_term_cfg else 4000
        )
        self.long_term = LongTermMemory(
            path=long_term_cfg.path if long_term_cfg else "data/chroma",
            collection=long_term_cfg.collection if long_term_cfg else "jarvis_memory",
            embedding_model=long_term_cfg.embedding_model if long_term_cfg else "nomic-embed-text",
            max_results=long_term_cfg.max_results if long_term_cfg else 5
        )
        self.episodic = EpisodicMemoryStore(
            path=episodic_cfg.path if episodic_cfg else "data/episodic.jsonl"
        ) if (episodic_cfg and episodic_cfg.enabled) else None
        
        # Set system prompt from config
        if config and config.llm.system_prompt:
            self.short_term.set_system_prompt(config.llm.system_prompt)
    
    def add_user_message(self, content: str, metadata: Dict = None):
        return self.short_term.add_user(content, metadata)
    
    def add_assistant_message(self, content: str, metadata: Dict = None):
        return self.short_term.add_assistant(content, metadata)
    
    def add_tool_result(self, content: str, tool_name: str, metadata: Dict = None):
        return self.short_term.add_tool(content, tool_name, metadata)
    
    def get_conversation(self) -> List[Dict[str, str]]:
        return self.short_term.to_llm_format()
    
    async def remember(self, content: str, metadata: Dict = None, importance: float = 1.0):
        """Store in long-term memory."""
        return await self.long_term.add(content, metadata, importance)
    
    async def recall(self, query: str, limit: int = None) -> List[MemoryEntry]:
        """Search long-term memory."""
        return await self.long_term.search(query, limit)
    
    def record_episode(self, event_type: str, description: str, context: Dict = None):
        """Record an episodic memory."""
        if self.episodic:
            return self.episodic.add(event_type, description, context)
    
    def get_recent_episodes(self, hours: int = 24) -> List[EpisodicMemory]:
        if self.episodic:
            return self.episodic.get_recent(hours)
        return []
    
    def clear_conversation(self):
        self.short_term.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            "short_term_messages": len(self.short_term.messages),
            "short_term_tokens": self.short_term.get_token_count(),
            "episodic_count": len(self.episodic._episodes) if self.episodic else 0,
        }


# Global memory manager
_memory_manager: Optional[MemoryManager] = None


def get_memory_manager() -> MemoryManager:
    global _memory_manager
    if _memory_manager is None:
        from core.config import get_settings
        _memory_manager = MemoryManager(get_settings())
    return _memory_manager