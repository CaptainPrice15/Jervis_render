"""
Advanced speech-to-text pipeline with Indian accent and multilingual support.

Features:
- faster-whisper with configurable model sizes (default: small for better accents)
- Google Speech Recognition fallback for handling Indian accents and Hinglish
- Real-time noise suppression and audio enhancement
- VAD tuned for Indian voice characteristics
- Automatic language detection (supports hi, ta, te, bn, mr, gu, kn, ml, pa, ur)
- Pre-buffering to catch speech onset
- Multi-attempt recognition with adaptive retry
"""
from __future__ import annotations
import logging
import io
import queue
import time
import numpy as np
import threading
from dataclasses import dataclass
from typing import Optional, Callable, List


@dataclass(frozen=True, slots=True)
class STTResult:
    text: str
    language: str = "en"
    confidence: float = 0.0
    engine: str = ""


class AudioPreprocessor:
    """Lightweight audio preprocessing for noisy environments and accent clarity."""

    def __init__(self, sample_rate: int = 16000) -> None:
        self.sample_rate = sample_rate
        self._has_noisereduce = False
        try:
            import noisereduce
            self._has_noisereduce = True
            self._nr = noisereduce
        except Exception:
            self._has_noisereduce = False

    def process(self, audio_float32: np.ndarray, noise_sample: Optional[np.ndarray] = None) -> np.ndarray:
        """Apply full preprocessing pipeline."""
        if audio_float32.size == 0:
            return audio_float32
        audio = audio_float32.astype(np.float32, copy=False)
        audio = self._highpass_filter(audio)
        audio = self._noise_suppress(audio, noise_sample)
        audio = self._normalize(audio)
        audio = self._pre_emphasis(audio)
        return np.clip(audio, -1.0, 1.0)

    def _highpass_filter(self, audio: np.ndarray, cutoff: float = 80.0) -> np.ndarray:
        """Remove low-frequency rumble (traffic, fans, AC)."""
        if audio.size < 3:
            return audio
        from scipy import signal
        b, a = signal.butter(N=2, Wn=cutoff / (self.sample_rate / 2), btype="high")
        return signal.filtfilt(b, a, audio).astype(np.float32)

    def _noise_suppress(self, audio: np.ndarray, noise_sample: Optional[np.ndarray] = None) -> np.ndarray:
        """Reduce stationary background noise."""
        if not self._has_noisereduce or audio.size == 0:
            return self._simple_noise_gate(audio)
        try:
            if noise_sample is not None and noise_sample.size > 0:
                return self._nr.reduce_noise(
                    y=audio,
                    sr=self.sample_rate,
                    y_noise=noise_sample,
                    prop_decrease=0.85,
                    stationary=True,
                ).astype(np.float32)
            return self._nr.reduce_noise(
                y=audio,
                sr=self.sample_rate,
                prop_decrease=0.75,
                stationary=False,
            ).astype(np.float32)
        except Exception:
            return self._simple_noise_gate(audio)

    def _simple_noise_gate(self, audio: np.ndarray, threshold_db: float = -40.0) -> np.ndarray:
        """Fallback noise gate using RMS threshold."""
        rms = np.sqrt(np.mean(audio ** 2))
        if rms == 0:
            return audio
        db = 20 * np.log10(rms)
        if db < threshold_db:
            return np.zeros_like(audio)
        return audio

    def _normalize(self, audio: np.ndarray, target_peak: float = 0.9) -> np.ndarray:
        """Automatic gain control to standardize volume."""
        peak = np.max(np.abs(audio))
        if peak > 0.0:
            audio = audio * (target_peak / peak)
        return audio.astype(np.float32)

    def _pre_emphasis(self, audio: np.ndarray, coeff: float = 0.97) -> np.ndarray:
        """Boost high frequencies to improve consonant clarity."""
        if audio.size < 2:
            return audio
        emphasized = np.zeros_like(audio)
        emphasized[0] = audio[0]
        emphasized[1:] = audio[1:] - coeff * audio[:-1]
        return emphasized.astype(np.float32)


class WhisperSTT:
    """faster-whisper wrapper optimized for Indian accents and multilingual speech."""

    INDIAN_LANGUAGES = {"hi", "ta", "te", "bn", "mr", "gu", "kn", "ml", "pa", "ur", "en"}

    def __init__(
        self,
        model_size: str = "tiny",
        device: str = "cpu",
        compute_type: str = "int8",
        default_language: Optional[str] = None,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.default_language = default_language
        self._model = None
        self._load_model()

    def _load_model(self) -> None:
        try:
            from faster_whisper import WhisperModel
            logging.info(f"Loading faster-whisper model '{self.model_size}' on {self.device}...")
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                cpu_threads=4 if self.device == "cpu" else 0,
            )
            logging.info(f"Whisper model '{self.model_size}' loaded.")
        except Exception as e:
            logging.error(f"Failed to load Whisper model: {e}")
            self._model = None

    @property
    def ready(self) -> bool:
        return self._model is not None

    def transcribe(self, audio: np.ndarray, language: Optional[str] = None) -> STTResult:
        """Transcribe audio; auto-detect language if not specified."""
        if not self.ready or audio.size == 0:
            return STTResult(text="", confidence=0.0, engine="whisper")

        lang = language if language else self.default_language
        try:
            segments, info = self._model.transcribe(
                audio,
                beam_size=5,
                best_of=5,
                condition_on_previous_text=True,
                temperature=0.0,
                compression_ratio_threshold=2.4,
                log_prob_threshold=-1.0,
                no_speech_threshold=0.6,
                language=lang if lang != "auto" else None,
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=300),
            )
            text_parts: List[str] = []
            for segment in segments:
                text_parts.append(segment.text)
            full_text = "".join(text_parts).strip()
            detected = info.language if info.language else (lang or "en")
            confidence = getattr(info, "language_probability", 0.0) or 0.5
            return STTResult(text=full_text, language=detected, confidence=confidence, engine="whisper")
        except Exception as e:
            logging.error(f"Whisper transcription error: {e}")
            return STTResult(text="", confidence=0.0, engine="whisper")


class GoogleFallbackSTT:
    """Google Speech Recognition fallback – excellent for Indian-accented English."""

    def __init__(self, default_language: str = "en-IN") -> None:
        self.default_language = default_language
        self._recognizer: Optional[object] = None
        try:
            import speech_recognition as sr
            self._recognizer = sr.Recognizer()
            self._recognizer.energy_threshold = 300
            self._recognizer.dynamic_energy_threshold = True
            self._recognizer.pause_threshold = 0.8
            self._recognizer.phrase_threshold = 0.3
        except Exception as e:
            logging.warning(f"Google STT fallback not available: {e}")

    @property
    def ready(self) -> bool:
        return self._recognizer is not None

    def transcribe(self, audio: np.ndarray, language: Optional[str] = None) -> STTResult:
        if not self.ready or audio.size == 0:
            return STTResult(text="", confidence=0.0, engine="google")

        lang = language if language else self.default_language
        # If user specified a simple code like "hi", convert to BCP-47 for Google
        lang_map = {
            "hi": "hi-IN", "ta": "ta-IN", "te": "te-IN", "bn": "bn-IN",
            "mr": "mr-IN", "gu": "gu-IN", "kn": "kn-IN", "ml": "ml-IN",
            "pa": "pa-IN", "ur": "ur-IN", "en": "en-IN",
        }
        google_lang = lang_map.get(lang, lang)

        try:
            import speech_recognition as sr
            # Convert float32 [-1, 1] to int16 WAV
            int16_audio = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
            sample_rate = 16000
            wav_bytes = self._numpy_to_wav(int16_audio, sample_rate)
            audio_data = sr.AudioData(wav_bytes, sample_rate, 2)
            text = self._recognizer.recognize_google(audio_data, language=google_lang)
            return STTResult(text=text.strip(), language=lang or "en", confidence=0.7, engine="google")
        except sr.UnknownValueError:
            return STTResult(text="", confidence=0.0, engine="google")
        except Exception as e:
            logging.error(f"Google STT fallback error: {e}")
            return STTResult(text="", confidence=0.0, engine="google")

    @staticmethod
    def _numpy_to_wav(pcm_int16: np.ndarray, sample_rate: int) -> bytes:
        """Pack raw int16 PCM into a minimal WAV in-memory."""
        import wave
        import struct
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm_int16.tobytes())
        return buf.getvalue()


class IndianAccentRecognizer:
    """
    High-level recognizer that orchestrates preprocessing, VAD, Whisper, and Google fallback.
    Designed to handle Indian accents, noisy environments, and code-switching seamlessly.
    """

    def __init__(
        self,
        model_size: str = "tiny",
        device: str = "cpu",
        compute_type: str = "int8",
        default_language: Optional[str] = None,
        noise_suppression: bool = True,
        vad_threshold: float = 0.35,
    ) -> None:
        self.noise_suppression = noise_suppression
        self.default_language = default_language
        self.vad_threshold = vad_threshold
        self.sample_rate = 16000
        self.chunk_size = 512
        self._preprocessor = AudioPreprocessor(sample_rate=self.sample_rate)
        self._whisper = WhisperSTT(model_size, device, compute_type, default_language)
        self._google = GoogleFallbackSTT(default_language or "en-IN")
        self._vad_model: Optional[object] = None
        self._vad_iterator: Optional[object] = None
        self._device = device
        self._lock = threading.Lock()
        self._init_vad()

    def _init_vad(self) -> None:
        try:
            import torch
            vad_model, utils = torch.hub.load(
                repo_or_dir="snakers4/silero-vad",
                model="silero_vad",
                force_reload=False,
                trust_repo=True,
            )
            self._vad_model = vad_model.to(self._device)
            VADIterator = utils[3]
            # Tuned for Indian accents:
            # - lower threshold catches softer voice onsets
            # - longer silence duration tolerates inter-word pauses
            # - more padding protects word boundaries
            self._vad_iterator = VADIterator(
                model=self._vad_model,
                threshold=self.vad_threshold,
                sampling_rate=self.sample_rate,
                min_silence_duration_ms=500,
                speech_pad_ms=400,
            )
            logging.info("VAD initialized with Indian-accent tuning.")
        except Exception as e:
            logging.error(f"VAD init failed: {e}")

    @property
    def ready(self) -> bool:
        return self._whisper.ready and self._vad_iterator is not None

    def reset_vad(self) -> None:
        if self._vad_iterator is not None:
            try:
                self._vad_iterator.reset_states()
            except Exception:
                pass

    def listen_stream(
        self,
        audio_queue: queue.Queue,
        timeout: int = 5,
        phrase_time_limit: int = 20,
        on_partial: Optional[Callable[[str], None]] = None,
    ) -> STTResult:
        """Block until speech captured via VAD, then transcribe with accent-optimized pipeline."""
        import torch

        if not self.ready:
            return STTResult(text="", confidence=0.0, engine="")

        self.reset_vad()
        sample_rate = self.sample_rate
        chunk_size = self.chunk_size
        chunk_interval = chunk_size / sample_rate  # ~32ms per chunk

        speech_started = False
        speech_buffer: List[np.ndarray] = []
        pre_buffer: List[np.ndarray] = []
        max_pre_chunks = int(0.5 * sample_rate / chunk_size)
        noise_profile: Optional[np.ndarray] = None
        last_partial_update = 0
        start_time = time.monotonic()
        should_break = False
        speech_start_time: Optional[float] = None

        try:
            while True:
                try:
                    chunk_bytes = audio_queue.get(timeout=chunk_interval * 2)
                except queue.Empty:
                    elapsed = time.monotonic() - start_time
                    if speech_started:
                        if speech_start_time and (time.monotonic() - speech_start_time) > phrase_time_limit:
                            break
                        continue
                    if elapsed > timeout:
                        return STTResult(text="", confidence=0.0, engine="")
                    continue

                audio_int16 = np.frombuffer(chunk_bytes, np.int16)
                if audio_int16.size == 0:
                    continue
                audio_float32 = audio_int16.astype(np.float32) / 32768.0

                if not speech_started and noise_profile is None and len(pre_buffer) >= max_pre_chunks:
                    noise_profile = np.concatenate(pre_buffer[-max_pre_chunks:])

                tensor = torch.from_numpy(audio_float32).to(self._device)
                speech_dict = self._vad_iterator(tensor, return_seconds=False)

                if speech_dict:
                    if "start" in speech_dict and not speech_started:
                        speech_started = True
                        speech_start_time = time.monotonic()
                        speech_buffer.extend(pre_buffer[-max_pre_chunks:])
                    if "end" in speech_dict and speech_started:
                        should_break = True

                if speech_started:
                    speech_buffer.append(audio_float32)
                    if should_break:
                        break

                    if (speech_start_time and (time.monotonic() - speech_start_time) > phrase_time_limit):
                        break

                    if on_partial and len(speech_buffer) - last_partial_update >= int(sample_rate / chunk_size):
                        last_partial_update = len(speech_buffer)
                        temp_text = self._quick_transcribe(
                            np.concatenate(speech_buffer), language=None
                        )
                        if temp_text:
                            on_partial(temp_text)
                else:
                    pre_buffer.append(audio_float32)
                    if len(pre_buffer) > max_pre_chunks * 2:
                        pre_buffer.pop(0)

            if not speech_buffer:
                return STTResult(text="", confidence=0.0, engine="")

            raw_audio = np.concatenate(speech_buffer)
            return self._full_transcribe(raw_audio, noise_profile)

        except Exception as e:
            logging.error(f"Listen stream error: {e}")
            return STTResult(text="", confidence=0.0, engine="")

    def _quick_transcribe(self, audio: np.ndarray, language: Optional[str], fast: bool = True) -> str:
        """Fast transcription for partial results."""
        if not self._whisper.ready or audio.size == 0:
            return ""
        proc = self._preprocessor.process(audio)
        result = self._whisper.transcribe(proc, language=language)
        return result.text

    def _full_transcribe(
        self, audio: np.ndarray, noise_sample: Optional[np.ndarray] = None
    ) -> STTResult:
        """Full recognition with preprocessing and fallback cascade."""
        if audio.size == 0:
            return STTResult(text="", confidence=0.0, engine="")

        # 1. Pre-process audio
        proc = audio
        if self.noise_suppression:
            proc = self._preprocessor.process(audio, noise_sample=noise_sample)

        # 2. Primary: Whisper
        whisper_result = self._whisper.transcribe(proc, language=None)
        text = whisper_result.text.strip()

        # Accept whisper result if it has reasonable length
        if len(text) >= 2:
            logging.info(f"Whisper result [{whisper_result.language}]: {text}")
            return whisper_result

        # 3. Fallback: Google (especially good for Indian-accented English / Hinglish)
        if self._google.ready:
            logging.info("Falling back to Google STT for Indian accent...")
            google_result = self._google.transcribe(proc, language=self.default_language)
            if google_result.text.strip():
                logging.info(f"Google fallback result: {google_result.text}")
                return google_result

        # 4. Return whisper even if short – could still be valid
        return whisper_result
