"""Enhanced communication protocol with channels, routing, and message history.

Builds on the existing protocol with:
- Typed channels for topic-based messaging
- Message routing table
- Message history and replay
- Rate limiting per agent
"""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Optional
from enum import Enum

from jarvis_ai.agents.protocol import (
    AgentMessage,
    MessageResponse,
    MessagePriority,
    BusMetrics,
)


class ChannelType(str, Enum):
    """Types of communication channels."""
    COORDINATION = "coordination"  # Agent coordination messages
    DATA = "data"                  # Data sharing between agents
    ALERT = "alert"                # Urgent alerts and notifications
    STATUS = "status"              # Status updates
    QUERY = "query"                # Query/response patterns
    CONTROL = "control"            # Control commands (start, stop, pause)


@dataclass
class ChannelSubscription:
    """Represents an agent's subscription to a channel."""
    agent_id: str
    channel: str
    handler: Callable
    filters: dict[str, Any] = field(default_factory=dict)  # Message filters
    priority: int = 0


@dataclass
class RateLimit:
    """Rate limiting configuration for an agent."""
    max_messages_per_second: float = 10.0
    max_messages_per_minute: int = 300
    burst_allowance: int = 20
    
    # Runtime tracking
    _message_times: list[float] = field(default_factory=list, repr=False)
    
    def check_and_record(self) -> bool:
        """Check if message is allowed and record it."""
        now = time.time()
        
        # Clean old entries
        self._message_times = [
            t for t in self._message_times
            if now - t < 60.0
        ]
        
        # Check per-minute limit
        if len(self._message_times) >= self.max_messages_per_minute:
            return False
        
        # Check per-second rate (with burst)
        recent = sum(1 for t in self._message_times if now - t < 1.0)
        if recent >= self.burst_allowance:
            # Check rate
            if recent >= self.max_messages_per_second:
                return False
        
        self._message_times.append(now)
        return True


@dataclass
class MessageHistory:
    """Message history for replay and debugging."""
    max_size: int = 1000
    messages: list[AgentMessage] = field(default_factory=list)
    
    def add(self, msg: AgentMessage) -> None:
        """Add message to history."""
        self.messages.append(msg)
        if len(self.messages) > self.max_size:
            self.messages = self.messages[-self.max_size:]
    
    def query(
        self,
        from_agent: Optional[str] = None,
        to_agent: Optional[str] = None,
        message_type: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: int = 50,
    ) -> list[AgentMessage]:
        """Query message history with filters."""
        results = []
        
        for msg in reversed(self.messages):
            if from_agent and msg.from_agent != from_agent:
                continue
            if to_agent and msg.to_agent != to_agent:
                continue
            if message_type and msg.message_type != message_type:
                continue
            if since:
                msg_time = datetime.fromisoformat(msg.timestamp)
                if msg_time < since:
                    continue
            
            results.append(msg)
            if len(results) >= limit:
                break
        
        return results


@trace_class
class EnhancedCommBus:
    """Enhanced communication bus with channels, routing, and history.
    
    Features:
    - Typed channels for topic-based pub/sub
    - Message routing table
    - Message history with replay
    - Rate limiting per agent
    - Message replay for new subscribers
    """
    
    DEFAULT_RATE_LIMIT = RateLimit()
    HISTORY_SIZE = 1000
    
    def __init__(self, max_queue_size: int = 1000):
        # Core messaging (reuse existing infrastructure)
        from jarvis_ai.agents.protocol import AgentCommunicationBus
        self._base_bus = AgentCommunicationBus(max_queue_size=max_queue_size)
        
        # Channel support
        self._channels: dict[str, list[ChannelSubscription]] = defaultdict(list)
        self._agent_channels: dict[str, list[str]] = defaultdict(list)
        
        # Routing table: agent_id -> preferred channel
        self._routing_table: dict[str, str] = {}
        
        # Rate limiting
        self._rate_limits: dict[str, RateLimit] = {}
        
        # Message history
        self._history = MessageHistory(max_size=self.HISTORY_SIZE)
        
        # Metrics
        self._enhanced_metrics = {
            "channel_messages": defaultdict(int),
            "rate_limit_hits": defaultdict(int),
            "replay_count": 0,
        }
    
    # ==================== Channel Operations ====================
    
    def create_channel(self, name: str, channel_type: ChannelType = ChannelType.COORDINATION) -> None:
        """Create a named channel for topic-based messaging."""
        if name not in self._channels:
            self._channels[name] = []
            logging.debug(f"Created channel: {name} ({channel_type.value})")
    
    def subscribe(
        self,
        channel: str,
        agent_id: str,
        handler: Callable,
        filters: Optional[dict[str, Any]] = None,
        replay_last_n: int = 0,
    ) -> None:
        """Subscribe an agent to a channel.
        
        Args:
            channel: Channel name.
            agent_id: Subscriber agent ID.
            handler: Async or sync function to handle messages.
            filters: Optional message filters.
            replay_last_n: Replay last N messages to new subscriber.
        """
        self.create_channel(channel)
        
        subscription = ChannelSubscription(
            agent_id=agent_id,
            channel=channel,
            handler=handler,
            filters=filters or {},
        )
        
        self._channels[channel].append(subscription)
        self._agent_channels[agent_id].append(channel)
        
        # Replay recent messages if requested
        if replay_last_n > 0:
            recent = self._history.query(
                message_type=channel,
                limit=replay_last_n,
            )
            for msg in recent:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        asyncio.create_task(handler(msg.from_agent, msg.payload))
                    else:
                        handler(msg.from_agent, msg.payload)
                    self._enhanced_metrics["replay_count"] += 1
                except Exception as e:
                    logging.warning(f"Replay error: {e}")
    
    def unsubscribe(self, channel: str, agent_id: str) -> None:
        """Unsubscribe an agent from a channel."""
        if channel in self._channels:
            self._channels[channel] = [
                s for s in self._channels[channel]
                if s.agent_id != agent_id
            ]
        
        if agent_id in self._agent_channels:
            if channel in self._agent_channels[agent_id]:
                self._agent_channels[agent_id].remove(channel)
    
    async def publish(
        self,
        channel: str,
        from_agent: str,
        payload: dict[str, Any],
        exclude_sender: bool = True,
    ) -> int:
        """Publish a message to all channel subscribers.
        
        Args:
            channel: Channel name.
            from_agent: Sender agent ID.
            payload: Message content.
            exclude_sender: Don't send back to sender.
            
        Returns:
            Number of subscribers that received the message.
        """
        # Create message for history
        msg = AgentMessage(
            from_agent=from_agent,
            to_agent="*",  # Broadcast
            message_type=channel,
            payload=payload,
        )
        self._history.add(msg)
        
        # Deliver to subscribers
        delivered = 0
        for sub in self._channels.get(channel, []):
            if exclude_sender and sub.agent_id == from_agent:
                continue
            
            # Apply filters
            if not self._matches_filters(payload, sub.filters):
                continue
            
            try:
                if asyncio.iscoroutinefunction(sub.handler):
                    await sub.handler(from_agent, payload)
                else:
                    sub.handler(from_agent, payload)
                delivered += 1
            except Exception as e:
                logging.warning(f"Handler error on channel {channel}: {e}")
        
        self._enhanced_metrics["channel_messages"][channel] += delivered
        return delivered
    
    def _matches_filters(self, payload: dict[str, Any], filters: dict[str, Any]) -> bool:
        """Check if payload matches filters."""
        for key, value in filters.items():
            if key not in payload:
                return False
            if payload[key] != value:
                return False
        return True
    
    # ==================== Direct Messaging ====================
    
    async def send_direct(
        self,
        msg: AgentMessage,
        check_rate_limit: bool = True,
    ) -> bool:
        """Send a direct message to a specific agent.
        
        Args:
            msg: The message to send.
            check_rate_limit: Whether to check rate limits.
            
        Returns:
            True if message was queued successfully.
        """
        # Rate limiting
        if check_rate_limit:
            rate_limit = self._rate_limits.get(msg.from_agent, self.DEFAULT_RATE_LIMIT)
            if not rate_limit.check_and_record():
                self._enhanced_metrics["rate_limit_hits"][msg.from_agent] += 1
                logging.warning(f"Rate limit exceeded for {msg.from_agent}")
                return False
        
        # Add to history
        self._history.add(msg)
        
        # Use base bus for delivery
        return await self._base_bus.send(msg)
    
    async def send_and_wait(
        self,
        msg: AgentMessage,
        timeout: float = 30.0,
    ) -> Optional[MessageResponse]:
        """Send message and wait for response."""
        self._history.add(msg)
        return await self._base_bus.send_and_wait(msg, timeout=timeout)
    
    async def receive(
        self,
        agent_name: str,
        timeout: float = 1.0,
    ) -> Optional[AgentMessage]:
        """Receive next message for an agent."""
        return await self._base_bus.receive(agent_name, timeout=timeout)
    
    # ==================== Routing ====================
    
    def set_route(self, agent_id: str, channel: str) -> None:
        """Set preferred channel for an agent."""
        self._routing_table[agent_id] = channel
    
    def get_route(self, agent_id: str) -> Optional[str]:
        """Get preferred channel for an agent."""
        return self._routing_table.get(agent_id)
    
    async def route_to_agent(
        self,
        agent_id: str,
        from_agent: str,
        payload: dict[str, Any],
        message_type: str = "routed",
    ) -> bool:
        """Route a message to an agent via their preferred channel."""
        channel = self._routing_table.get(agent_id)
        
        if channel:
            # Use channel
            await self.publish(
                channel=channel,
                from_agent=from_agent,
                payload={**payload, "target_agent": agent_id},
            )
            return True
        else:
            # Direct message
            msg = AgentMessage(
                from_agent=from_agent,
                to_agent=agent_id,
                message_type=message_type,
                payload=payload,
            )
            return await self.send_direct(msg)
    
    # ==================== Rate Limiting ====================
    
    def set_rate_limit(self, agent_id: str, rate_limit: RateLimit) -> None:
        """Set rate limit for an agent."""
        self._rate_limits[agent_id] = rate_limit
    
    def get_rate_limit(self, agent_id: str) -> RateLimit:
        """Get rate limit for an agent."""
        return self._rate_limits.get(agent_id, self.DEFAULT_RATE_LIMIT)
    
    # ==================== History ====================
    
    def get_history(
        self,
        from_agent: Optional[str] = None,
        to_agent: Optional[str] = None,
        message_type: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: int = 50,
    ) -> list[AgentMessage]:
        """Query message history."""
        return self._history.query(
            from_agent=from_agent,
            to_agent=to_agent,
            message_type=message_type,
            since=since,
            limit=limit,
        )
    
    def replay_to_agent(
        self,
        agent_id: str,
        message_type: Optional[str] = None,
        limit: int = 10,
    ) -> int:
        """Replay recent messages to an agent.
        
        Returns number of messages replayed.
        """
        recent = self._history.query(
            to_agent=agent_id,
            message_type=message_type,
            limit=limit,
        )
        
        for msg in recent:
            # Queue the message again
            asyncio.create_task(self._base_bus.send(msg))
        
        self._enhanced_metrics["replay_count"] += len(recent)
        return len(recent)
    
    # ==================== Registration ====================
    
    def register_agent(self, agent_name: str) -> None:
        """Register an agent with the bus."""
        self._base_bus.register_agent(agent_name)
        self._rate_limits[agent_name] = RateLimit()
    
    def unregister_agent(self, agent_name: str) -> None:
        """Unregister an agent."""
        self._base_bus.unregister_agent(agent_name)
        self._rate_limits.pop(agent_name, None)
        
        # Remove from all channels
        for channel in self._agent_channels.get(agent_name, []):
            self.unsubscribe(channel, agent_name)
        
        self._agent_channels.pop(agent_name, None)
        self._routing_table.pop(agent_name, None)
    
    # ==================== Status & Metrics ====================
    
    def get_stats(self) -> dict[str, Any]:
        """Get comprehensive bus statistics."""
        base_stats = self._base_bus.get_stats()
        
        return {
            **base_stats,
            "channels": {
                name: len(subs) for name, subs in self._channels.items()
            },
            "routing_table_size": len(self._routing_table),
            "rate_limited_agents": list(self._rate_limits.keys()),
            "history_size": len(self._history.messages),
            "enhanced_metrics": {
                "channel_messages": dict(self._enhanced_metrics["channel_messages"]),
                "rate_limit_hits": dict(self._enhanced_metrics["rate_limit_hits"]),
                "replay_count": self._enhanced_metrics["replay_count"],
            },
        }
    
    def get_channel_subscribers(self, channel: str) -> list[str]:
        """Get list of agents subscribed to a channel."""
        return [sub.agent_id for sub in self._channels.get(channel, [])]
    
    def get_agent_channels(self, agent_id: str) -> list[str]:
        """Get channels an agent is subscribed to."""
        return self._agent_channels.get(agent_id, []).copy()
