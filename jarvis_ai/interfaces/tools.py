from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import abc
from typing import Any, Callable, Dict, List, Optional
from pathlib import Path


@trace_class
class IToolSpec(abc.ABC):
    @property
    @abc.abstractmethod
    def name(self) -> str: ...

    @property
    @abc.abstractmethod
    def description(self) -> str: ...

    @property
    @abc.abstractmethod
    def input_schema(self) -> dict[str, Any]: ...

    @property
    @abc.abstractmethod
    def handler(self) -> Callable[[dict[str, Any]], str]: ...


@trace_class
class IToolRegistry(abc.ABC):
    @abc.abstractmethod
    def register(self, spec: IToolSpec) -> None: ...

    @abc.abstractmethod
    def load_plugins(self, plugins_dir: Path) -> int: ...

    @abc.abstractmethod
    def list_for_model(self) -> list[dict[str, Any]]: ...

    @abc.abstractmethod
    async def execute(self, name: str, arguments_json: str) -> str: ...