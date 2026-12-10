# Reels — 대사 없는 물리 시뮬레이션 숏폼 자동 생성·업로드

말이나 자막 없이 전 세계 누구나 볼 수 있는 "끝까지 보게 되는" 시뮬레이션 영상을
매일 1편 만들어 인스타그램 릴스에 올린다. 영상·소리를 전부 코드로 생성하므로 저작권 문제가 없다.

| 장면 | 내용 | 끝까지 보게 만드는 장치 |
|---|---|---|
| `ring_escape` | 회전하는 고리 12~16겹에 갇힌 공이 틈으로 탈출 | 남은 고리 카운트, 깨질 때마다 화음, 마지막 ESCAPED! |
| `color_battle` | 4색 공이 상대 땅을 자기 색으로 칠하는 대결 | "어느 색이 이길까?" 댓글 유도, 점유율 바, 마지막 5초 카운트다운 |
| `growing_ball` | 튈 때마다 커지는 공이 원을 꽉 채우면 터짐 | 점점 올라가는 음, 채움 %, 마지막 POP! |
| `ball_multiply` | 회전하는 틈으로 공 1개가 빠져나갈 때마다 2개가 새로 생김 | 기하급수로 늘어나는 공 수, 목표 도달 시 원이 터짐 |
| `marble_race` | 8색 구슬이 핀·경사로·회전 막대·병목 코스를 내려가는 경주 | 실시간 순위표, 카메라가 선두 추적, "누가 1등?" 댓글 유도 |
| `pendulum_wave` | 길이가 다른 진자들이 물결·혼돈을 거쳐 마지막에 다시 정렬 | 진자마다 고유음, 마지막 정렬 순간 화음, 반복 재생에 적합 |
| `string_web` | 원 안에서 튈 때마다 벽에서 공까지 줄이 하나씩 묶이고, 14초 뒤 열리는 회전 출구로 탈출 | 줄 개수 카운트·출구 카운트다운, 탈출 순간 줄이 한꺼번에 끊어짐 |
| `butterfly` | 0.0000001°씩만 다른 이중 진자 1,000개가 한 줄로 움직이다 혼돈으로 흩어지고, 되감기로 다시 하나가 됨 | 실시간 '최대 각도 차이' 숫자, 화음→소리 구름→역재생으로 소리도 혼돈을 따라감 |

- 날짜마다 장면이 순환하고, 시드도 날짜로 바뀌어 매일 다른 영상이 나온다.
- 시뮬레이션을 먼저 돌려 **재미있는 결과만 채택**한다
  (예: 탈출이 20~50초 사이에 일어남, 대결은 선두가 6번 이상 바뀌고 1·2위 차이 5% 미만).
- 소리: 충돌마다 펜타토닉 음(어떤 순서로 울려도 화음이 맞음) + 잔잔한 패드.

## 영상 품질
- 1080x1920, **60fps**, 모든 장면 **30초 이내** (조건을 만족하는 시드만 채택)
- 2배 슈퍼샘플링 안티앨리어싱, 블룸(글로우), 입체 셰이딩 공, 잔상 꼬리
- 큰 사건(고리 파괴·팡·승리) 때 화면 흔들림 + 섬광, 첫 화면 훅 문구 팝인 애니메이션
- 소리: 공 위치에 따른 스테레오 패닝 + 잔향(리버브)

## 음악과 연출 (조회수 잘 나오는 쇼츠 공식)
- **공이 튈 때마다 유명 클래식 멜로디의 다음 음이 나옴**: 엘리제를 위하여, 터키 행진곡, 환희의 송가,
  산왕의 궁전에서, 반짝반짝 작은 별, 캐논 (모두 저작권 만료곡, 연주도 코드로 합성) — 이틀마다 곡이 바뀜
- **EDM 배경 비트(128BPM)**: 클라이맥스(탈출·팡·승리) 2마디 전부터 스네어 롤 + 라이저로 빌드업,
  반 박 정적 뒤 **클라이맥스 순간에 정확히 드롭**이 터지도록 박자를 맞춤
- 킥마다 화면 줌 펀치, 빌드업 중 붉은 심장박동 테두리, 드롭 순간 섬광·흔들림·컨페티
- 팝업 문구: `PERFECT!` `LAST ONE!`(링 탈출), `+2`(공 증식), `HALF WAY!`(커지는 공),
  `NEW LEADER!` `PHOTO FINISH!`(구슬 경주), `RED LEADS!`(색깔 대결), `PERFECT SYNC!`(진자)
- 옵션: `--melody "Für Elise"` 곡 지정, `--no-music` 배경 비트 끄기

> 인스타그램 앱의 인기 음원(트렌딩 오디오)은 API 업로드로는 붙일 수 없다. 영상에 직접 들어간 음악만 사용된다.

## 로컬 실행
```bash
sudo apt-get install -y ffmpeg fonts-noto-cjk   # macOS: brew install ffmpeg
pip install -r reels/requirements.txt
python -m reels.main --no-upload                       # 오늘 차례 장면
python -m reels.main --scene color_battle --no-upload  # 장면 지정
```
결과: `output/YYYYMMDD_<장면>_<시드>.mp4` + 캡션 `.txt` (영상 1편 렌더링 약 2~3분)

## 자동 업로드 설정 (GitHub Actions)
1. 인스타그램 계정을 **프로페셔널(비즈니스/크리에이터)** 로 전환
2. Meta 개발자 앱에서 `instagram_content_publish` 권한의 **장기 액세스 토큰** 발급, IG 사용자 ID 확인
3. 저장소 Settings → Secrets and variables → Actions
   - Secrets: `IG_USER_ID`, `IG_ACCESS_TOKEN`
   - (Instagram 로그인 방식 토큰이면) Variables: `IG_GRAPH_HOST=graph.instagram.com`
4. `.github/workflows/reels.yml` 이 매일 12:47 UTC(한국 21:47)에 생성+업로드
   - Actions 탭에서 수동 실행하면 기본은 업로드 없이 영상만 생성 (Artifacts에서 다운로드)

장기 토큰은 60일마다 갱신해야 한다.

## 새 장면 추가
`reels/scenes/`에 `name`, `hook`, `caption`, `hashtags`, `simulate() -> bool`, `frames()`, `audio`, `n_frames`를
가진 클래스를 만들고 `main.py`의 `SCENES`/`ROTATION`에 등록하면 된다.

## 유튜브 쇼츠 자동 업로드 설정
1. Google Cloud Console에서 프로젝트 생성 → **YouTube Data API v3** 사용 설정
2. OAuth 동의 화면: 외부(External), 본인 계정을 테스트 사용자로 추가.
   장기 자동화라면 **게시 상태를 '프로덕션'으로** 바꿀 것 (테스트 상태의 리프레시 토큰은 7일 후 만료)
3. 사용자 인증 정보 → OAuth 클라이언트 ID(웹 애플리케이션), 승인된 리디렉션 URI에
   `https://developers.google.com/oauthplayground` 추가 → 클라이언트 ID/보안 비밀 확인
4. https://developers.google.com/oauthplayground → 오른쪽 위 톱니바퀴에서 "Use your own OAuth credentials"에
   3의 값 입력 → 범위 `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly`
   → 로그인 시 **채널(만물공작소) 선택** → 토큰 교환 → **Refresh token** 복사
5. GitHub 저장소 Settings → Secrets and variables → Actions
   - Secrets: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`
   - Variables: `YT_CHANNEL_HANDLE=@만물공작소-f6s` (다른 채널에 올라가는 사고 방지), `REELS_PLATFORMS=youtube`
6. Actions 탭 → "Upload sample batch (6 Shorts)" 실행 → 샘플 6편 업로드.
   매일 자동 업로드는 `reels.yml` (기본 브랜치에 있어야 예약 실행됨)

> 감사(audit)를 받지 않은 Google Cloud 프로젝트에서 API로 올린 영상은 **비공개로 고정**된다.
> YouTube Studio에서 직접 공개로 바꾸거나, YouTube API 서비스 감사를 신청해야 자동 공개된다.
