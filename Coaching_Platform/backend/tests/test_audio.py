import asyncio
import sys
import os

# 프로젝트 루트 기준 import
sys.path.append(os.path.join(os.path.dirname(__file__), "../.."))

from backend.services.audio_service import (
    _analyze_audio_sync,
    analyze_audio,
    transcribe_audio,
    count_filler_words,
)

FILE = "test_voice.m4a"  # 테스트 음성 파일 경로 (프로젝트 루트 기준)


def print_audio_analysis(scores: dict):
    print("\n" + "="*50)
    print("📊 음성 분석 결과")
    print("="*50)
    print(f"⏱️  답변 길이       : {scores['duration_sec']}초")
    print(f"🗣️  발화 비율       : {scores['speech_ratio'] * 100:.0f}% (나머지는 침묵)")
    print()
    print(f"⚡ 발화속도 (BPM)  : {scores['tempo']}")
    print(f"   → 판정          : {scores['speed_feedback']}")
    print()
    print(f"😰 멈춤 횟수       : {scores['pause_count']}회")
    print(f"   → 판정          : {scores['stutter_feedback']}")
    print()
    print(f"🎵 억양 점수       : {scores['intonation_score']}/100")
    print(f"   → 판정          : {scores['intonation_feedback']}")
    print()
    print(f"💪 자신감 점수     : {scores['confidence_score']}/100")
    print("="*50)


def print_stt_result(stt_text: str, filler_count: int):
    print("\n" + "="*50)
    print("📝 STT 변환 결과")
    print("="*50)
    print(f"텍스트  : {stt_text}")
    print(f"필러워드: {filler_count}회 (음, 어, 그, 저, 뭐, 좀, 아)")
    print("="*50)


def judge_overall(scores: dict, filler_count: int):
    """종합 판정 출력"""
    issues = []

    if scores['tempo'] < 60:
        issues.append("❌ 발화속도가 너무 느립니다. 좀 더 빠르게 말하는 연습을 하세요.")
    elif scores['tempo'] > 140:
        issues.append("❌ 발화속도가 너무 빠릅니다. 천천히 또렷하게 말하는 연습을 하세요.")
    else:
        issues.append("✅ 발화속도가 적절합니다.")

    if scores['pause_count'] > 10:
        issues.append("❌ 멈춤이 잦습니다. 답변을 미리 구조화하는 연습이 필요합니다.")
    else:
        issues.append("✅ 발화가 비교적 유창합니다.")

    if scores['intonation_score'] < 15:
        issues.append("❌ 억양이 단조롭습니다. 중요한 단어에 강세를 주는 연습을 하세요.")
    elif scores['intonation_score'] > 70:
        issues.append("❌ 억양 변화가 과도합니다. 자연스러운 톤을 유지하세요.")
    else:
        issues.append("✅ 억양이 자연스럽습니다.")

    if scores['confidence_score'] < 20:
        issues.append("❌ 목소리가 너무 작습니다. 복식호흡으로 자신있게 말하는 연습을 하세요.")
    else:
        issues.append("✅ 목소리 크기가 적절합니다.")

    if filler_count > 5:
        issues.append(f"❌ 필러워드가 {filler_count}회로 많습니다. 의식적으로 줄이는 연습이 필요합니다.")
    else:
        issues.append(f"✅ 필러워드가 {filler_count}회로 양호합니다.")

    if scores['speech_ratio'] < 0.5:
        issues.append("❌ 침묵 구간이 너무 많습니다. 답변을 미리 준비하세요.")

    print("\n" + "="*50)
    print("🏁 종합 피드백")
    print("="*50)
    for issue in issues:
        print(f"  {issue}")
    print("="*50 + "\n")


async def main():
    print(f"\n🎙️  테스트 파일: {FILE}")

    # 1. librosa 음성 분석 (동기)
    print("\n⏳ 음성 분석 중...")
    scores = _analyze_audio_sync(FILE)
    print_audio_analysis(scores)

    # 2. Whisper STT (비동기)
    print("\n⏳ STT 변환 중 (Whisper API)...")
    stt_text = await transcribe_audio(FILE)
    filler_count = count_filler_words(stt_text)
    print_stt_result(stt_text, filler_count)

    # 3. 종합 판정
    judge_overall(scores, filler_count)


if __name__ == "__main__":
    asyncio.run(main())