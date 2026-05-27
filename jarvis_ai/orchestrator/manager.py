from jarvis_ai.system_logger import trace_class
import asyncio
from typing import List, Dict
from jarvis_ai.memory import MemoryStore
from .action import JarvisAction

@trace_class
class ActionOrchestrator:
    """Manages the execution, approval, and reversion of JarvisActions."""
    
    def __init__(self, memory: MemoryStore):
        self.memory = memory
        self.undo_stack: List[JarvisAction] = []
        self.pending_approvals: Dict[int, JarvisAction] = {}
        self._next_id = 1

    async def submit_action(self, action: JarvisAction) -> str:
        """Submit an action. If it requires approval, it's queued. Otherwise, executed instantly."""
        if action.requires_approval():
            # Backpressure: if queue >= 10, drop lowest priority action
            if len(self.pending_approvals) >= 10:
                # Find action with lowest priority
                lowest_id = min(self.pending_approvals, key=lambda k: self.pending_approvals[k].priority)
                dropped_action = self.pending_approvals.pop(lowest_id)
                self.memory.add_fact(
                    f"Dropped low-priority action due to queue limit: {dropped_action.describe()}",
                    source="orchestrator"
                )
            action_id = self._next_id
            self._next_id += 1
            self.pending_approvals[action_id] = action
            return f"Action requires approval: {action.describe()}. Use 'approve {action_id}' to execute."
        else:
            # Execute instantly
            try:
                result = await action.execute()
                self.undo_stack.append(action)
                self.memory.add_fact(f"Executed Action: {action.describe()} | Result: {result}", source="orchestrator")
                return f"Executed instantly: {result}"
            except Exception as e:
                return f"Failed to execute action '{action.describe()}': {str(e)}"

    async def approve_action(self, action_id: int) -> str:
        """Approve and execute a pending action."""
        if action_id not in self.pending_approvals:
            return f"No pending action found with ID {action_id}."
            
        action = self.pending_approvals.pop(action_id)
        try:
            result = await action.execute()
            self.undo_stack.append(action)
            self.memory.add_fact(f"Approved and Executed Action: {action.describe()} | Result: {result}", source="orchestrator")
            return f"Successfully executed: {result}"
        except Exception as e:
            return f"Execution failed after approval: {str(e)}"

    async def reject_action(self, action_id: int) -> str:
        """Reject a pending action."""
        if action_id in self.pending_approvals:
            action = self.pending_approvals.pop(action_id)
            return f"Rejected action: {action.describe()}"
        return f"No pending action found with ID {action_id}."

    async def revert_last_action(self) -> str:
        """Undo the last executed action."""
        if not self.undo_stack:
            return "No actions available to revert."
            
        action = self.undo_stack.pop()
        try:
            result = await action.revert()
            self.memory.add_fact(f"Reverted Action: {action.describe()} | Result: {result}", source="orchestrator")
            return f"Successfully reverted: {result}"
        except Exception as e:
            # If revert fails, push it back to the stack so it's not lost
            self.undo_stack.append(action)
            return f"Failed to revert action '{action.describe()}': {str(e)}"

    def get_pending_summary(self) -> str:
        if not self.pending_approvals:
            return ""
        lines = ["Pending Approvals:"]
        for aid, action in self.pending_approvals.items():
            lines.append(f"  [{aid}] {action.describe()}")
        return "\n".join(lines)

    async def handle_threat_event(self, event) -> None:
        """Handle THREAT_DETECTED events from the bus."""
        from jarvis_ai.orchestrator.defense_actions import TerminateProcessAction, BlockIPAction, RemoveRegistryKeyAction, ModifyACLAction
        import os
        
        data = event.data
        threat_type = data.get("threat_type")
        details = data.get("details", {})
        
        try:
            if threat_type == "process" and "pid" in details:
                action = TerminateProcessAction(details["pid"], details.get("name", "unknown"), details.get("cmdline", ""))
                await self.submit_action(action)
            elif threat_type == "network":
                if "pid" in details and details["pid"] is not None:
                    action = TerminateProcessAction(details["pid"], details.get("name", "unknown"))
                    await self.submit_action(action)
                if "remote_addr" in details:
                    remote_ip = details["remote_addr"].split(":")[0]
                    action = BlockIPAction(remote_ip)
                    await self.submit_action(action)
            elif threat_type == "registry" and "name" in details:
                action = RemoveRegistryKeyAction(
                    key_path=details.get("key_path", ""),
                    value_name=details.get("name", ""),
                    value_data=details.get("value", "")
                )
                await self.submit_action(action)
            elif threat_type == "filesystem" and "path" in details and ".jervis_canary.json" in details["path"]:
                # Ransomware lockdown
                docs_path = os.path.expanduser("~/Documents")
                await self.submit_action(ModifyACLAction(docs_path, lock=True))
                desktop_path = os.path.expanduser("~/Desktop")
                await self.submit_action(ModifyACLAction(desktop_path, lock=True))
        except Exception as e:
            self.memory.add_fact(f"Error handling threat event: {str(e)}", source="orchestrator")
