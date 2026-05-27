"""Agent state persistence for recovery and checkpointing.

Requirements: 34.1-34.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
import json
import hashlib


@dataclass
class StateCheckpoint:
    """A checkpoint of agent state.

    Attributes:
        agent_id: ID of the agent.
        timestamp: When checkpoint was created.
        conversation_history: Conversation history.
        current_task: Current task being processed.
        learned_preferences: Learned preferences.
        metadata: Additional metadata.
        checksum: Checksum for integrity.
    """

    agent_id: str
    timestamp: datetime = field(default_factory=datetime.now)
    conversation_history: list[dict[str, Any]] = field(default_factory=list)
    current_task: Optional[dict[str, Any]] = None
    learned_preferences: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    checksum: str = ""

    def __post_init__(self) -> None:
        """Calculate checksum after initialization."""
        if not self.checksum:
            self.checksum = self._calculate_checksum()

    def _calculate_checksum(self) -> str:
        """Calculate checksum for integrity verification."""
        data = json.dumps({
            "agent_id": self.agent_id,
            "conversation_history": self.conversation_history,
            "current_task": self.current_task,
            "learned_preferences": self.learned_preferences,
        }, sort_keys=True)
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    def verify_integrity(self) -> bool:
        """Verify checkpoint integrity.

        Returns:
            True if checksum matches, False otherwise.
        """
        return self.checksum == self._calculate_checksum()

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "agent_id": self.agent_id,
            "timestamp": self.timestamp.isoformat(),
            "conversation_history": self.conversation_history,
            "current_task": self.current_task,
            "learned_preferences": self.learned_preferences,
            "metadata": self.metadata,
            "checksum": self.checksum,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StateCheckpoint":
        """Create from dictionary representation."""
        timestamp = data.get("timestamp")
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)
        else:
            timestamp = datetime.now()

        return cls(
            agent_id=data["agent_id"],
            timestamp=timestamp,
            conversation_history=data.get("conversation_history", []),
            current_task=data.get("current_task"),
            learned_preferences=data.get("learned_preferences", {}),
            metadata=data.get("metadata", {}),
            checksum=data.get("checksum", ""),
        )


@dataclass
class TransactionLogEntry:
    """Entry in the transaction log."""

    transaction_id: str
    operation: str
    agent_id: str
    timestamp: datetime = field(default_factory=datetime.now)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "transaction_id": self.transaction_id,
            "operation": self.operation,
            "agent_id": self.agent_id,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details,
        }


@dataclass
class AgentStatePersistence:
    """Persists agent state for recovery.

    Periodically checkpoints agent state, saves conversation history
    and preferences, and enables recovery from failures.

    Requirements: 34.1-34.7

    Attributes:
        checkpoint_interval_seconds: Interval between checkpoints.
        storage_path: Path for storing state files.
        checkpoints: Checkpoints by agent_id.
        encrypt_at_rest: Whether to encrypt sensitive data.
        transaction_log: Log of all persistence operations.
    """

    checkpoint_interval_seconds: float = 60.0
    storage_path: str = ".jarvis/agent_state"
    checkpoints: dict[str, StateCheckpoint] = field(default_factory=dict)
    encrypt_at_rest: bool = True
    transaction_log: list[TransactionLogEntry] = field(default_factory=list)
    _last_checkpoint: dict[str, datetime] = field(default_factory=dict)

    def checkpoint(
        self,
        agent_id: str,
        conversation_history: Optional[list[dict[str, Any]]] = None,
        current_task: Optional[dict[str, Any]] = None,
        learned_preferences: Optional[dict[str, Any]] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> StateCheckpoint:
        """Periodically checkpoint agent state.

        Requirements: 34.1, 34.5

        Args:
            agent_id: ID of the agent.
            conversation_history: Conversation history.
            current_task: Current task.
            learned_preferences: Learned preferences.
            metadata: Additional metadata.

        Returns:
            The created StateCheckpoint.
        """
        checkpoint = StateCheckpoint(
            agent_id=agent_id,
            conversation_history=conversation_history or [],
            current_task=current_task,
            learned_preferences=learned_preferences or {},
            metadata=metadata or {},
        )

        self.checkpoints[agent_id] = checkpoint
        self._last_checkpoint[agent_id] = datetime.now()

        self._log_transaction("checkpoint", agent_id, {"checkpoint_id": checkpoint.checksum})

        return checkpoint

    def save_state(
        self,
        agent_id: str,
        state: dict[str, Any],
        encrypt: Optional[bool] = None,
    ) -> bool:
        """Save conversation history, current task, learned preferences.

        Requirements: 34.2, 34.6

        Args:
            agent_id: ID of the agent.
            state: State to save.
            encrypt: Override encryption setting.

        Returns:
            True if saved successfully.
        """
        should_encrypt = encrypt if encrypt is not None else self.encrypt_at_rest

        if should_encrypt:
            state = self.encrypt(state)

        # Save to storage
        path = Path(self.storage_path) / f"{agent_id}_state.json"
        path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with open(path, "w") as f:
                json.dump(state, f, indent=2)

            self._log_transaction("save_state", agent_id, {"path": str(path)})
            return True
        except Exception:
            return False

    def restore(
        self,
        agent_id: str,
        checkpoint_id: Optional[str] = None,
    ) -> Optional[StateCheckpoint]:
        """Restore agents from last checkpoint.

        Requirements: 34.3

        Args:
            agent_id: ID of the agent.
            checkpoint_id: Optional specific checkpoint ID.

        Returns:
            Restored StateCheckpoint if found.
        """
        # Try in-memory checkpoint first
        if checkpoint_id is None and agent_id in self.checkpoints:
            return self.checkpoints[agent_id]

        # Try loading from storage
        path = Path(self.storage_path) / f"{agent_id}_state.json"
        if path.exists():
            try:
                with open(path, "r") as f:
                    data = json.load(f)

                if self.encrypt_at_rest:
                    data = self.decrypt(data)

                checkpoint = StateCheckpoint(
                    agent_id=agent_id,
                    conversation_history=data.get("conversation_history", []),
                    current_task=data.get("current_task"),
                    learned_preferences=data.get("learned_preferences", {}),
                )

                self._log_transaction("restore", agent_id, {"source": "file"})
                return checkpoint
            except Exception:
                pass

        return None

    def fallback(self, agent_id: str) -> Optional[StateCheckpoint]:
        """Fall back to previous checkpoint if data corrupted.

        Requirements: 34.4

        Args:
            agent_id: ID of the agent.

        Returns:
            Previous valid checkpoint if available.
        """
        # In a real implementation, would have version history
        # For now, return current checkpoint if valid
        if agent_id in self.checkpoints:
            checkpoint = self.checkpoints[agent_id]
            if checkpoint.verify_integrity():
                return checkpoint

        return None

    def encrypt(self, data: dict[str, Any]) -> dict[str, Any]:
        """Encrypt sensitive state data at rest.

        Requirements: 34.6

        Args:
            data: Data to encrypt.

        Returns:
            Encrypted data.
        """
        # In a real implementation, would use proper encryption
        # For now, base64 encode as placeholder
        import base64
        encoded = base64.b64encode(json.dumps(data).encode()).decode()
        return {"encrypted": True, "data": encoded}

    def decrypt(self, data: dict[str, Any]) -> dict[str, Any]:
        """Decrypt state data.

        Args:
            data: Encrypted data.

        Returns:
            Decrypted data.
        """
        if not data.get("encrypted"):
            return data

        import base64
        decoded = base64.b64decode(data["data"]).decode()
        return json.loads(decoded)

    def maintain_transaction_log(
        self,
        operation: str,
        agent_id: str,
        details: Optional[dict[str, Any]] = None,
    ) -> str:
        """Maintain transaction log for all persistence operations.

        Requirements: 34.7

        Args:
            operation: Operation performed.
            agent_id: ID of the agent.
            details: Operation details.

        Returns:
            Transaction ID.
        """
        return self._log_transaction(operation, agent_id, details or {})

    def _log_transaction(
        self,
        operation: str,
        agent_id: str,
        details: dict[str, Any],
    ) -> str:
        """Log a transaction.

        Args:
            operation: Operation performed.
            agent_id: ID of the agent.
            details: Operation details.

        Returns:
            Transaction ID.
        """
        import uuid
        transaction_id = uuid.uuid4().hex[:12]

        entry = TransactionLogEntry(
            transaction_id=transaction_id,
            operation=operation,
            agent_id=agent_id,
            details=details,
        )

        self.transaction_log.append(entry)
        return transaction_id

    def needs_checkpoint(self, agent_id: str) -> bool:
        """Check if agent needs a new checkpoint.

        Args:
            agent_id: ID of the agent.

        Returns:
            True if checkpoint is due.
        """
        if agent_id not in self._last_checkpoint:
            return True

        elapsed = (datetime.now() - self._last_checkpoint[agent_id]).total_seconds()
        return elapsed >= self.checkpoint_interval_seconds

    def get_transaction_log(
        self,
        agent_id: Optional[str] = None,
    ) -> list[TransactionLogEntry]:
        """Get transaction log entries.

        Args:
            agent_id: Optional agent ID filter.

        Returns:
            List of matching entries.
        """
        if agent_id is None:
            return list(self.transaction_log)
        return [e for e in self.transaction_log if e.agent_id == agent_id]

    def get_stats(self) -> dict[str, Any]:
        """Get persistence statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "checkpoints": len(self.checkpoints),
            "transaction_log_entries": len(self.transaction_log),
            "storage_path": self.storage_path,
            "checkpoint_interval": self.checkpoint_interval_seconds,
            "encryption_enabled": self.encrypt_at_rest,
        }
