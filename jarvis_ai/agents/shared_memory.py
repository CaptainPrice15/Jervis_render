"""Shared working memory for peer-to-peer knowledge sharing between agents.

This module provides the SharedWorkingMemory component that enables agents
to share knowledge directly with each other during collaborative tasks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional

from jarvis_ai.system_logger import trace_class


@dataclass
@trace_class
class KnowledgeEntry:
    """A single piece of knowledge in shared memory.
    
    Represents knowledge contributed by an agent with associated metadata
    for conflict resolution, expiration, and access tracking.
    
    Attributes:
        key: Unique identifier for this knowledge entry.
        value: The actual knowledge content.
        contributor: Agent that contributed this knowledge.
        confidence: Confidence score from 0.0 to 1.0.
        timestamp: When this knowledge was created.
        ttl: Time-to-live duration for automatic expiration.
        metadata: Additional metadata associated with the knowledge.
        access_count: Number of times this entry has been accessed.
    """
    key: str
    value: Any
    contributor: str
    confidence: float = 1.0
    timestamp: datetime = field(default_factory=datetime.now)
    ttl: timedelta = field(default_factory=lambda: timedelta(hours=1))
    metadata: dict[str, Any] = field(default_factory=dict)
    access_count: int = 0
    
    def is_expired(self) -> bool:
        """Check if this knowledge entry has expired.
        
        Returns:
            True if the entry's TTL has elapsed since its timestamp.
        """
        return datetime.now() > self.timestamp + self.ttl
    
    def to_dict(self) -> dict[str, Any]:
        """Convert knowledge entry to a dictionary for serialization.
        
        Returns:
            Dictionary representation of this knowledge entry.
        """
        return {
            "key": self.key,
            "value": self.value,
            "contributor": self.contributor,
            "confidence": self.confidence,
            "timestamp": self.timestamp.isoformat(),
            "ttl": self.ttl.total_seconds(),
            "metadata": self.metadata,
            "access_count": self.access_count,
        }


@dataclass
@trace_class
class ConflictResolution:
    """Result of resolving conflicting knowledge entries.
    
    When multiple agents contribute knowledge with the same key but different
    values, the SharedWorkingMemory resolves the conflict using timestamp and
    confidence scoring. This dataclass captures the outcome of that resolution.
    
    Attributes:
        winner: The KnowledgeEntry that was selected as the authoritative value.
        losers: List of KnowledgeEntry instances that were rejected.
        resolution_method: Method used to resolve the conflict.
            Supported methods: "timestamp", "confidence", "vote".
        reason: Human-readable explanation of why the winner was selected.
    
    Example:
        >>> resolution = ConflictResolution(
        ...     winner=winning_entry,
        ...     losers=[entry1, entry2],
        ...     resolution_method="confidence",
        ...     reason="Winner has highest confidence score (0.95 vs 0.75, 0.60)"
        ... )
    """
    winner: KnowledgeEntry
    losers: list[KnowledgeEntry] = field(default_factory=list)
    resolution_method: str = "confidence"  # "timestamp", "confidence", "vote"
    reason: str = ""

from typing import Callable, Pattern
import asyncio
import re


class SharedWorkingMemory:
    """Temporary memory space accessible to collaborating agents.
    
    Provides a shared knowledge store where agents can publish and query
    information during collaborative tasks. Supports conflict resolution,
    LRU eviction, and subscription notifications.
    
    Attributes:
        DEFAULT_CAPACITY: Maximum number of entries (default 1000).
        DEFAULT_TTL: Default time-to-live for entries (default 1 hour).
        NOTIFICATION_DELAY_MS: Maximum delay for subscriber notifications (default 50ms).
    
    Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7
    """
    
    DEFAULT_CAPACITY: int = 1000
    DEFAULT_TTL: timedelta = timedelta(hours=1)
    NOTIFICATION_DELAY_MS: int = 50
    
    def __init__(
        self,
        capacity: int = DEFAULT_CAPACITY,
        default_ttl: timedelta = DEFAULT_TTL
    ) -> None:
        """Initialize the shared working memory.
        
        Args:
            capacity: Maximum number of entries to store.
            default_ttl: Default time-to-live for entries without explicit TTL.
        """
        self._entries: dict[str, KnowledgeEntry] = {}
        self._capacity = capacity
        self._default_ttl = default_ttl
        self._subscribers: dict[str, list[Callable]] = {}  # pattern -> [callbacks]
        self._access_order: list[str] = []  # For LRU tracking
    
    async def publish(
        self,
        key: str,
        value: Any,
        contributor: str,
        confidence: float = 1.0,
        ttl: Optional[timedelta] = None,
        metadata: Optional[dict[str, Any]] = None
    ) -> bool:
        """Publish knowledge to shared memory.
        
        If an entry with the same key exists, conflict resolution is applied.
        Subscribers are notified within NOTIFICATION_DELAY_MS.
        
        Args:
            key: Unique identifier for the knowledge.
            value: The knowledge content.
            contributor: Agent ID that contributed this knowledge.
            confidence: Confidence score from 0.0 to 1.0.
            ttl: Time-to-live duration. Uses default if not specified.
            metadata: Additional metadata for the entry.
            
        Returns:
            True if published successfully, False otherwise.
        """
        if confidence < 0.0 or confidence > 1.0:
            return False
        
        ttl = ttl or self._default_ttl
        metadata = metadata or {}
        
        entry = KnowledgeEntry(
            key=key,
            value=value,
            contributor=contributor,
            confidence=confidence,
            ttl=ttl,
            metadata=metadata,
        )
        
        # Check for conflict with existing entry
        if key in self._entries:
            existing = self._entries[key]
            if existing.value != value:
                resolution = self._resolve_conflict(existing, entry)
                entry = resolution.winner
        
        # Evict LRU if at capacity
        if len(self._entries) >= self._capacity and key not in self._entries:
            self._evict_lru()
        
        self._entries[key] = entry
        
        # Update access order
        if key in self._access_order:
            self._access_order.remove(key)
        self._access_order.append(key)
        
        # Notify subscribers
        await self._notify_subscribers(key, entry)
        
        return True
    
    async def query(
        self,
        key: str,
        include_expired: bool = False
    ) -> Optional[KnowledgeEntry]:
        """Retrieve knowledge by key.
        
        Args:
            key: The knowledge key to query.
            include_expired: If True, return entry even if expired.
            
        Returns:
            KnowledgeEntry if found and not expired (or include_expired=True), None otherwise.
        """
        entry = self._entries.get(key)
        if entry is None:
            return None
        
        if not include_expired and entry.is_expired():
            return None
        
        # Update access count and LRU order
        entry.access_count += 1
        if key in self._access_order:
            self._access_order.remove(key)
        self._access_order.append(key)
        
        return entry
    
    async def search(
        self,
        query: str,
        limit: int = 10,
        min_confidence: float = 0.0
    ) -> list[KnowledgeEntry]:
        """Search for relevant entries.
        
        Returns entries ranked by relevance score, filtered by minimum confidence.
        
        Args:
            query: Search query string.
            limit: Maximum number of results to return.
            min_confidence: Minimum confidence threshold for results.
            
        Returns:
            List of matching KnowledgeEntry instances, sorted by relevance.
        """
        results: list[tuple[float, KnowledgeEntry]] = []
        
        for entry in self._entries.values():
            if entry.is_expired():
                continue
            if entry.confidence < min_confidence:
                continue
            
            relevance = self._calculate_relevance(entry, query)
            if relevance > 0:
                results.append((relevance, entry))
        
        # Sort by relevance (descending)
        results.sort(key=lambda x: x[0], reverse=True)
        
        return [entry for _, entry in results[:limit]]
    
    def subscribe(self, pattern: str, callback: Callable) -> None:
        """Subscribe to knowledge updates matching a pattern.
        
        Callbacks are invoked when knowledge is published with a matching key.
        
        Args:
            pattern: Regex pattern to match against keys.
            callback: Function to call when matching knowledge is published.
        """
        if pattern not in self._subscribers:
            self._subscribers[pattern] = []
        self._subscribers[pattern].append(callback)
    
    def unsubscribe(self, pattern: str, callback: Callable) -> bool:
        """Remove a subscription.
        
        Args:
            pattern: The pattern the callback was subscribed to.
            callback: The callback to remove.
            
        Returns:
            True if callback was found and removed, False otherwise.
        """
        if pattern in self._subscribers:
            try:
                self._subscribers[pattern].remove(callback)
                return True
            except ValueError:
                pass
        return False
    
    async def clear(self) -> None:
        """Clear all entries from shared memory."""
        self._entries.clear()
        self._access_order.clear()
    
    def serialize(self) -> dict[str, Any]:
        """Export all entries for persistence.
        
        Returns:
            Dictionary containing serialized entries and metadata.
        """
        return {
            "schema_version": "1.0",
            "capacity": self._capacity,
            "entries": [entry.to_dict() for entry in self._entries.values()],
            "access_order": self._access_order.copy(),
        }
    
    def deserialize(self, data: dict[str, Any]) -> bool:
        """Restore from serialized state.
        
        Args:
            data: Dictionary from serialize() method.
            
        Returns:
            True if restoration was successful, False otherwise.
        """
        try:
            self._capacity = data.get("capacity", self.DEFAULT_CAPACITY)
            self._entries.clear()
            self._access_order = data.get("access_order", [])
            
            for entry_data in data.get("entries", []):
                timestamp = entry_data.get("timestamp")
                if isinstance(timestamp, str):
                    timestamp = datetime.fromisoformat(timestamp)
                else:
                    timestamp = datetime.now()
                
                ttl_seconds = entry_data.get("ttl", 3600)
                if isinstance(ttl_seconds, (int, float)):
                    ttl = timedelta(seconds=ttl_seconds)
                else:
                    ttl = self._default_ttl
                
                entry = KnowledgeEntry(
                    key=entry_data["key"],
                    value=entry_data["value"],
                    contributor=entry_data["contributor"],
                    confidence=entry_data.get("confidence", 1.0),
                    timestamp=timestamp,
                    ttl=ttl,
                    metadata=entry_data.get("metadata", {}),
                    access_count=entry_data.get("access_count", 0),
                )
                self._entries[entry.key] = entry
            
            return True
        except (KeyError, ValueError, TypeError):
            return False
    
    def _calculate_relevance(self, entry: KnowledgeEntry, query: str) -> float:
        """Calculate relevance score for search.
        
        Args:
            entry: The entry to score.
            query: The search query.
            
        Returns:
            Relevance score from 0.0 to 1.0.
        """
        query_lower = query.lower()
        key_lower = entry.key.lower()
        
        # Exact key match
        if query_lower == key_lower:
            return 1.0
        
        # Key contains query
        if query_lower in key_lower:
            return 0.8
        
        # Query contains key
        if key_lower in query_lower:
            return 0.6
        
        # Check metadata
        for meta_value in entry.metadata.values():
            if isinstance(meta_value, str) and query_lower in meta_value.lower():
                return 0.4
        
        # Check value if string
        if isinstance(entry.value, str) and query_lower in entry.value.lower():
            return 0.5
        
        return 0.0
    
    def _resolve_conflict(
        self,
        existing: KnowledgeEntry,
        new: KnowledgeEntry
    ) -> ConflictResolution:
        """Resolve conflict between two entries with the same key.
        
        Uses confidence score first, then timestamp as tiebreaker.
        
        Args:
            existing: The current entry.
            new: The new entry attempting to replace it.
            
        Returns:
            ConflictResolution with the winner and resolution details.
        """
        # Higher confidence wins
        if new.confidence > existing.confidence:
            return ConflictResolution(
                winner=new,
                losers=[existing],
                resolution_method="confidence",
                reason=f"New entry has higher confidence ({new.confidence:.2f} > {existing.confidence:.2f})"
            )
        elif existing.confidence > new.confidence:
            return ConflictResolution(
                winner=existing,
                losers=[new],
                resolution_method="confidence",
                reason=f"Existing entry has higher confidence ({existing.confidence:.2f} > {new.confidence:.2f})"
            )
        
        # Equal confidence: newer timestamp wins
        if new.timestamp > existing.timestamp:
            return ConflictResolution(
                winner=new,
                losers=[existing],
                resolution_method="timestamp",
                reason=f"New entry has more recent timestamp"
            )
        else:
            return ConflictResolution(
                winner=existing,
                losers=[new],
                resolution_method="timestamp",
                reason=f"Existing entry has more recent or equal timestamp"
            )
    
    def _evict_lru(self) -> Optional[KnowledgeEntry]:
        """Evict least-recently-used entry.
        
        Returns:
            The evicted KnowledgeEntry, or None if memory is empty.
        """
        # Remove expired entries first
        expired_keys = [k for k, v in self._entries.items() if v.is_expired()]
        for key in expired_keys:
            del self._entries[key]
            if key in self._access_order:
                self._access_order.remove(key)
        
        # If still at capacity, remove LRU
        if len(self._entries) >= self._capacity and self._access_order:
            lru_key = self._access_order.pop(0)
            entry = self._entries.pop(lru_key, None)
            return entry
        
        return None
    
    async def _notify_subscribers(
        self,
        key: str,
        entry: KnowledgeEntry
    ) -> None:
        """Notify subscribers of a knowledge update.
        
        Notifications are delivered within NOTIFICATION_DELAY_MS.
        
        Args:
            key: The key of the updated knowledge.
            entry: The updated KnowledgeEntry.
        """
        for pattern, callbacks in self._subscribers.items():
            try:
                if re.search(pattern, key):
                    for callback in callbacks:
                        try:
                            if asyncio.iscoroutinefunction(callback):
                                await asyncio.get_event_loop().create_task(
                                    callback(key, entry)
                                )
                            else:
                                callback(key, entry)
                        except Exception:
                            pass
            except re.error:
                # Invalid regex pattern, skip
                pass
    
    def get_entry_count(self) -> int:
        """Get the number of entries in shared memory.
        
        Returns:
            Number of entries currently stored.
        """
        return len(self._entries)
    
    def get_capacity(self) -> int:
        """Get the maximum capacity.
        
        Returns:
            Maximum number of entries allowed.
        """
        return self._capacity

