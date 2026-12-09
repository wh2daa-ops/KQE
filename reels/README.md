# KQE Reels — 오늘의 52주 신고가 돌파 종목 자동 릴스

KQE 진입 조건(종가 > 직전 252거래일 최고 종가, 20일 평균 거래대금 20억 이상)으로
KOSPI200을 매일 스캔해 1080x1920 세로 영상(약 16초)을 만들고 인스타그램 릴스로 올린다.

- 돌파 종목이 없는 날은 "52주 고가 대비 -3% 이내 임박 종목"으로 대체
- 휴장일(마지막 데이터 날짜 ≠ 오늘)에는 업로드하지 않음
- `reels/assets/bgm.mp3`를 두면 배경음악으로 사용 (저작권 문제 없는 음원만), 없으면 무음

## 구성
| 파일 | 역할 |
|---|---|
| `data_source.py` | pykrx로 KOSPI200 스캔 (실패 시 yfinance + 대형주 40종목 백업) |
| `render.py` | 프레임 그리기 + ffmpeg 인코딩 (인트로 → TOP3 종목별 차트 → 아웃트로) |
| `caption.py` | 캡션·해시태그 생성 |
| `instagram.py` | Instagram Graph API resumable 업로드 → 게시 |
| `main.py` | 실행 진입점 |

## 로컬 실행
```bash
sudo apt-get install -y ffmpeg fonts-noto-cjk   # macOS: brew install ffmpeg
pip install -r reels/requirements.txt
python -m reels.main --demo --no-upload --preview   # 합성 데이터로 영상만
python -m reels.main --no-upload --preview          # 실제 데이터로 영상만
```
결과물: `output/reel_YYYYMMDD.mp4`, `.txt`(캡션), `.json`, 미리보기 PNG

## 자동 업로드 설정 (GitHub Actions)
1. 인스타그램 계정을 **프로페셔널(비즈니스/크리에이터)** 로 전환
2. Meta 개발자 앱 생성 → `instagram_content_publish` 권한으로 **장기 액세스 토큰** 발급, IG 사용자 ID 확인
3. 저장소 Settings → Secrets and variables → Actions 에 등록
   - Secrets: `IG_USER_ID`, `IG_ACCESS_TOKEN`
   - (Instagram 로그인 방식 토큰이면) Variables: `IG_GRAPH_HOST=graph.instagram.com`
4. `.github/workflows/reels.yml` 이 평일 18:13 KST에 자동 실행
   - Actions 탭에서 수동 실행 시 기본은 업로드 없이 영상만 생성(Artifacts에서 확인)

장기 토큰은 60일마다 갱신이 필요하다.
