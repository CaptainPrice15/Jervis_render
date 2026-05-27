from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
import os
import subprocess
import sys
import tempfile
import threading
import queue
from dataclasses import dataclass
from typing import Optional, Callable


@dataclass(slots=True)
@trace_class
class VoiceConfig:
    rate: int = 180
    voice_id: str = ""
    tts_engine: str = "piper"
    # New fields for upgraded STT
    whisper_model: str = "tiny"  # Use tiny by default to save ~2GB RAM (was 'small')
    language: str = "auto"
    noise_suppression: bool = True
    vad_threshold: float = 0.35


@trace_class
class VoiceIO:
    def __init__(self, config: VoiceConfig) -> None:
        self.config = config
        self._stt_ready = False
        self._stt_initializing = False
        self._recognizer: Optional[object] = None
        self._device = "cpu"
        self._is_speaking = False

        self._speech_queue: queue.Queue[Optional[str]] = queue.Queue()
        self._stop_event = threading.Event()
        self._voice_thread: Optional[threading.Thread] = None

        # Quick check if any audio devices exist at all
        self._has_audio = self._check_audio_devices()

        if self._has_audio:
            self._init_tts()
            # STT is now lazy — initialized on first listen() call to save ~2GB at boot
        else:
            logging.info("No audio devices found; voice I/O disabled.")

    def _check_audio_devices(self) -> bool:
        try:
            import sounddevice as sd
            devices = sd.query_devices()
            has_input = any(d['max_input_channels'] > 0 for d in devices)
            has_output = any(d['max_output_channels'] > 0 for d in devices)
            return has_input or has_output
        except Exception:
            return False

    def _init_tts(self) -> None:
        self._piper_model_path = os.path.join(os.path.dirname(__file__), "models", "en_US-lessac-medium.onnx")
        self._piper_config_path = self._piper_model_path + ".json"

        if not os.path.exists(self._piper_model_path):
            logging.info("Downloading Piper TTS model for offline neural voice...")
            os.makedirs(os.path.dirname(self._piper_model_path), exist_ok=True)
            try:
                import requests
                model_url = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx"
                conf_url = model_url + ".json"

                model_response = requests.get(model_url)
                conf_response = requests.get(conf_url)

                if model_response.status_code == 200 and conf_response.status_code == 200:
                    with open(self._piper_model_path, "wb") as f:
                        f.write(model_response.content)
                    with open(self._piper_config_path, "wb") as f:
                        f.write(conf_response.content)
                else:
                    logging.warning(f"Failed to download Piper TTS model: Status {model_response.status_code}")
                    return
            except Exception as e:
                logging.warning(f"Failed to download Piper TTS model: {e}")
                return

        self._voice_thread = threading.Thread(target=self._piper_worker, daemon=True)
        self._voice_thread.start()
        logging.info("Piper TTS initialized for offline zero-latency streaming.")

    def _init_stt(self) -> None:
        try:
            import torch
            from jarvis_ai.voice_recognition import IndianAccentRecognizer

            logging.info("Initializing seamless STT with Indian accent support...")
            self._device = "cuda" if torch.cuda.is_available() else "cpu"
            compute_type = "float16" if self._device == "cuda" else "int8"

            lang = self.config.language if self.config.language not in ("", "auto") else None
            self._recognizer = IndianAccentRecognizer(
                model_size=self.config.whisper_model,
                device=self._device,
                compute_type=compute_type,
                default_language=lang,
                noise_suppression=self.config.noise_suppression,
                vad_threshold=self.config.vad_threshold,
            )
            self._stt_ready = self._recognizer.ready
            if self._stt_ready:
                logging.info(f"STT pipeline ready (Device: {self._device}, Model: {self.config.whisper_model}).")
            else:
                logging.warning("STT recognizer initialized but reported not ready.")
        except Exception as e:
            logging.warning(f"STT Init failed: {e}")
            self._stt_ready = False
            self._recognizer = None

    @property
    def can_listen(self) -> bool:
        # Return True if audio devices exist — STT will be lazily initialized on first listen()
        return self._has_audio

    def _ensure_stt(self) -> bool:
        """Lazily initialize STT on first use. Returns True if STT is ready."""
        if self._stt_ready and self._recognizer is not None:
            return True
        if self._stt_initializing:
            # Wait for background init to finish (max 30s)
            import time
            for _ in range(300):
                if self._stt_ready:
                    return True
                time.sleep(0.1)
            return False
        # Start STT init in background and wait
        self._stt_initializing = True
        self._init_stt()
        self._stt_initializing = False
        return self._stt_ready and self._recognizer is not None

    @property
    def can_speak(self) -> bool:
        return self._has_audio and self._voice_thread is not None and self._voice_thread.is_alive()

    def _piper_worker(self) -> None:
        try:
            from piper.voice import PiperVoice
            import sounddevice as sd
            import numpy as np
            voice = PiperVoice.load(self._piper_model_path)
            sample_rate = getattr(voice.config, 'sample_rate', 22050) if hasattr(voice, 'config') else 22050

            # Verify output devices exist before entering loop
            try:
                sd.check_output_settings(device=None)
            except Exception as e:
                logging.warning(f"No audio output device available, TTS disabled: {e}")
                return

            while not self._stop_event.is_set():
                try:
                    text = self._speech_queue.get(timeout=0.1)
                    if text is None:
                        break

                    self._is_speaking = True
                    try:
                        stream = sd.OutputStream(samplerate=sample_rate, channels=1, dtype='int16')
                    except Exception as e:
                        logging.warning(f"Cannot open audio output stream, skipping TTS: {e}")
                        self._is_speaking = False
                        self._speech_queue.task_done()
                        continue
                    stream.start()

                    for chunk in voice.synthesize(text):
                        if not self._is_speaking:
                            break
                        if chunk.audio_int16_array is not None:
                            stream.write(chunk.audio_int16_array)

                    stream.stop()
                    stream.close()
                    self._is_speaking = False
                    self._speech_queue.task_done()
                except queue.Empty:
                    continue
                except Exception as e:
                    logging.warning(f"Piper error: {e}")
                    self._is_speaking = False
        except Exception as e:
            logging.warning(f"Piper worker unavailable: {e}")

    def speak(self, text: str) -> None:
        if not self.can_speak or not text.strip():
            return
        self._speech_queue.put(text)

    def interrupt(self) -> None:
        self._is_speaking = False
        while not self._speech_queue.empty():
            try:
                self._speech_queue.get_nowait()
                self._speech_queue.task_done()
            except queue.Empty:
                break

    def stop_speaking(self) -> None:
        self.interrupt()

    async def listen(self, timeout: int = 5, phrase_time_limit: int = 20, on_partial: Optional[Callable[[str], None]] = None) -> str:
        if not self._has_audio:
            return ""

        # Lazy-load STT (torch + whisper) on first listen call
        if not self._stt_ready:
            logging.info("Lazy-loading STT for first voice input...")
            ready = await asyncio.to_thread(self._ensure_stt)
            if not ready:
                logging.warning("STT initialization failed; cannot listen.")
                return ""

        import sounddevice as sd
        import numpy as np

        # Check input device availability before opening stream
        try:
            sd.check_input_settings(device=None)
        except Exception as e:
            logging.warning(f"No audio input device available, cannot listen: {e}")
            return ""

        sample_rate = 16000
        chunk_size = 512

        audio_queue: queue.Queue = queue.Queue()

        def audio_callback(indata, frames, time_info, status):
            if status:
                pass
            audio_queue.put(bytes(indata))

        try:
            with sd.RawInputStream(samplerate=sample_rate, blocksize=chunk_size, dtype='int16', channels=1, callback=audio_callback):
                barge_in_triggered = False

                def _partial_wrapper(text: str) -> None:
                    nonlocal barge_in_triggered
                    if not barge_in_triggered:
                        self.interrupt()  # Barge-in: stop TTS on speech detection
                        barge_in_triggered = True
                    if on_partial:
                        on_partial(text)

                # Run the blocking recognizer in a thread, passing the queue
                result = await asyncio.to_thread(
                    self._recognizer.listen_stream,
                    audio_queue=audio_queue,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit,
                    on_partial=_partial_wrapper,
                )
                return result.text.strip()
        except Exception as e:
            logging.warning(f"Listen error: {e}")
            return ""

    def shutdown(self) -> None:
        self._stop_event.set()
        if self._voice_thread:
            self._speech_queue.put(None)
            self._voice_thread.join(timeout=1.0)


_shared_voice_instance: Optional[VoiceIO] = None
_shared_voice_lock = threading.Lock()

def get_voice_instance(config: Optional[VoiceConfig] = None) -> Optional[VoiceIO]:
    """
    Get or initialize the shared VoiceIO instance.
    This prevents double VAD/Whisper/Piper initialization and echoing.
    """
    global _shared_voice_instance
    with _shared_voice_lock:
        if _shared_voice_instance is None and config is not None:
            _shared_voice_instance = VoiceIO(config)
        return _shared_voice_instance

