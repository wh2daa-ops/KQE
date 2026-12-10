# 열일곱의 나에게 (To My Seventeen-Year-Old Self)

어린 시절 그린 어른과 지금의 나 사이의 간극을 다룬 1분 록 발라드. 가사·멜로디·편곡 모두 새로 쓴 창작곡.

- 조성 G장조 · 76 BPM · 4/4 · 약 1분 (인트로 2마디 → 벌스 8마디 → 코러스 8마디 → 아웃트로)
- 코드: 벌스 `G – D/F# – Em – C – G – D – C – D`, 코러스 `C – D – Bm – Em – C – D – Gsus – G`
- `out/demo.mp3`: 코드로 합성한 데모. 보컬 자리는 멜로디를 '아-'로 부르는 신스 (가사 발음 없음)
- 다시 만들기: `python songs/to_seventeen/make_demo.py`

## 가사

```
[Intro]

[Verse]
알람보다 먼저 깬 새벽 여섯 시
거울 속엔 낯익은 피곤한 얼굴
열일곱의 내가 그리던 그 사람은
이런 표정은 아니었을 텐데

[Chorus]
괜찮다고 말해줄래 그때의 나야
멀리 돌아왔지만 아직 걷고 있어
빛나진 않아도 꺼지진 않았어
오늘도 너의 꿈을 데리고 가

[Outro]
```

## Suno에 넣을 때

1. Create → **Custom** 모드
2. **Lyrics**: 위 가사 블록을 그대로 붙여넣기 (`[Intro]` 같은 태그 포함)
3. **Style of Music**:
   ```
   Korean rock ballad, emotional male vocal, nostalgic and bittersweet, soft piano intro, gentle verse, building drums, distorted guitar power chords and strings in chorus, 76 bpm, G major
   ```
4. **Title**: `열일곱의 나에게`
5. 두 곡이 생성되면 더 마음에 드는 쪽을 고르고, 1분이 넘으면 편집 기능으로 자르기

### 풀버전(약 3분)으로 늘리려면 아래를 코러스 뒤에 추가

```
[Verse 2]
퇴근길 버스 창에 비친 불빛들
하나둘 꺼져가는 꿈의 이름들
그래도 가끔은 가슴이 뛰는 건
네가 아직 내 안에 살아서겠지

[Bridge]
어른이 되면 다 알 줄 알았어
아무것도 무섭지 않을 줄 알았어
여전히 서툴고 여전히 겁나도
그래도 여기까지 왔잖아

[Final Chorus]
괜찮다고 말해줄래 그때의 나야
멀리 돌아왔지만 아직 걷고 있어
빛나진 않아도 꺼지진 않았어
오늘도 너의 꿈을 데리고 가

[Outro]
열일곱의 나에게
나는 잘 지내고 있어
```

## 참고

- 비슷한 분위기(어른이 된 나에 대한 회고, 록 발라드)만 참고했고, 기존 곡의 가사·멜로디는 쓰지 않았다.
- Suno로 만든 곡의 상업적 이용 권한은 Suno 요금제(유료 플랜)에 따라 다르니 업로드 전에 확인할 것.
