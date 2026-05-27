import sys
import os
from pathlib import Path

# Prevent OpenMP conflicts on Windows with PyTorch/ONNX
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

# Path Fix: Ensure the project root is in sys.path so absolute imports work
root_path = Path(__file__).parent.parent
if str(root_path) not in sys.path:
    sys.path.append(str(root_path))

from jarvis_ai.system_logger import trace_class
import customtkinter as ctk
import tkinter as tk
from datetime import datetime
from typing import Optional
import asyncio
import threading
import re
import time
import psutil
from PIL import Image, ImageSequence, ImageTk

# --- STYLES & THEME ---
COLORS = {
    "bg": ("#f0f2f5", "#0a0b10"),            # Light / Deep Space Black
    "panel": ("#ffffff", "#12141d"),         # Light / Dark Navy Panel
    "accent": ("#0078D7", "#00f2ff"),        # Blue / Cyber Neon Cyan
    "accent_dim": ("#99c2e1", "#008b91"),    # Light Blue / Muted Cyan
    "text": ("#1e1e1e", "#e0e6ed"),          # Dark / Soft White
    "text_dim": ("#5b636a", "#7f8c9d"),      # Gray / Slate Gray
    "error": ("#d32f2f", "#ff4b4b"),         # Red / Neon Red
    "success": ("#2e7d32", "#00ff88"),       # Green / Neon Green
    "code_bg": ("#f8f9fa", "#1e212b"),       # Light Gray / Darker for code blocks
    "border": ("#d1d5db", "#2b2d3c"),        # Glass edge effect
}

def apply_hover_effect(widget, hover_color, normal_color):
    """Add hover color change effect to a widget."""
    def on_enter(e):
        widget.configure(fg_color=hover_color)
    def on_leave(e):
        widget.configure(fg_color=normal_color)
    widget.bind("<Enter>", on_enter)
    widget.bind("<Leave>", on_leave)

@trace_class
class FuturisticStyle:
    FONT_MAIN = ("Segoe UI", 14)
    FONT_BOLD = ("Segoe UI", 14, "bold")
    FONT_MONO = ("Consolas", 12)
    FONT_HEADER = ("Segoe UI", 18, "bold")

@trace_class
class AnimatedGIFCanvas:
    """Animated GIF drawn on a tkinter Canvas, scaled to fill."""
    def __init__(self, canvas: tk.Canvas, gif_path: str):
        self.canvas = canvas
        self._frames = []
        self._frame_index = 0
        self._image_id = None
        self._animating = False
        self._photo_images = []
        self._gif_path = gif_path

        try:
            self._pil_img = Image.open(gif_path)
            self._total_frames = getattr(self._pil_img, "n_frames", 1)
            self._animating = True
            self._resize_and_update()
        except Exception as e:
            print(f"GIF Error: {e}")

    def _resize_and_update(self):
        if not self._animating:
            return
        try:
            w = self.canvas.winfo_width() or 400
            h = self.canvas.winfo_height() or 400
            if w < 10 or h < 10:
                self.after(200, self._resize_and_update)
                return
            self._pil_img.seek(self._frame_index)
            resized = self._pil_img.copy().resize((w, h), Image.LANCZOS)
            photo = ImageTk.PhotoImage(resized)
            if self._image_id is None:
                self._image_id = self.canvas.create_image(0, 0, image=photo, anchor="nw")
            else:
                self.canvas.itemconfig(self._image_id, image=photo)
            self._photo_images.append(photo)
            if len(self._photo_images) > 3:
                self._photo_images = self._photo_images[-2:]
            self._frame_index = (self._frame_index + 1) % self._total_frames
        except Exception:
            pass
        self.after(80, self._resize_and_update)

    def after(self, ms, callback):
        self.canvas.after(ms, callback)

    def stop(self):
        self._animating = False

# --- GUI COMPONENTS ---

@trace_class
class MarkdownText(ctk.CTkFrame):
    """Parses basic markdown (code blocks and bold) and renders it using multiple widgets."""
    def __init__(self, master, text, text_color, bg_color, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.grid_columnconfigure(0, weight=1)
        
        # Simple split by code blocks
        blocks = re.split(r'(```.*?```)', text, flags=re.DOTALL)
        
        row = 0
        for block in blocks:
            if not block.strip():
                continue
                
            if block.startswith('```') and block.endswith('```'):
                # Code block
                code_content = block.strip('`').strip()
                if code_content.startswith('python'):
                    code_content = code_content[6:].strip()
                    
                code_frame = ctk.CTkFrame(self, fg_color=COLORS["code_bg"], corner_radius=8)
                code_frame.grid(row=row, column=0, sticky="ew", pady=5)
                code_frame.grid_columnconfigure(0, weight=1)
                
                code_label = ctk.CTkLabel(
                    code_frame, text=code_content, 
                    font=FuturisticStyle.FONT_MONO, 
                    text_color=COLORS["accent"],
                    justify="left", anchor="w"
                )
                code_label.grid(row=0, column=0, padx=10, pady=10, sticky="w")
                
                # Copy button for code
                copy_btn = ctk.CTkButton(
                    code_frame, text="Copy", width=50, height=24,
                    font=("Segoe UI", 10),
                    fg_color=COLORS["panel"],
                    command=lambda c=code_content: self.copy_to_clipboard(c)
                )
                apply_hover_effect(copy_btn, COLORS["accent_dim"][1], COLORS["panel"][1])
                copy_btn.grid(row=0, column=1, padx=10, pady=10, sticky="ne")
                
            else:
                # Text block
                lbl = ctk.CTkLabel(
                    self, text=block.strip(), 
                    fg_color=bg_color, 
                    text_color=text_color,
                    font=FuturisticStyle.FONT_MAIN,
                    wraplength=600,
                    justify="left", anchor="w"
                )
                lbl.grid(row=row, column=0, sticky="w", pady=2)
            row += 1

    def copy_to_clipboard(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

@trace_class
class ChatBubble(ctk.CTkFrame):
    """Clean dark card with white text, no background image. GIF visible between bubbles."""
    def __init__(self, master, text, sender="Jarvis", **kwargs):
        bg = "#151824" if sender == "Jarvis" else "#0d1520"
        super().__init__(master, fg_color=bg, corner_radius=10, **kwargs)
        self.grid_columnconfigure(0, weight=1)

        sender_color = "#00f2ff" if sender == "Jarvis" else "#008b91"

        self.sender_lbl = ctk.CTkLabel(
            self, text=sender,
            font=FuturisticStyle.FONT_BOLD, text_color=sender_color,
            anchor="w"
        )
        self.sender_lbl.grid(row=0, column=0, sticky="w", padx=16, pady=(10, 0))

        self.text_lbl = ctk.CTkLabel(
            self, text=text,
            font=("Segoe UI", 13), text_color="#f0f4ff",
            wraplength=520, justify="left", anchor="w"
        )
        self.text_lbl.grid(row=1, column=0, sticky="w", padx=16, pady=(4, 10))

    def configure(self, **kwargs):
        if "text" in kwargs:
            self.text_lbl.configure(text=kwargs.pop("text"))
        super().configure(**kwargs)

@trace_class
class TypingIndicator(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.grid_columnconfigure(0, weight=1)
        
        self.label = ctk.CTkLabel(
            self, text="Jarvis is reasoning...", 
            font=FuturisticStyle.FONT_MONO, text_color=COLORS["accent_dim"],
            padx=20, pady=5
        )
        self.label.grid(row=0, column=0, sticky="w")
        
        self.dots = 0
        self.is_typing = True
        self.animate()
        
    def animate(self):
        if not self.is_typing:
            return
        self.dots = (self.dots + 1) % 4
        self.label.configure(text="Jarvis is reasoning" + "." * self.dots)
        self.after(400, self.animate)
        
    def stop(self):
        self.is_typing = False
        self.destroy()

@trace_class
class DetailedSystemMonitor(ctk.CTkFrame):
    """Advanced dashboard for the Cognitive Core tab."""
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        
        # Metrics Section
        metrics_frame = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
        metrics_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=20)
        metrics_frame.columnconfigure(1, weight=1)
        
        ctk.CTkLabel(metrics_frame, text="SYSTEM METRICS", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"]).grid(row=0, column=0, columnspan=2, pady=15, padx=20, sticky="w")
        
        self.bars = {}
        metrics = ["CPU Load", "Memory Usage", "Context Window", "API Latency"]
        for i, metric in enumerate(metrics, start=1):
            ctk.CTkLabel(metrics_frame, text=metric, font=FuturisticStyle.FONT_MAIN).grid(row=i, column=0, padx=20, pady=10, sticky="w")
            bar = ctk.CTkProgressBar(metrics_frame, progress_color=COLORS["accent"], fg_color=COLORS["bg"])
            bar.grid(row=i, column=1, padx=20, pady=10, sticky="ew")
            bar.set(0)
            self.bars[metric] = bar
        
        # Agent Orchestration Section
        orchestration_frame = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
        orchestration_frame.grid(row=1, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 10))
        orchestration_frame.columnconfigure(1, weight=1)
        
        ctk.CTkLabel(orchestration_frame, text="AGENT ORCHESTRATION", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"]).grid(row=0, column=0, columnspan=2, pady=15, padx=20, sticky="w")
        
        self.orchestration_labels = {}
        orch_metrics = [
            ("Active Agents", "0"),
            ("Pending Tasks", "0"),
            ("Collaboration Sessions", "0"),
            ("Health Status", "OK"),
        ]
        for i, (label, default) in enumerate(orch_metrics, start=1):
            ctk.CTkLabel(orchestration_frame, text=label, font=FuturisticStyle.FONT_MAIN).grid(row=i, column=0, padx=20, pady=8, sticky="w")
            val_lbl = ctk.CTkLabel(orchestration_frame, text=default, font=FuturisticStyle.FONT_MAIN, text_color=COLORS["success"])
            val_lbl.grid(row=i, column=1, padx=20, pady=8, sticky="e")
            self.orchestration_labels[label] = val_lbl
        
        # BDI Brain Section  
        bdi_frame = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
        bdi_frame.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 10))
        bdi_frame.columnconfigure(1, weight=1)
        
        ctk.CTkLabel(bdi_frame, text="BDI COGNITIVE STATE", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"]).grid(row=0, column=0, columnspan=2, pady=15, padx=20, sticky="w")
        
        self.bdi_labels = {}
        bdi_metrics = [
            ("Beliefs", "0"),
            ("Active Desires", "0"),
            ("Current Intention", "None"),
            ("High Confidence", "0"),
        ]
        for i, (label, default) in enumerate(bdi_metrics, start=1):
            ctk.CTkLabel(bdi_frame, text=label, font=FuturisticStyle.FONT_MAIN).grid(row=i, column=0, padx=20, pady=8, sticky="w")
            val_lbl = ctk.CTkLabel(bdi_frame, text=default, font=FuturisticStyle.FONT_MAIN, text_color=COLORS["accent_dim"])
            val_lbl.grid(row=i, column=1, padx=20, pady=8, sticky="e")
            self.bdi_labels[label] = val_lbl
        
        # Failure Learning Section
        failure_frame = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
        failure_frame.grid(row=2, column=1, sticky="nsew", padx=20, pady=(0, 10))
        failure_frame.columnconfigure(1, weight=1)
        
        ctk.CTkLabel(failure_frame, text="FAILURE LEARNING", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"]).grid(row=0, column=0, columnspan=2, pady=15, padx=20, sticky="w")
        
        self.failure_labels = {}
        failure_metrics = [
            ("Known Patterns", "0"),
            ("Recovery Success", "0%"),
            ("Recent Failures", "0"),
            ("Auto-Fixes", "0"),
        ]
        for i, (label, default) in enumerate(failure_metrics, start=1):
            ctk.CTkLabel(failure_frame, text=label, font=FuturisticStyle.FONT_MAIN).grid(row=i, column=0, padx=20, pady=8, sticky="w")
            val_lbl = ctk.CTkLabel(failure_frame, text=default, font=FuturisticStyle.FONT_MAIN, text_color=COLORS["accent_dim"])
            val_lbl.grid(row=i, column=1, padx=20, pady=8, sticky="e")
            self.failure_labels[label] = val_lbl
            
        # Logs Section
        log_frame = ctk.CTkFrame(self, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
        log_frame.grid(row=3, column=0, columnspan=2, sticky="nsew", padx=20, pady=(0, 20))
        self.rowconfigure(3, weight=1)
        
        ctk.CTkLabel(log_frame, text="ACTIVITY LOG", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"]).pack(pady=15, padx=20, anchor="w")
        
        self.log_box = ctk.CTkTextbox(log_frame, fg_color="#050508", text_color=COLORS["success"], font=FuturisticStyle.FONT_MONO)
        self.log_box.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        self.log_box.configure(state="disabled")
        
    def update_metric(self, metric, value_0_to_1):
        if metric in self.bars:
            self.bars[metric].set(value_0_to_1)

    def update_orchestration(self, metric, value):
        if metric in self.orchestration_labels:
            color = COLORS["success"] if str(value) in ["OK", "HEALTHY", "0"] else COLORS["accent"]
            self.orchestration_labels[metric].configure(text=str(value), text_color=color)

    def update_bdi(self, metric, value):
        if metric in self.bdi_labels:
            self.bdi_labels[metric].configure(text=str(value))

    def update_failure(self, metric, value):
        if metric in self.failure_labels:
            self.failure_labels[metric].configure(text=str(value))

    def log_event(self, text):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {text}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

# --- MAIN WINDOW ---

@trace_class
class JervisApp(ctk.CTk):
    def __init__(self, assistant, bus=None, assistant_actor=None, agent_manager=None, voice=None, bdi_brain=None, failure_learner=None, enhanced_comm=None):
        super().__init__()
        self.assistant = assistant
        self.bus = bus
        self.assistant_actor = assistant_actor
        self.agent_manager = agent_manager
        self.voice_io = voice
        self.bdi_brain = bdi_brain
        self.failure_learner = failure_learner
        self.enhanced_comm = enhanced_comm
        
        self.title("JERVIS : Cognitive OS")
        self.geometry("1200x800")
        self.configure(fg_color=COLORS["bg"])
        self.attributes("-alpha", 0.95) # Semi-transparent window
        ctk.set_appearance_mode("dark") # Default to dark mode
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Create Tabview
        self.tabview = ctk.CTkTabview(self, fg_color=COLORS["panel"], segmented_button_fg_color=COLORS["bg"], segmented_button_selected_color=COLORS["accent_dim"])
        self.tabview.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)
        
        self.tab_chat = self.tabview.add("Chat Interface")
        self.tab_core = self.tabview.add("Cognitive Core")
        self.tab_swarm = self.tabview.add("Agent Swarm")
        self.tab_hierarchy = self.tabview.add("Agent Hierarchy")
        self.tab_settings = self.tabview.add("Settings")

        self.typing_indicator = None
        
        self.setup_chat_tab()
        self.setup_core_tab()
        self.setup_swarm_tab()
        self.setup_hierarchy_tab()
        self.setup_settings_tab()
        
        self.history_file = Path(root_path) / "jarvis_ai" / "storage" / "gui_history.txt"
        self.command_history = self._load_history()
        self.history_index = len(self.command_history)
        self._response_buffer = ""
        self._current_response_label = None
        self._recording = False

        if self.bus and self.assistant_actor:
            self._greeting_ready = False
            self.bus.subscribe("greeting.ready", self._on_greeting_ready)
            self.bus.subscribe("assistant.response", self._on_assistant_response)
            self.bus.subscribe("assistant.response_completed", self._on_response_completed)
        
        # Start polling for BDI and failure stats
        self.after(3000, self._poll_bdi_stats)
        self.after(5000, self._poll_failure_stats)

    def _on_greeting_ready(self, event):
        self._greeting_ready = True

    def _on_assistant_response(self, event):
        chunk = event.data.get("chunk", "")
        self._response_buffer += chunk
        self.after(0, lambda: self._update_response_bubble(self._response_buffer.strip()))

    def _update_response_bubble(self, text):
        if self._current_response_label is None:
            self.add_bubble(text, "Jarvis")
            if self._bubble_windows:
                last_wid = self._bubble_windows[-1]
                last_item = self.chat_canvas.itemcget(last_wid, "window")
                self._current_response_label = last_item
        else:
            self._current_response_label.configure(text=text)

    def _on_response_completed(self, event):
        self._response_buffer = ""
        self._current_response_label = None
        self.after(0, lambda: self.hide_typing())
        self.after(0, lambda: self.monitor.log_event("Response delivered."))
        self.after(0, lambda: self.monitor.update_metric("CPU Load", 0.1))

    def _load_history(self):
        try:
            if self.history_file.exists():
                with open(self.history_file, "r", encoding="utf-8") as f:
                    return [line.strip() for line in f if line.strip()]
        except Exception:
            pass
        return []

    def _save_history(self):
        try:
            # Only save the last 100 commands to avoid unlimited growth
            history_to_save = self.command_history[-100:]
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.history_file, "w", encoding="utf-8") as f:
                for cmd in history_to_save:
                    f.write(f"{cmd}\n")
        except Exception:
            pass

    def setup_chat_tab(self):
        self.tab_chat.grid_columnconfigure(0, weight=1)
        self.tab_chat.grid_rowconfigure(0, weight=1)

        # Animated GIF background filling entire tab
        gif_path = Path(__file__).parent / "Create_a_full_HD_p_Jervis.gif"
        self.chat_canvas = tk.Canvas(self.tab_chat, bd=0, highlightthickness=0, bg="#0a0b10")
        self.chat_canvas.grid(row=0, column=0, sticky="nsew")
        self.chat_bg = AnimatedGIFCanvas(self.chat_canvas, str(gif_path))

        # Track bubble window IDs on the canvas
        self._bubble_windows = []
        self._typing_window = None
        self._current_y = 10

        # Mousewheel scroll
        def _on_mousewheel(event):
            self.chat_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.chat_canvas.bind("<MouseWheel>", _on_mousewheel)

        # Resize bubbles on canvas resize
        def _on_canvas_resize(event):
            if event.width > 10:
                for wid in self._bubble_windows:
                    self.chat_canvas.itemconfig(wid, width=event.width - 30)
        self.chat_canvas.bind("<Configure>", _on_canvas_resize)

        self.chat_canvas.configure(scrollregion=(0, 0, 0, 0))
        
        # Input Area
        self.input_frame = ctk.CTkFrame(self.tab_chat, fg_color="transparent")
        self.input_frame.grid(row=1, column=0, sticky="ew", pady=10)
        self.input_frame.columnconfigure(0, weight=1)
        
        self.entry = ctk.CTkEntry(
            self.input_frame,
            placeholder_text="Command Jervis...",
            font=FuturisticStyle.FONT_MAIN,
            fg_color=COLORS["bg"],
            text_color=COLORS["text"],
            border_color=COLORS["accent_dim"],
            height=50
        )
        self.entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.entry.bind("<Return>", self.send_message)
        self.entry.bind("<Up>", self.history_up)
        self.entry.bind("<Down>", self.history_down)
        self.entry.bind("<FocusIn>", lambda e: self.entry.configure(border_color=COLORS["accent"][1]))
        self.entry.bind("<FocusOut>", lambda e: self.entry.configure(border_color=COLORS["accent_dim"][1]))
        
        self.mic_btn = ctk.CTkButton(
            self.input_frame,
            text="🎙",
            command=self.toggle_voice_input,
            fg_color=COLORS["panel"],
            text_color=COLORS["accent"],
            font=FuturisticStyle.FONT_MAIN,
            width=50,
            height=50
        )
        self.mic_btn.grid(row=0, column=1, padx=(0, 10))
        apply_hover_effect(self.mic_btn, COLORS["accent_dim"][1], COLORS["panel"][1])

        self.send_btn = ctk.CTkButton(
            self.input_frame,
            text="EXECUTE",
            command=self.send_message,
            fg_color=COLORS["accent"],
            text_color=COLORS["bg"],
            font=FuturisticStyle.FONT_BOLD,
            width=120,
            height=50
        )
        self.send_btn.grid(row=0, column=2)
        apply_hover_effect(self.send_btn, COLORS["accent_dim"][1], COLORS["accent"][1])

        self._add_time_greeting()

    def toggle_voice_input(self):
        if getattr(self, '_recording', False):
            return
        self._recording = True

        if self.voice_io is None:
            from jarvis_ai.voice import VoiceIO, VoiceConfig
            self.add_bubble("Initializing speech recognition, please wait...", "System")
            self.voice_io = VoiceIO(VoiceConfig())
            if not self.voice_io.can_listen:
                self.add_bubble("Speech recognition unavailable (no microphone detected).", "System")
                self._recording = False
                return

        def record_thread():
            try:
                while not self.voice_io.can_listen:
                    time.sleep(0.5)

                self.after(0, lambda: self.mic_btn.configure(text="🔴", fg_color=COLORS["error"][1]))

                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

                def on_partial(partial_text):
                    self.after(0, lambda: self._update_entry_text(partial_text + "..."))

                text = loop.run_until_complete(self.voice_io.listen(timeout=10, phrase_time_limit=15, on_partial=on_partial))
                if text and text.strip():
                    self.after(0, lambda: self._handle_voice_input(text.strip()))
            except Exception as e:
                print(f"Voice error: {e}")
            finally:
                self._recording = False
                self.after(0, lambda: self.mic_btn.configure(text="🎙", fg_color=COLORS["panel"]))
                try:
                    loop.close()
                except:
                    pass

        threading.Thread(target=record_thread, daemon=True).start()

    def _handle_voice_input(self, text):
        self._update_entry_text(text)
        if self.voice_io and self.voice_io.can_speak:
            self.voice_io.speak("Working on it.")
        self.entry.delete(0, "end")
        self.send_message(text=text)

    def _update_entry_text(self, text):
        self.entry.delete(0, "end")
        self.entry.insert(0, text)

    def _add_time_greeting(self):
        hour = datetime.now().hour
        if 5 <= hour < 12:
            base = "Good morning"
        elif 12 <= hour < 14:
            base = "Good afternoon"
        elif 14 <= hour < 18:
            base = "Hello"
        elif 18 <= hour < 21:
            base = "Good evening"
        elif 21 <= hour < 23:
            base = "Evening"
        else:
            base = "Working late"

        health_info = ""
        try:
            cpu = psutil.cpu_percent(interval=0.3)
            mem = psutil.virtual_memory().percent
            boot = datetime.fromtimestamp(psutil.boot_time())
            uptime_h = int((datetime.now() - boot).total_seconds() // 3600)
            health_info = f"CPU at {cpu}%, memory at {mem}%, uptime {uptime_h}h. "
        except Exception:
            pass

        greeting = f"{base}, Boss. {health_info}I'm online and ready. How can I help?"
        self.add_bubble(greeting, "Jarvis")

        if self.voice_io:
            threading.Thread(target=self._voice_greet, args=(greeting,), daemon=True).start()

    def _voice_greet(self, text):
        for _ in range(40):
            if self.voice_io.can_speak:
                break
            time.sleep(0.5)
        if self.voice_io.can_speak:
            self.voice_io.speak(text)

    def setup_core_tab(self):
        self.tab_core.grid_columnconfigure(0, weight=1)
        self.tab_core.grid_rowconfigure(0, weight=1)
        self.monitor = DetailedSystemMonitor(self.tab_core)
        self.monitor.grid(row=0, column=0, sticky="nsew")

    def setup_swarm_tab(self):
        self.tab_swarm.grid_columnconfigure(0, weight=1)
        self.tab_swarm.grid_rowconfigure(1, weight=1)

        header = ctk.CTkLabel(self.tab_swarm, text="AGENT SWARM", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"])
        header.grid(row=0, column=0, pady=20, padx=20, sticky="w")

        main_frame = ctk.CTkFrame(self.tab_swarm, fg_color="transparent")
        main_frame.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        main_frame.grid_columnconfigure(0, weight=2)
        main_frame.grid_columnconfigure(1, weight=1)
        main_frame.grid_rowconfigure(0, weight=1)

        # Left: Agent cards
        agent_container = ctk.CTkScrollableFrame(main_frame, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
        agent_container.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        agent_container.grid_columnconfigure(0, weight=1)

        self.agent_cards = {}
        self.agent_status_labels = {}
        self.agent_task_labels = {}

        AGENT_INFO = [
            ("research_agent", "Research Agent", "Deep web research, fact-checking, multi-source analysis"),
            ("music_agent", "Music Agent", "Music playback, volume control, audio management"),
            ("youtube_agent", "YouTube Agent", "Video search, playback, channel discovery"),
            ("coding_agent", "Coding Agent", "Code writing, debugging, tool creation, DB queries"),
            ("system_agent", "System Agent", "System health, processes, files, environment"),
            ("email_agent", "Email Agent", "Email reading/sending, calendar management"),
            ("data_analyst", "Data Analyst", "Data analysis, statistics, visualizations, anomaly detection"),
            ("automation", "Automation Agent", "Workflow creation, scheduling, macros, retry policies"),
            ("documentation", "Documentation Agent", "Docstrings, README, API docs, style consistency"),
            ("security", "Security Agent", "Vulnerability scanning, CVE checks, compliance auditing"),
            ("testing", "Testing Agent", "Unit test generation, coverage analysis, edge case detection"),
            ("planner", "Planner Agent", "Roadmaps, sprint planning, MoSCoW prioritization"),
            ("learning", "Learning Agent", "Skill acquisition, knowledge extraction, practice sessions"),
        ]

        for name, display_name, desc in AGENT_INFO:
            card = ctk.CTkFrame(agent_container, fg_color=COLORS["bg"], corner_radius=10, border_width=1, border_color=COLORS["border"])
            card.grid(row=len(self.agent_cards), column=0, sticky="ew", pady=5, padx=5)
            card.grid_columnconfigure(1, weight=1)

            indicator = ctk.CTkLabel(card, text="●", font=("Segoe UI", 16), text_color=COLORS["text_dim"], width=20)
            indicator.grid(row=0, column=0, rowspan=2, padx=(10, 5))

            name_lbl = ctk.CTkLabel(card, text=display_name, font=FuturisticStyle.FONT_BOLD, text_color=COLORS["accent"], anchor="w")
            name_lbl.grid(row=0, column=1, sticky="w", pady=(8, 0))

            desc_lbl = ctk.CTkLabel(card, text=desc, font=("Segoe UI", 11), text_color=COLORS["text_dim"], anchor="w")
            desc_lbl.grid(row=1, column=1, sticky="w", pady=(0, 2))

            status_lbl = ctk.CTkLabel(card, text="idle", font=("Segoe UI", 10), text_color=COLORS["text_dim"])
            status_lbl.grid(row=0, column=2, padx=(10, 5), pady=(8, 0), sticky="e")

            task_lbl = ctk.CTkLabel(card, text="tasks: 0", font=("Segoe UI", 10), text_color=COLORS["text_dim"])
            task_lbl.grid(row=1, column=2, padx=(10, 5), pady=(0, 2), sticky="e")

            delegate_btn = ctk.CTkButton(
                card, text="▶ Delegate", width=80, height=24,
                font=("Segoe UI", 10),
                fg_color=COLORS["accent_dim"], text_color=COLORS["bg"],
                command=lambda n=name: self._quick_delegate(n),
            )
            delegate_btn.grid(row=0, column=3, rowspan=2, padx=(5, 10), pady=5)
            apply_hover_effect(delegate_btn, COLORS["accent"][1], COLORS["accent_dim"][1])

            self.agent_cards[name] = card
            self.agent_status_labels[name] = indicator
            self.agent_task_labels[name] = task_lbl

        # Right: Agent activity log + quick delegate
        right_frame = ctk.CTkFrame(main_frame, fg_color=COLORS["panel"], corner_radius=15, border_width=1, border_color=COLORS["border"])
        right_frame.grid(row=0, column=1, sticky="nsew")
        right_frame.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(right_frame, text="AGENT ACTIVITY", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"]).grid(row=0, column=0, pady=15, padx=15, sticky="w")

        self.agent_log = ctk.CTkTextbox(right_frame, fg_color="#050508", text_color=COLORS["success"], font=FuturisticStyle.FONT_MONO)
        self.agent_log.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        self.agent_log.configure(state="disabled")

        self.after(2000, self._poll_agent_status)

    def _quick_delegate(self, agent_name):
        if not self.agent_manager:
            self._agent_log_entry("System", "Agent Swarm is not initialized.")
            return
        dialog = ctk.CTkInputDialog(
            text=f"Enter task for {agent_name}:",
            title=f"Delegate to {agent_name}",
        )
        task = dialog.get_input()
        if task:
            self._agent_log_entry(f"{agent_name}", f"Delegating: {task[:80]}...")
            threading.Thread(target=self._run_delegate, args=(agent_name, task), daemon=True).start()

    def _run_delegate(self, agent_name, task):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(self.agent_manager.delegate(agent_name, task))
            self.after(0, lambda: self._agent_log_entry(f"{agent_name}", f"Result ({len(result)} chars)"))
            self.after(0, lambda: self.add_bubble(f"[{agent_name}]\n{result[:2000]}", "System"))
        except Exception as e:
            self.after(0, lambda: self._agent_log_entry(f"{agent_name}", f"Error: {e}"))
        finally:
            loop.run_until_complete(loop.shutdown_asyncgens())
            loop.close()

    def _agent_log_entry(self, source, message):
        self.agent_log.configure(state="normal")
        self.agent_log.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] [{source}] {message}\n")
        self.agent_log.see("end")
        self.agent_log.configure(state="disabled")

    def _poll_agent_status(self):
        if self.agent_manager:
            agents = self.agent_manager.list_agents()
            active_count = 0
            total_tasks = 0
            for a in agents:
                name = a["name"]
                count = a["task_count"]
                conv_len = a["conversation_length"]
                total_tasks += count
                if conv_len > 0:
                    active_count += 1
                if name in self.agent_task_labels:
                    self.agent_task_labels[name].configure(text=f"tasks: {count} | conv: {conv_len}")
                if name in self.agent_status_labels:
                    is_active = conv_len > 0
                    self.agent_status_labels[name].configure(
                        text_color=COLORS["success"] if is_active else COLORS["text_dim"],
                        text="●" if is_active else "○",
                    )
            # Update orchestration metrics
            if hasattr(self, 'monitor'):
                self.monitor.update_orchestration("Active Agents", f"{active_count}/{len(agents)}")
                self.monitor.update_orchestration("Pending Tasks", total_tasks)
        self.after(3000, self._poll_agent_status)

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

    def setup_settings_tab(self):
        self.tab_settings.grid_columnconfigure(0, weight=1)
        lbl = ctk.CTkLabel(self.tab_settings, text="System Configuration", font=FuturisticStyle.FONT_HEADER, text_color=COLORS["accent"])
        lbl.grid(row=0, column=0, pady=30)
        
        # Theme Toggle
        self.theme_switch_var = ctk.StringVar(value="dark")
        theme_switch = ctk.CTkSwitch(
            self.tab_settings, text="Dark Mode", 
            variable=self.theme_switch_var, onvalue="dark", offvalue="light", 
            command=self.toggle_theme, progress_color=COLORS["accent"]
        )
        theme_switch.grid(row=1, column=0, pady=10)
        
        # Agent Swarm Status
        swarm_frame = ctk.CTkFrame(self.tab_settings, fg_color=COLORS["panel"], corner_radius=10, border_width=1, border_color=COLORS["border"])
        swarm_frame.grid(row=2, column=0, pady=10, padx=40, sticky="ew")
        swarm_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(swarm_frame, text="Agent Swarm", font=FuturisticStyle.FONT_BOLD, text_color=COLORS["accent"]).grid(row=0, column=0, padx=20, pady=15, sticky="w")

        self.swarm_status_var = ctk.StringVar(value="Initializing...")
        self.swarm_status_label = ctk.CTkLabel(swarm_frame, textvariable=self.swarm_status_var, font=FuturisticStyle.FONT_MAIN, text_color=COLORS["text_dim"])
        self.swarm_status_label.grid(row=0, column=1, padx=20, pady=15, sticky="e")

        ctk.CTkSwitch(self.tab_settings, text="Voice Synthesis", progress_color=COLORS["accent"]).grid(row=3, column=0, pady=10)
        ctk.CTkSwitch(self.tab_settings, text="Auto-Execution Mode", progress_color=COLORS["accent"]).grid(row=4, column=0, pady=10)

        self.after(2000, self._update_swarm_settings_status)

    def _update_swarm_settings_status(self):
        if self.agent_manager:
            agents = self.agent_manager.list_agents()
            total_tasks = sum(a["task_count"] for a in agents)
            self.swarm_status_var.set(f"{len(agents)} agents · {total_tasks} tasks delegated")
        else:
            self.swarm_status_var.set("Not initialized")
        self.after(5000, self._update_swarm_settings_status)

    def toggle_theme(self):
        mode = self.theme_switch_var.get()
        ctk.set_appearance_mode(mode)

    def show_typing(self):
        if self.typing_indicator is None:
            bubble = TypingIndicator(self.chat_canvas)
            wid = self.chat_canvas.create_window(
                15, self._current_y, window=bubble, anchor="nw",
                width=self.chat_canvas.winfo_width() - 30
            )
            self._typing_window = wid
            self.typing_indicator = bubble
            self._current_y += bubble.winfo_reqheight() + 10
            self._scroll_to_bottom()

    def hide_typing(self):
        if self.typing_indicator:
            self.typing_indicator.stop()
            self.typing_indicator = None
            if self._typing_window:
                self.chat_canvas.delete(self._typing_window)
                self._typing_window = None
            self._current_y = 10
            self._rebuild_bubble_positions()

    def _rebuild_bubble_positions(self):
        y = 10
        canvas_w = self.chat_canvas.winfo_width() or 600
        for wid in self._bubble_windows:
            self.chat_canvas.itemconfig(wid, width=canvas_w - 30)
            self.chat_canvas.coords(wid, 15, y)
            item = self.chat_canvas.itemcget(wid, "window")
            if item and hasattr(item, 'winfo_reqheight'):
                y += item.winfo_reqheight() + 10
            else:
                y += 80
        self._current_y = y
        self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        self.chat_canvas.update_idletasks()
        canvas_h = self.chat_canvas.winfo_height()
        scroll_h = max(self._current_y + 20, canvas_h)
        self.chat_canvas.configure(scrollregion=(0, 0, 0, scroll_h))
        self.chat_canvas.yview_moveto(1.0)

    def add_bubble(self, text, sender="Jarvis"):
        self.hide_typing()
        bubble = ChatBubble(self.chat_canvas, text, sender)
        canvas_w = self.chat_canvas.winfo_width() or 600
        wid = self.chat_canvas.create_window(
            15, self._current_y, window=bubble, anchor="nw",
            width=canvas_w - 30
        )
        self._bubble_windows.append(wid)
        self.chat_canvas.update_idletasks()
        self.chat_canvas.after(60, lambda: self._update_bubble_height(wid))
        h = bubble.winfo_reqheight() or 80
        self._current_y += h + 10
        self._scroll_to_bottom()

    def _update_bubble_height(self, wid):
        item = self.chat_canvas.itemcget(wid, "window")
        if item and hasattr(item, 'winfo_reqheight'):
            h = item.winfo_reqheight()
            bbox = self.chat_canvas.bbox(wid)
            if bbox:
                self.chat_canvas.coords(wid, bbox[0], bbox[1])
            self._rebuild_bubble_positions()

    def history_up(self, event=None):
        if self.command_history and self.history_index > 0:
            self.history_index -= 1
            self.entry.delete(0, "end")
            self.entry.insert(0, self.command_history[self.history_index])

    def history_down(self, event=None):
        if self.command_history and self.history_index < len(self.command_history) - 1:
            self.history_index += 1
            self.entry.delete(0, "end")
            self.entry.insert(0, self.command_history[self.history_index])
        elif self.history_index == len(self.command_history) - 1:
            self.history_index += 1
            self.entry.delete(0, "end")

    def destroy_app(self):
        try:
            if hasattr(self.assistant, 'backend') and hasattr(self.assistant.backend, 'client'):
                import asyncio
                try:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    loop.run_until_complete(self.assistant.backend.client.close())
                    loop.close()
                except Exception:
                    pass
        except Exception:
            pass
        self.destroy()

    def send_message(self, event=None, text=None):
        if text is None:
            text = self.entry.get().strip()
        if not text: return

        # Handle exit/quit commands directly
        if text.lower() in ("exit", "quit", "shutdown", "goodbye", "bye", "close", "stop"):
            self.add_bubble(text, "User")
            self.add_bubble(f"Shutting down. Goodbye.", "Jarvis")
            self.after(500, self.destroy_app)
            return

        if not self.command_history or self.command_history[-1] != text:
            self.command_history.append(text)
            self._save_history()
        self.history_index = len(self.command_history)
        
        self.entry.delete(0, "end")
        self.add_bubble(text, "User")
        
        self.show_typing()
        self.monitor.update_metric("CPU Load", 0.8) # Simulate load
        
        if self.bus and self.assistant_actor:
            asyncio.run(self.bus.emit("user.message", "gui", {"text": text}))
        else:
            threading.Thread(target=self._process_response, args=(text,), daemon=True).start()

    def _process_response(self, text):
        self.monitor.log_event(f"Query: {text[:30]}...")
        
        def run_async():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                response = loop.run_until_complete(self.assistant.reply(text))
                self.after(0, lambda: self.add_bubble(response, "Jarvis"))
                self.after(0, lambda: self.monitor.log_event("Response delivered."))
            except Exception as e:
                import traceback
                err_msg = traceback.format_exc()
                print(err_msg)
                self.after(0, lambda: self.add_bubble(f"Cognitive Error: {str(e)}", "System"))
                self.after(0, lambda: self.monitor.log_event(f"CRITICAL: {str(e)}"))
            finally:
                loop.run_until_complete(loop.shutdown_asyncgens())
                loop.close()
                self.after(0, lambda: self.monitor.update_metric("CPU Load", 0.1))

        threading.Thread(target=run_async, daemon=True).start()

if __name__ == "__main__":
    import asyncio
    from pathlib import Path
    from jarvis_ai.config import load_settings
    from jarvis_ai.assistant import JarvisAssistant
    from jarvis_ai.memory import MemoryStore
    from jarvis_ai.tools import build_default_tools, ToolSpec
    from jarvis_ai.llm import LocalBackend, OpenAIBackend, create_local_backend
    from jarvis_ai.bus import EventBus
    from jarvis_ai.actors.assistant import AssistantActor
    from jarvis_ai.actors.life import LifeActor
    from jarvis_ai.actors.relationship import RelationshipActor
    from jarvis_ai.agents.manager import AgentManager

    settings = load_settings()
    memory = MemoryStore(settings.memory_path)
    memory.load()
    memory.add_fact(f"Jervis GUI started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", source="system")

    tools = build_default_tools(
        settings.notes_path,
        settings.allow_shell,
        memory=memory,
        allow_internet_learning=settings.allow_internet_learning,
        shell_mode=settings.shell_mode,
        allow_destructive_commands=settings.allow_destructive_commands,
        workspace_root=settings.workspace_root,
        internet_source_limit=settings.internet_source_limit,
    )
    plugins_dir = Path(__file__).parent / "plugins"
    tools.load_plugins(plugins_dir)

    # Email Integration
    email_client = None
    if settings.enable_email:
        from jarvis_ai.email_client import EmailClient, EmailConfig
        ec = EmailConfig(
            imap_server=settings.email_imap_server,
            imap_port=settings.email_imap_port,
            smtp_server=settings.email_smtp_server,
            smtp_port=settings.email_smtp_port,
            username=settings.email_username,
            password=settings.email_password,
        )
        mail = EmailClient(ec)
        if mail.available:
            email_client = mail

            async def get_emails(tool_args: dict) -> str:
                unread_only = tool_args.get("unread_only", False)
                limit = int(tool_args.get("limit", 10))
                emails = email_client.get_inbox(limit=limit, unread_only=unread_only)
                return email_client.format_email_list(emails)

            async def read_email(tool_args: dict) -> str:
                emails = email_client.get_inbox(limit=1, unread_only=False)
                if not emails:
                    return "No emails found."
                return email_client.format_email(emails[0])

            tools.register(ToolSpec(
                "get_emails", "List recent emails from inbox.",
                {"type": "object", "properties": {
                    "unread_only": {"type": "boolean", "default": False},
                    "limit": {"type": "integer", "default": 10},
                }}, get_emails,
            ))
            tools.register(ToolSpec(
                "read_email", "Read the most recent email.",
                {"type": "object", "properties": {}}, read_email,
            ))

    # Calendar Integration
    calendar_client = None
    if settings.enable_calendar:
        from jarvis_ai.jarvis_calendar import CalendarClient
        cal = CalendarClient(settings.calendar_creds_path, settings.calendar_token_path)
        if cal.available:
            calendar_client = cal

            async def get_calendar_events(tool_args: dict) -> str:
                scope = tool_args.get("scope", "today")
                if scope == "today":
                    events = calendar_client.get_today_events()
                elif scope == "tomorrow":
                    events = calendar_client.get_tomorrow_events()
                else:
                    events = calendar_client.get_upcoming_events(int(tool_args.get("max_results", 10)))
                return calendar_client.format_event_list(events)

            tools.register(ToolSpec(
                "get_calendar_events", "Get calendar events.",
                {"type": "object", "properties": {
                    "scope": {"type": "string", "default": "today"},
                }}, get_calendar_events,
            ))

    fallback_backend = create_local_backend(
        assistant_name=settings.assistant_name,
        owner_name=settings.owner_name,
        allow_internet_learning=settings.allow_internet_learning,
        power_mode=settings.power_mode,
        enable_local_llm=settings.enable_local_llm,
        backend=settings.local_llm_backend,
        model_path=settings.local_llm_path,
        model_name=settings.local_llm_model_name,
        max_tokens=settings.local_llm_max_tokens,
        temperature=settings.local_llm_temperature,
        n_ctx=settings.local_llm_n_ctx,
        n_threads=settings.local_llm_n_threads,
    )
    cloud_backend = None
    if settings.openai_api_key:
        cloud_backend = OpenAIBackend(api_key=settings.openai_api_key, model=settings.openai_model)

    primary_backend = cloud_backend if cloud_backend else fallback_backend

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

    bus = EventBus()

    assistant = JarvisAssistant(settings, memory, tools, primary_backend, fallback_backend, cloud_backend, bus)

    # Initialize Agent Swarm
    agent_manager = None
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
        assistant.agent_manager = agent_manager
        print(f"Agent Swarm: {len(agent_manager.agents)} specialist agents registered")

    # Initialize VoiceIO early so greeting can be spoken
    voice = None
    try:
        from jarvis_ai.voice import VoiceIO, VoiceConfig
        voice = VoiceIO(VoiceConfig())
        if not voice.can_listen and not voice.can_speak:
            print("Voice I/O unavailable (no audio devices found). Text-only mode.")
    except Exception as e:
        print(f"Voice I/O unavailable: {e}")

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
    app.mainloop()
