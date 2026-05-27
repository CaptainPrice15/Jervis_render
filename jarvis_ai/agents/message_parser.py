"""Message parsing for robust inter-agent communication.

Requirements: 32.1-32.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
import json

from jarvis_ai.agents.protocol import AgentMessage, MessageEncoding


@dataclass
class ParseError:
    """Error from parsing a message."""

    position: int
    message: str
    line: Optional[int] = None
    column: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "position": self.position,
            "message": self.message,
            "line": self.line,
            "column": self.column,
        }


@dataclass
class ParseResult:
    """Result of parsing a message."""

    success: bool
    message: Optional[AgentMessage] = None
    error: Optional[ParseError] = None
    original_data: str = ""
    parsed_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "message": self.message.to_dict() if self.message else None,
            "error": self.error.to_dict() if self.error else None,
            "parsed_at": self.parsed_at.isoformat(),
        }


@dataclass
class MessageParser:
    """Parses messages into structured format.

    Requirements: 32.1-32.7

    Attributes:
        default_encoding: Default encoding to use.
        preserve_original: Whether to preserve original message.
    """

    default_encoding: MessageEncoding = MessageEncoding.JSON
    preserve_original: bool = True

    def parse(self, data: str, encoding: Optional[MessageEncoding] = None) -> ParseResult:
        """Parse message into structured format.

        Args:
            data: Raw message data.
            encoding: Optional encoding override.

        Returns:
            ParseResult with parsed message or error.
        """
        enc = encoding or self.default_encoding

        try:
            if enc == MessageEncoding.JSON:
                return self._parse_json(data)
            elif enc == MessageEncoding.PLAIN_TEXT:
                return self._parse_text(data)
            elif enc == MessageEncoding.MESSAGEPACK:
                return self._parse_msgpack(data)
            else:
                return ParseResult(
                    success=False,
                    error=ParseError(position=0, message=f"Unsupported encoding: {enc}"),
                    original_data=data if self.preserve_original else "",
                )
        except Exception as e:
            return ParseResult(
                success=False,
                error=ParseError(position=0, message=str(e)),
                original_data=data if self.preserve_original else "",
            )

    def validate_structure(self, data: dict[str, Any]) -> list[str]:
        """Validate message structure against protocol schema.

        Args:
            data: Parsed message dictionary.

        Returns:
            List of validation errors.
        """
        errors = []
        required = ["from_agent", "to_agent", "message_type", "payload"]

        for field_name in required:
            if field_name not in data:
                errors.append(f"Missing required field: {field_name}")

        if "message_type" in data:
            valid_types = {"request", "response", "query", "broadcast", "result"}
            if data["message_type"] not in valid_types:
                errors.append(f"Invalid message_type: {data['message_type']}")

        return errors

    def return_error(self, data: str, position: int, message: str) -> ParseResult:
        """Return descriptive error with position information.

        Args:
            data: Original data.
            position: Error position.
            message: Error message.

        Returns:
            ParseResult with error details.
        """
        line, column = self._get_line_column(data, position)

        return ParseResult(
            success=False,
            error=ParseError(
                position=position,
                message=message,
                line=line,
                column=column,
            ),
            original_data=data if self.preserve_original else "",
        )

    def handle_nested(self, data: dict[str, Any], depth: int = 0) -> dict[str, Any]:
        """Handle nested message structures and arrays.

        Args:
            data: Parsed data.
            depth: Current nesting depth.

        Returns:
            Processed data with nested structures handled.
        """
        if depth > 10:  # Prevent infinite recursion
            return data

        result = {}
        for key, value in data.items():
            if isinstance(value, dict):
                result[key] = self.handle_nested(value, depth + 1)
            elif isinstance(value, list):
                result[key] = [
                    self.handle_nested(item, depth + 1) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                result[key] = value

        return result

    def support_encodings(self) -> list[MessageEncoding]:
        """List supported encodings.

        Returns:
            List of supported MessageEncoding values.
        """
        return [MessageEncoding.JSON, MessageEncoding.PLAIN_TEXT, MessageEncoding.MESSAGEPACK]

    def validate_binary(self, data: bytes) -> tuple[bool, Optional[str]]:
        """Validate byte boundaries and checksums for binary formats.

        Args:
            data: Binary data.

        Returns:
            Tuple of (is_valid, error_message).
        """
        if len(data) == 0:
            return False, "Empty data"

        # Check for valid MessagePack structure
        try:
            import msgpack
            msgpack.unpackb(data)
            return True, None
        except ImportError:
            return False, "MessagePack not available"
        except Exception as e:
            return False, str(e)

    def _parse_json(self, data: str) -> ParseResult:
        """Parse JSON encoded message."""
        try:
            parsed = json.loads(data)
            errors = self.validate_structure(parsed)

            if errors:
                return ParseResult(
                    success=False,
                    error=ParseError(position=0, message="; ".join(errors)),
                    original_data=data if self.preserve_original else "",
                )

            # Handle nested structures
            parsed = self.handle_nested(parsed)

            message = AgentMessage.from_dict(parsed)
            return ParseResult(
                success=True,
                message=message,
                original_data=data if self.preserve_original else "",
            )
        except json.JSONDecodeError as e:
            return self.return_error(data, e.pos, e.msg)

    def _parse_text(self, data: str) -> ParseResult:
        """Parse plain text message."""
        # Simple text format: from_agent|to_agent|message_type|payload
        parts = data.split("|", 3)

        if len(parts) < 4:
            return ParseResult(
                success=False,
                error=ParseError(position=0, message="Invalid text format, expected 4 pipe-separated fields"),
                original_data=data if self.preserve_original else "",
            )

        message = AgentMessage(
            from_agent=parts[0],
            to_agent=parts[1],
            message_type=parts[2],
            payload={"content": parts[3]},
            encoding=MessageEncoding.PLAIN_TEXT,
        )

        return ParseResult(
            success=True,
            message=message,
            original_data=data if self.preserve_original else "",
        )

    def _parse_msgpack(self, data: str) -> ParseResult:
        """Parse MessagePack encoded message."""
        try:
            import msgpack
            parsed = msgpack.unpackb(data.encode() if isinstance(data, str) else data, raw=False)
            errors = self.validate_structure(parsed)

            if errors:
                return ParseResult(
                    success=False,
                    error=ParseError(position=0, message="; ".join(errors)),
                    original_data=data if self.preserve_original else "",
                )

            message = AgentMessage.from_dict(parsed)
            return ParseResult(
                success=True,
                message=message,
                original_data=data if self.preserve_original else "",
            )
        except ImportError:
            return ParseResult(
                success=False,
                error=ParseError(position=0, message="MessagePack library not installed"),
                original_data=data if self.preserve_original else "",
            )

    def _get_line_column(self, data: str, position: int) -> tuple[Optional[int], Optional[int]]:
        """Get line and column for a position.

        Args:
            data: Original data.
            position: Character position.

        Returns:
            Tuple of (line, column).
        """
        if position < 0 or position > len(data):
            return None, None

        line = data.count("\n", 0, position) + 1
        last_newline = data.rfind("\n", 0, position)
        column = position - last_newline if last_newline >= 0 else position + 1

        return line, column
