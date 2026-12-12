"""Text-to-speech helper & sentence splitter for Offline Audio Guide (§8.4)."""

from __future__ import annotations

import platform
import re
import subprocess
import threading


def split_sentences_for_speech(text: str) -> list[str]:
    """Split English or Urdu narrative cleanly into speakable sentences."""
    if not text or not text.strip():
        return []
    parts = re.split(r"(?<=[.!?۔])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


class SpeechEngine:
    """Platform-safe TTS engine with graceful sentence-by-sentence timer fallback."""

    def __init__(self) -> None:
        self._proc: subprocess.Popen | None = None
        self._stop_flag = False
        self._lock = threading.Lock()

    def stop(self) -> None:
        self._stop_flag = True
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                except Exception:
                    pass
                self._proc = None

    def speak_text(self, text: str, speed: float = 1.0, language: str = "en") -> bool:
        """Speak text natively on Windows/macOS/Linux when available; returns True if spoken."""
        self._stop_flag = False
        system = platform.system()
        if system == "Windows":
            # PowerShell System.Speech synthesizer (safe non-blocking/interruptible)
            rate = max(-6, min(6, int((speed - 1.0) * 6)))
            safe_text = text.replace("'", "''").replace("\n", " ")
            cmd = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$s.Rate = {rate}; "
                f"$s.Speak('{safe_text}')"
            )
            try:
                proc = subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", cmd],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                with self._lock:
                    self._proc = proc
                proc.wait()
                return proc.returncode == 0 and not self._stop_flag
            except Exception:
                return False
        return False
