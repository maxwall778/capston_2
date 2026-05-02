#librosa 분석 + STT + 필러워드

import librosa
import numpy as np
import tempfile
import os
import asyncio
from functools import partial
from openai import AsyncOpenAI

client = AsyncOpenAI()

def _analyze_audio_sync(file_path: str) -> dict:
    y, sr = librosa.load(file_path, sr=16000)
    #발화속도(기존)
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    #1.말의 빠르기 판정
    # 실제 발화 구간(무음 제외) 비율로 계산
    intervals = librosa.effects.split(y, top_db=30)  # 무음 제거
    speech_duration = sum(end - start for start, end in intervals) / sr
    total_duration = len(y) / sr
    speech_ratio = speech_duration / total_duration if total_duration > 0 else 0

    #2. 발화 속도 판정 (BPM 기준)
    tempo_val = float(tempo)
    if tempo_val < 60:
        speed_feedback = "발화속도가 너무 느립니다."
    elif tempo_val > 140:
        speed_feedback = "발화속도가 너무 빠릅니다."
    else:
        speed_feedback = "발화속도가 적절합니다."

    #3. 더듬음 감지
    # 무음 구간 개수로 추정 (잦은 끊김 = 더듬음)
    pause_count = len(intervals) - 1  # 발화 구간 사이 = 멈춤 횟수
    stutter_feedback = "더듬음이 많습니다." if pause_count > 10 else "발화가 비교적 유창합니다."
    #4. 억양 분석
    pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
    pitch_values = pitches[magnitudes > np.median(magnitudes)]
    pitch_std = float(np.std(pitch_values)) if len(pitch_values) > 0 else 0.0
    intonation_score = round(min(pitch_std / 10, 100), 2)
    #억양 판정
    if intonation_score < 15:
        intonation_feedback = "억양 변화가 거의 없어 단조롭게 들립니다."
    elif intonation_score > 70:
        intonation_feedback = "억양 변화가 과도합니다."
    else:
        intonation_feedback = "억양이 자연스럽습니다."


    #5. 자신감 분석
    rms = librosa.feature.rms(y=y)[0]
    confidence_score = round(min(float(np.mean(rms)) * 1000, 100), 2)
    
    #말 길이
    duration_sec = round(total_duration, 1)

    return {
        "tempo": round(tempo_val, 2),
        "speed_feedback": speed_feedback,
        "pause_count": pause_count,
        "stutter_feedback": stutter_feedback,
        "speech_ratio": round(speech_ratio, 2),      # 전체 중 실제 말한 비율
        "intonation_score": intonation_score,
        "intonation_feedback": intonation_feedback,
        "confidence_score": confidence_score,
        "duration_sec": duration_sec,
    }
# librosa는 동기 CPU-bound → executor 필수
async def analyze_audio(file_path: str) -> dict:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, partial(_analyze_audio_sync, file_path))

async def transcribe_audio(file_path: str) -> str:
    with open(file_path, "rb") as f:
        response = await client.audio.transcriptions.create(
            model="whisper-1", file=f, language="ko"
        )
    return response.text

def count_filler_words(text: str) -> int:
    fillers = ["음", "어", "그", "저", "뭐", "좀", "아"]
    return sum(text.count(w) for w in fillers)