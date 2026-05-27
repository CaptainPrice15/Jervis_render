"""Inter-agent communication protocol with structured messaging."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, IntEnum
from typing import Any, Callable, Optional


class MessagePriority(IntEnum):
    """Message priority levels for ordered delivery.
    
    Lower values indicate higher priority for queue ordering.
    """
    HIGH = 0      # Immediate processing required
    NORMAL = 1    # Standard processing
    LOW = 2       # Background processing


class MessageEncoding(Enum):
    """Supported message encodings for inter-agent communication."""
    JSON = "json"
    MESSAGEPACK = "msgpack"
    PLAIN_TEXT = "text"


@dataclass
@trace_class
class AgentMessage:
    """Structured message for inter-agent communication."""
    from_agent: str
    to_agent: str
    message_type: str  # "request", "response", "query", "broadcast", "result"
    payload: dict[str, Any]
    requires_response: bool = False
    priority: int = 0  # Higher = more urgent
    correlation_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    ttl: float = 300.0  # Time-to-live in seconds
    encoding: MessageEncoding = MessageEncoding.JSON
    
    def to_dict(self) -> dict[str, Any]:
        """Convert message to dictionary representation.
        
        Returns:
            Dictionary containing all message fields.
        """
        return {
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "message_type": self.message_type,
            "payload": self.payload,
            "requires_response": self.requires_response,
            "priority": self.priority,
            "correlation_id": self.correlation_id,
            "timestamp": self.timestamp,
            "ttl": self.ttl,
            "encoding": self.encoding.value if isinstance(self.encoding, MessageEncoding) else self.encoding,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentMessage":
        """Create an AgentMessage from a dictionary.
        
        Args:
            data: Dictionary containing message data.
            
        Returns:
            AgentMessage instance.
        """
        encoding = data.get("encoding", "json")
        if isinstance(encoding, str):
            encoding = MessageEncoding(encoding)
        
        return cls(
            from_agent=data["from_agent"],
            to_agent=data["to_agent"],
            message_type=data["message_type"],
            payload=data["payload"],
            requires_response=data.get("requires_response", False),
            priority=data.get("priority", 0),
            correlation_id=data.get("correlation_id", uuid.uuid4().hex[:8]),
            timestamp=data.get("timestamp", datetime.now().isoformat()),
            ttl=data.get("ttl", 300.0),
            encoding=encoding,
        )


@dataclass
@trace_class
class MessageResponse:
    """Response to an agent message."""
    correlation_id: str
    from_agent: str
    success: bool
    result: Any
    error: Optional[str] = None


@trace_class
class AgentCommunicationBus:
    """Priority-based message routing between agents.
    
    Enhanced with priority queuing, request-response correlation,
    broadcast support, and metrics tracking.
    
    Attributes:
        MAX_QUEUE_SIZE: Maximum messages per agent queue (default 1000).
        MAX_TTL: Maximum message time-to-live in seconds (default 3600).
        MAX_BROADCAST_RECIPIENTS: Maximum recipients per broadcast (default 50).
        DEFAULT_TIMEOUT: Default timeout for send_and_wait in seconds (default 30).
    """
    
    MAX_QUEUE_SIZE: int = 1000
    MAX_TTL: float = 3600.0
    MAX_BROADCAST_RECIPIENTS: int = 50
    DEFAULT_TIMEOUT: float = 30.0
    MIN_TIMEOUT: float = 5.0
    MAX_TIMEOUT: float = 300.0
    
    def __init__(self, max_queue_size: int = MAX_QUEUE_SIZE):
        self._queues: dict[str, asyncio.PriorityQueue] = {}
        self._subscriptions: dict[str, list[Callable]] = {}
        self._pending_responses: dict[str, asyncio.Future] = {}
        self._max_queue_size = max_queue_size
        self._started = False
        self._metrics = BusMetrics()
    
    def register_agent(self, agent_name: str) -> None:
        """Create a message queue for an agent."""
        if agent_name not in self._queues:
            self._queues[agent_name] = asyncio.PriorityQueue(maxsize=self._max_queue_size)
    
    def subscribe(self, message_type: str, handler: Callable) -> None:
        """Subscribe to broadcast messages of a specific type."""
        if message_type not in self._subscriptions:
            self._subscriptions[message_type] = []
        self._subscriptions[message_type].append(handler)
    
    async def send(self, msg: AgentMessage) -> bool:
        """Route message to target agent's queue.
        
        Validates TTL and routes message to the target agent's priority queue.
        Messages with expired TTL are dropped.
        
        Args:
            msg: The AgentMessage to send.
            
        Returns:
            True if message was queued successfully, False otherwise.
        """
        if msg.to_agent not in self._queues:
            self._metrics.messages_dropped += 1
            return False
        
        # Check TTL expiration
        if msg.ttl <= 0 or msg.ttl > self.MAX_TTL:
            self._metrics.messages_dropped += 1
            return False
        
        # Clamp TTL to max
        msg.ttl = min(msg.ttl, self.MAX_TTL)
        
        # Priority queue uses negative priority (higher priority = lower number)
        priority_tuple = (-msg.priority, datetime.now().timestamp(), msg)
        try:
            self._queues[msg.to_agent].put_nowait(priority_tuple)
            self._metrics.messages_sent += 1
            return True
        except asyncio.QueueFull:
            self._metrics.messages_dropped += 1
            return False
    
    async def send_and_wait(self, msg: AgentMessage, timeout: float = 30.0) -> Optional[MessageResponse]:
        """Send message and wait for response."""
        if msg.to_agent not in self._queues:
            return None
        
        loop = asyncio.get_event_loop()
        future = loop.create_future()
        self._pending_responses[msg.correlation_id] = future
        
        await self.send(msg)
        
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending_responses.pop(msg.correlation_id, None)
            return None
    
    async def receive(self, agent_name: str, timeout: float = 1.0) -> Optional[AgentMessage]:
        """Receive next message for an agent."""
        if agent_name not in self._queues:
            return None
        
        try:
            _, _, msg = await asyncio.wait_for(
                self._queues[agent_name].get(), 
                timeout=timeout
            )
            return msg
        except asyncio.TimeoutError:
            return None
    
    async def broadcast(self, from_agent: str, message_type: str, payload: dict[str, Any], recipients: Optional[list[str]] = None) -> int:
        """Broadcast to all subscribed handlers. Returns handler count.
        
        Supports up to MAX_BROADCAST_RECIPIENTS (default 50) recipients.
        
        Args:
            from_agent: ID of the sending agent.
            message_type: Type of broadcast message.
            payload: Message content.
            recipients: Optional list of recipient agents. If None, broadcasts to all subscribers.
            
        Returns:
            Number of handlers that processed the message.
        """
        handlers = self._subscriptions.get(message_type, [])
        
        # Limit recipients
        if recipients is not None:
            recipients = recipients[:self.MAX_BROADCAST_RECIPIENTS]
        
        count = 0
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(from_agent, payload)
                else:
                    handler(from_agent, payload)
                count += 1
            except Exception:
                pass
        
        self._metrics.messages_sent += count
        return count
    
    def respond(self, response: MessageResponse) -> bool:
        """Deliver response to waiting sender."""
        future = self._pending_responses.pop(response.correlation_id, None)
        if future and not future.done():
            future.set_result(response)
            return True
        return False
    
    def get_queue_size(self, agent_name: str) -> int:
        """Get pending message count for an agent."""
        if agent_name in self._queues:
            return self._queues[agent_name].qsize()
        return 0
    
    def get_stats(self) -> dict[str, Any]:
        """Get bus statistics."""
        return {
            "registered_agents": list(self._queues.keys()),
            "pending_responses": len(self._pending_responses),
            "queue_sizes": {name: q.qsize() for name, q in self._queues.items()},
        }
    
    def get_metrics(self) -> BusMetrics:
        """Get current bus metrics.
        
        Returns:
            BusMetrics instance with current statistics.
        """
        self._metrics.update_queue_sizes(self._queues)
        return self._metrics
    
    def _cleanup_expired_messages(self, agent_name: str) -> int:
        """Remove expired messages from an agent's queue.
        
        Messages with TTL that has elapsed are removed from the queue.
        
        Args:
            agent_name: Name of the agent whose queue to clean.
            
        Returns:
            Number of expired messages removed.
        """
        if agent_name not in self._queues:
            return 0
        
        queue = self._queues[agent_name]
        expired_count = 0
        current_time = datetime.now()
        
        # Create a temporary list to hold non-expired messages
        temp_items = []
        while not queue.empty():
            try:
                item = queue.get_nowait()
                _, timestamp, msg = item
                # Calculate elapsed time from message timestamp
                msg_time = datetime.fromisoformat(msg.timestamp) if isinstance(msg.timestamp, str) else datetime.now()
                elapsed = (current_time - msg_time).total_seconds()
                
                if elapsed < msg.ttl:
                    temp_items.append(item)
                else:
                    expired_count += 1
                    self._metrics.messages_dropped += 1
            except asyncio.QueueEmpty:
                break
        
        # Put non-expired messages back
        for item in temp_items:
            try:
                queue.put_nowait(item)
            except asyncio.QueueFull:
                break
        
        return expired_count

    def unregister_agent(self, agent_name: str) -> None:
        """Remove an agent's message queue.
        
        Args:
            agent_name: Name of the agent to unregister.
        """
        if agent_name in self._queues:
            del self._queues[agent_name]
        # Remove any pending responses for this agent
        to_remove = [cid for cid, future in self._pending_responses.items() 
                     if future.done() or agent_name in str(future)]
        for cid in to_remove:
            self._pending_responses.pop(cid, None)


@dataclass
class QueuedMessage:
    """Wrapper for priority queue ordering of messages.
    
    Enables heapq-compatible ordering of AgentMessage instances
    by priority and timestamp.
    
    Attributes:
        priority: Message priority (lower = higher priority).
        timestamp: Message creation timestamp for FIFO within priority.
        message: The wrapped AgentMessage instance.
    
    Requirements: 1.4
    """
    priority: int
    timestamp: float
    message: AgentMessage
    
    def __lt__(self, other: "QueuedMessage") -> bool:
        """Compare for priority queue ordering.
        
        Lower priority value = higher urgency.
        Earlier timestamp = higher precedence within same priority.
        
        Args:
            other: Another QueuedMessage to compare against.
            
        Returns:
            True if this message should be processed before the other.
        """
        if self.priority != other.priority:
            return self.priority < other.priority
        return self.timestamp < other.timestamp
    
    def __eq__(self, other: object) -> bool:
        """Check equality based on priority and timestamp.
        
        Args:
            other: Another object to compare against.
            
        Returns:
            True if both are QueuedMessage with same priority and timestamp.
        """
        if not isinstance(other, QueuedMessage):
            return NotImplemented
        return self.priority == other.priority and self.timestamp == other.timestamp


@dataclass
class BusMetrics:
    """Metrics tracking for agent communication bus.
    
    Tracks message throughput, latency, and queue statistics
    for monitoring and optimization.
    
    Attributes:
        messages_sent: Total number of messages successfully sent.
        messages_received: Total number of messages received.
        messages_dropped: Total number of messages dropped (queue full, TTL expired).
        average_latency_ms: Average message delivery latency in milliseconds.
        queue_sizes: Current size of each agent's message queue.
    
    Requirements: 1.1
    """
    messages_sent: int = 0
    messages_received: int = 0
    messages_dropped: int = 0
    average_latency_ms: float = 0.0
    queue_sizes: dict[str, int] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert metrics to dictionary representation.
        
        Returns:
            Dictionary containing all metric fields.
        """
        return {
            "messages_sent": self.messages_sent,
            "messages_received": self.messages_received,
            "messages_dropped": self.messages_dropped,
            "average_latency_ms": self.average_latency_ms,
            "queue_sizes": self.queue_sizes.copy(),
        }
    
    def update_queue_sizes(self, queues: dict[str, asyncio.PriorityQueue]) -> None:
        """Update queue sizes from current queue states.
        
        Args:
            queues: Dictionary of agent queues.
        """
        self.queue_sizes = {name: q.qsize() for name, q in queues.items()}

