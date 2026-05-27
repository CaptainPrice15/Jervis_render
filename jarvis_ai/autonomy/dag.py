from jarvis_ai.system_logger import trace_class
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any

@dataclass
@trace_class
class TaskNode:
    id: str
    description: str
    assigned_role: str = "generalist"
    dependencies: List[str] = field(default_factory=list)
    status: str = "pending" # pending, running, completed, failed
    output: Optional[str] = None
    error: Optional[str] = None

@trace_class
class TaskDAG:
    def __init__(self):
        self.nodes: Dict[str, TaskNode] = {}

    def add_node(self, node: TaskNode):
        self.nodes[node.id] = node

    def get_ready_tasks(self) -> List[TaskNode]:
        """Return tasks that are 'pending' and have all dependencies 'completed'."""
        ready = []
        for node in self.nodes.values():
            if node.status == "pending":
                all_deps_met = all(
                    dep_id in self.nodes and self.nodes[dep_id].status == "completed"
                    for dep_id in node.dependencies
                )
                if all_deps_met:
                    ready.append(node)
        return ready

    def mark_running(self, node_id: str):
        if node_id in self.nodes:
            self.nodes[node_id].status = "running"

    def mark_completed(self, node_id: str, output: str):
        if node_id in self.nodes:
            self.nodes[node_id].status = "completed"
            self.nodes[node_id].output = output

    def mark_failed(self, node_id: str, error: str):
        if node_id in self.nodes:
            self.nodes[node_id].status = "failed"
            self.nodes[node_id].error = error
            
    def is_complete(self) -> bool:
        """True if all nodes are either completed or failed (and we can't proceed)."""
        # If any node is pending or running, we are not complete.
        for node in self.nodes.values():
            if node.status in ("pending", "running"):
                return False
        return True

    def get_parent_outputs(self, node_id: str) -> str:
        """Collect outputs from completed dependencies to pass as context."""
        if node_id not in self.nodes:
            return ""
        node = self.nodes[node_id]
        context = []
        for dep_id in node.dependencies:
            if dep_id in self.nodes and self.nodes[dep_id].status == "completed":
                context.append(f"Output from previous task '{self.nodes[dep_id].description}':\n{self.nodes[dep_id].output}")
        return "\n\n".join(context)
