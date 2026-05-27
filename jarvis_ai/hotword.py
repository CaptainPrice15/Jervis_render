from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
import threading
from typing import Callable, Optional
import numpy as np


@trace_class
class HotwordDetector:
    def __init__(self, wake_words: list[str] | None = None, porcupine_key: str = ""):
        self._wake_words = wake_words or ["hey jarvis"]
        self._porcupine_key = porcupine_key
        self._porcupine = None
        self._oww_model = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._on_detected: Optional[Callable[[], None]] = None
        self._engine = self._detect_engine()

    def _detect_engine(self) -> str:
        if self._porcupine_key:
            try:
                import pvporcupine
                self._porcupine = pvporcupine.create(
                    access_key=self._porcupine_key,
                    keywords=self._wake_words,
                )
                return "porcupine"
            except ImportError:
                logging.warning("pvporcupine not installed, falling back to openwakeword")
            except Exception as e:
                logging.warning(f"Porcupine init failed: {e}, falling back to openwakeword")

        try:
            from openwakeword.model import Model
            models = ["hey_jarvis"]
            self._oww_model = Model(wakeword_models=models, inference_framework="onnx")
            return "openwakeword"
        except ImportError:
            logging.warning("openwakeword not installed.")
            return "none"
        except Exception as e:
            logging.error(f"openwakeword init failed: {e}")
            return "none"

    @property
    def supported(self) -> bool:
        return self._engine != "none"

    def set_callback(self, callback: Callable[[], None]) -> None:
        self._on_detected = callback

    def start(self) -> None:
        if self._running or not self.supported:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._porcupine:
            self._porcupine.delete()
            self._porcupine = None

    def _run(self) -> None:
        if self._engine == "porcupine":
            self._run_porcupine()
        elif self._engine == "openwakeword":
            self._run_openwakeword()

    def _run_porcupine(self) -> None:
        import struct
        try:
            import sounddevice as sd
            def audio_callback(indata, frames, time, status):
                if status:
                    logging.warning(status)
                if not self._running:
                    raise sd.CallbackStop
                pcm = struct.unpack_from("h" * frames, indata)
                keyword_index = self._porcupine.process(pcm)
                if keyword_index >= 0:
                    if self._on_detected:
                        self._on_detected()

            with sd.RawInputStream(
                samplerate=self._porcupine.sample_rate,
                blocksize=self._porcupine.frame_length,
                dtype='int16',
                channels=1,
                callback=audio_callback
            ):
                while self._running:
                    sd.sleep(100)
        except Exception as e:
            logging.warning(f"Porcupine stream error: {e}")

    def _run_openwakeword(self) -> None:
        try:
            import sounddevice as sd
            import numpy as np
            
            def audio_callback(indata, frames, time, status):
                if status:
                    logging.warning(status)
                if not self._running:
                    raise sd.CallbackStop
                    
                audio_data = np.frombuffer(indata, dtype=np.int16)
                
                prediction = self._oww_model.predict(audio_data)
                
                for mdl, score in prediction.items():
                    if score > 0.5:
                        if self._on_detected:
                            self._on_detected()
                        self._oww_model.reset()

            with sd.RawInputStream(
                samplerate=16000,
                blocksize=1280,
                dtype='int16',
                channels=1,
                callback=audio_callback
            ):
                while self._running:
                    sd.sleep(100)
        except Exception as e:
            logging.error(f"Openwakeword stream error: {e}")
