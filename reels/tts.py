"""
내레이션 음성 합성.

기본 엔진은 무료 오픈 모델 Supertonic(한국어 지원, CPU에서 실행, 모델 라이선스 OpenRAIL-M).
라이선스 조건상 영상에 'AI 음성'임을 밝혀야 한다. 모델은 처음 한 번 Hugging Face에서 받는다.
REELS_TTS=elevenlabs 로 두면 아래 ElevenLabs를 쓴다.

[ElevenLabs]

키는 코드나 저장소에 두지 않는다. 이 클라우드 환경에서는 api.elevenlabs.io로 가는 요청에 프록시가
'xi-api-key' 헤더를 넣어 준다(환경의 Network secrets). 로컬에서 쓸 때는 ELEVENLABS_API_KEY 환경 변수.
같은 문장은 다시 돈을 내지 않도록 reels/voice_cache/에 저장해 둔다.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import requests

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128"
CACHE = Path(__file__).parent / "voice_cache"
# 기본: 차분한 남성 다큐 톤. ElevenLabs Voice Library에서 한국어 원어민 목소리를 골라 REELS_VOICE_ID로 바꿀 수 있음
DEFAULT_VOICE = "pNInz6obpgDQGcFmaJgB"
MODEL = "eleven_multilingual_v2"


SUPERTONIC_VOICE = "M1"   # M1~M5 남성, F1~F5 여성. REELS_VOICE 로 변경
_ST = None


def synth(text: str, **kw) -> Path:
    if os.environ.get("REELS_TTS", "supertonic") == "elevenlabs":
        return synth_elevenlabs(text, **kw)
    return synth_supertonic(text, **kw)


def synth_supertonic(text: str, voice: str | None = None, speed: float = 1.08, steps: int = 16) -> Path:
    global _ST
    voice = voice or os.environ.get("REELS_VOICE", SUPERTONIC_VOICE)
    key = hashlib.sha1(json.dumps([text, voice, "supertonic", speed, steps], ensure_ascii=False).encode()).hexdigest()[:16]
    CACHE.mkdir(exist_ok=True)
    out = CACHE / f"{key}.wav"
    if out.exists() and out.stat().st_size > 1000:
        return out
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    import soundfile as sf
    from supertonic import TTS
    if _ST is None:
        _ST = TTS()
    wav, _ = _ST.synthesize(text, voice_style=_ST.get_voice_style(voice), lang="ko",
                            total_steps=steps, speed=speed, silence_duration=0.15)
    sf.write(out, np.asarray(wav).squeeze(), _ST.sample_rate)
    return out


def synth_elevenlabs(text: str, voice: str | None = None, stability: float = 0.45, style: float = 0.35, **_) -> Path:
    voice = voice or os.environ.get("REELS_VOICE_ID", DEFAULT_VOICE)
    settings = {"stability": stability, "similarity_boost": 0.8, "style": style, "use_speaker_boost": True}
    key = hashlib.sha1(json.dumps([text, voice, MODEL, settings], ensure_ascii=False).encode()).hexdigest()[:16]
    CACHE.mkdir(exist_ok=True)
    out = CACHE / f"{key}.mp3"
    if out.exists() and out.stat().st_size > 1000:
        return out
    # 클라우드 환경: 프록시가 실제 키로 바꿔 넣음. 로컬: 환경 변수의 키 사용
    api_key = os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")
    r = requests.post(API.format(voice=voice), timeout=120,
                      headers={"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                      json={"text": text, "model_id": MODEL, "voice_settings": settings})
    if r.status_code != 200:
        raise RuntimeError(f"ElevenLabs 오류 {r.status_code}: {r.text[:300]}")
    out.write_bytes(r.content)
    return out


def load(path: Path, sr: int) -> np.ndarray:
    """mp3 → 모노 float32 (앞뒤 무음은 잘라 냄)."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-af",
                          "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                          "silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                          "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()
