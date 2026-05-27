"""Agentic GUI enhancements - add these to the main gui.py file.

This module contains the additional methods and modifications needed
to connect the new agentic features (BDI, Hierarchical Factory, Failure Learning)
to the Jervis GUI.

INSTRUCTIONS:
1. Add the new parameters to JervisApp.__init__
2. Add setup_hierarchy_tab method
3. Add polling methods for BDI, Failure, and Hierarchy stats
"""

# ============== ADD TO JervisApp.__init__ ==============
# Replace the __init__ signature with:
"""
def __init__(self, assistant, bus=None, assistant_actor=None, agent_manager=None, voice=None, bdi_brain=None, failure_learner=None, enhanced_comm=None):
    ...
    self.bdi_brain = bdi_brain
    self.failure_learner = failure_learner
    self.enhanced_comm = enhanced_comm
    ...
    # Add after tab creation:
    self.tab_hierarchy = self.tabview.add("Agent Hierarchy")
    ...
    self.setup_hierarchy_tab()
    
    # Add after setup calls:
    self.after(3000, self._poll_bdi_stats)
    self.after(5000, self._poll_failure_stats)
"""

# ============== ADD THESE METHODS TO JervisApp ==============

def setup_hierarchy_tab(self):
    """Agent Hierarchy tab with tree visualization and resource monitoring."""
    self.tab_hierarchy.grid_columnconfigure(0, weight=1)
    self.tab_hierarchy.grid_rowconfigure(1, weight=1)
    
    header = ctk.CTkLabel(self.tab_hierarchy, text="AGENT HIERARCHY", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"])
    header.grid(row=0, column=0, pady=20, padx=20, sticky="w")
    
    main_frame = ctk.CTkFrame(self.tab_hierarchy, fg_color="transparent")
    main_frame.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
    main_frame.grid_columnconfigure(0, weight=2)
    main_frame.grid_columnconfigure(1, weight=1)
    main_frame.grid_rowconfigure(0, weight=1)
    
    # Left: Hierarchy tree
    tree_frame = ctk.CTkFrame(main_frame, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
    tree_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
    tree_frame.grid_columnconfigure(0, weight=1)
    tree_frame.grid_rowconfigure(1, weight=1)
    
    ctk.CTkLabel(tree_frame, text="HIERARCHY TREE", font=FuturisticStyle.FONT_BOLD, text_color=COLORS["accent"]).grid(row=0, column=0, pady=15, padx=20, sticky="w")
    
    self.hierarchy_tree = ctk.CTkTextbox(tree_frame, fg_color="#050508", text_color=COLORS["success"], font=FuturisticStyle.FONT_MONO)
    self.hierarchy_tree.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
    self.hierarchy_tree.configure(state="disabled")
    
    # Right: Resource pools
    resource_frame = ctk.CTkFrame(main_frame, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
    resource_frame.grid(row=0, column=1, sticky="nsew")
    resource_frame.grid_columnconfigure(1, weight=1)
    
    ctk.CTkLabel(resource_frame, text="RESOURCE POOLS", font=FuturisticStyle.FONT_BOLD, text_color=COLORS["accent"]).grid(row=0, column=0, columnspan=2, pady=15, padx=20, sticky="w")
    
    self.resource_labels = {}
    resource_metrics = [
        ("Total Agents", "0"),
        ("Max Depth", "0"),
        ("CPU Allocated", "0%"),
        ("Memory Allocated", "0 MB"),
    ]
    for i, (label, default) in enumerate(resource_metrics, start=1):
        ctk.CTkLabel(resource_frame, text=label, font=FuturisticStyle.FONT_MAIN).grid(row=i, column=0, padx=20, pady=8, sticky="w")
        val_lbl = ctk.CTkLabel(resource_frame, text=default, font=FuturisticStyle.FONT_MAIN, text_color=COLORS["accent_dim"])
        val_lbl.grid(row=i, column=1, padx=20, pady=8, sticky="e")
        self.resource_labels[label] = val_lbl
    
    # Spawn child agent button
    spawn_frame = ctk.CTkFrame(resource_frame, fg_color="transparent")
    spawn_frame.grid(row=5, column=0, columnspan=2, pady=20, padx=20, sticky="ew")
    spawn_frame.grid_columnconfigure(0, weight=1)
    
    ctk.CTkButton(
        spawn_frame, text="Spawn Child Agent",
        command=self._show_spawn_dialog,
        fg_color=COLORS["accent"], text_color=COLORS["bg"],
        font=FuturisticStyle.FONT_BOLD, height=40
    ).grid(row=0, column=0, sticky="ew")
    
    self.after(4000, self._poll_hierarchy_status)


def _poll_bdi_stats(self):
    """Update BDI brain statistics in the GUI."""
    if self.bdi_brain and hasattr(self, 'monitor'):
        summary = self.bdi_brain.get_context_summary()
        self.monitor.update_bdi("Beliefs", summary.get("total_beliefs", 0))
        self.monitor.update_bdi("Active Desires", summary.get("active_desires", 0))
        self.monitor.update_bdi("High Confidence", summary.get("high_confidence_beliefs", 0))
        self.monitor.update_bdi("Current Intention", summary.get("current_intention") or "None")
    self.after(5000, self._poll_bdi_stats)


def _poll_failure_stats(self):
    """Update failure learning statistics in the GUI."""
    if self.failure_learner and hasattr(self, 'monitor'):
        stats = self.failure_learner.get_pattern_stats()
        self.monitor.update_failure("Known Patterns", stats.get("total_patterns", 0))
        self.monitor.update_failure("Recovery Success", f"{stats.get('success_rate', 0)*100:.0f}%")
        self.monitor.update_failure("Auto-Fixes", stats.get("successful_recoveries", 0))
    self.after(10000, self._poll_failure_stats)


def _poll_hierarchy_status(self):
    """Update hierarchy tree visualization."""
    if hasattr(self, 'assistant') and hasattr(self.assistant, 'agent_factory'):
        factory = self.assistant.agent_factory
        if factory and hasattr(factory, 'get_resource_status'):
            status = factory.get_resource_status()
            
            # Update resource labels
            self.resource_labels["Total Agents"].configure(text=str(status.get("total_agents", 0)))
            self.resource_labels["Max Depth"].configure(text=str(status.get("hierarchy_depth", 0)))
            self.resource_labels["CPU Allocated"].configure(text=f"{status.get('total_cpu_used', 0):.1f}%")
            self.resource_labels["Memory Allocated"].configure(text=f"{status.get('total_memory_used_mb', 0):.1f} MB")
            
            # Update tree
            self.hierarchy_tree.configure(state="normal")
            self.hierarchy_tree.delete("1.0", "end")
            
            if hasattr(factory, 'get_hierarchy'):
                for agent_id in list(factory.active_agents.keys())[:5]:
                    tree = factory.get_hierarchy(agent_id)
                    self._render_hierarchy_tree(tree, 0)
            
            self.hierarchy_tree.configure(state="disabled")
    
    self.after(5000, self._poll_hierarchy_status)


def _render_hierarchy_tree(self, node: dict, depth: int):
    """Recursively render hierarchy tree."""
    indent = "  " * depth
    agent_id = node.get("agent_id", "unknown")
    children = node.get("children", [])
    
    line = f"{indent}{'└─' if depth > 0 else '●'} {agent_id}\n"
    self.hierarchy_tree.insert("end", line)
    
    for child in children:
        self._render_hierarchy_tree(child, depth + 1)


def _show_spawn_dialog(self):
    """Show dialog to spawn a child agent."""
    dialog = ctk.CTkInputDialog(
        text="Enter agent role and task (e.g., 'researcher: Find Python tutorials'):",
        title="Spawn Child Agent",
    )
    input_text = dialog.get_input()
    if input_text and ":" in input_text:
        role, task = input_text.split(":", 1)
        role = role.strip()
        task = task.strip()
        
        if self.bdi_brain:
            # Add as desire
            self.bdi_brain.add_desire(task, priority=0.7, created_by="gui")
            self.monitor.log_event(f"Added desire: {task[:50]}...")
        
        self.add_bubble(f"Spawning {role} agent for: {task[:60]}...", "System")


# ============== MODIFY DetailedSystemMonitor ==============
# Add these methods to the DetailedSystemMonitor class:

"""
def update_bdi(self, metric, value):
    if metric in self.bdi_labels:
        self.bdi_labels[metric].configure(text=str(value))

def update_failure(self, metric, value):
    if metric in self.failure_labels:
        self.failure_labels[metric].configure(text=str(value))
"""

# ============== MODIFY main.py TO INITIALIZE ==============
# Add to the main block:

"""
from jarvis_ai.agents.bdi import BDIBrain
from jarvis_ai.agents.failure_learning import FailureLearner
from jarvis_ai.agents.protocol_v2 import EnhancedCommBus
from jarvis_ai.agents.hierarchical_factory import HierarchicalAgentFactory, ResourceBudget

# Initialize BDI Brain
bdi_brain = BDIBrain(memory) if settings.enable_bdi_brain else None

# Initialize Failure Learner
failure_learner = FailureLearner(memory) if settings.enable_failure_learning else None

# Initialize Enhanced Communication
enhanced_comm = EnhancedCommBus() if settings.enable_enhanced_comm else None

# Use Hierarchical Factory for agents
if settings.enable_agent_swarm:
    factory = HierarchicalAgentFactory(
        memory=memory,
        tools=tools,
        backend=primary_backend,
        max_concurrent_agents=5,
        max_depth=settings.agent_max_depth,
    )
    agent_manager = AgentManager(settings, memory, tools, primary_backend, bus=bus)
    agent_manager.initialize()
    assistant.agent_factory = factory

# Pass to GUI
app = JervisApp(
    assistant, 
    bus=bus, 
    assistant_actor=None, 
    agent_manager=agent_manager, 
    voice=voice,
    bdi_brain=bdi_brain,
    failure_learner=failure_learner,
    enhanced_comm=enhanced_comm,
)
"""
