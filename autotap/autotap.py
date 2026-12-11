"""
자동 터치 도우미 (안드로이드 + ADB)

폰 화면을 계속 확인하다가, templates 폴더에 넣어 둔 버튼 그림(X, 스킵 등)이
보이면 그 위치를 대신 터치해 주는 프로그램입니다.

사용법 (명령 프롬프트에서):
  python autotap.py check     폰이 잘 연결됐는지 확인
  python autotap.py crop      지금 폰 화면에서 버튼 그림을 잘라 저장
  python autotap.py run       자동 터치 시작 (멈추려면 Ctrl + C)
"""

import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

# ===== 설정 (필요하면 숫자만 바꾸세요) =====
CHECK_INTERVAL = 0.7   # 화면을 확인하는 간격 (초)
AFTER_TAP_WAIT = 0.8   # 터치한 다음 기다리는 시간 (초)
MATCH_THRESHOLD = 0.85 # 그림이 얼마나 비슷해야 누를지 (0~1, 높을수록 엄격)
# ===========================================

HERE = Path(__file__).resolve().parent
TEMPLATE_DIR = HERE / "templates"


def adb(*args, binary=False):
    """adb 명령을 실행하고 결과를 돌려줍니다."""
    try:
        result = subprocess.run(["adb", *args], capture_output=True, timeout=15)
    except FileNotFoundError:
        sys.exit("[오류] adb를 찾을 수 없어요. README의 'adb 설치' 부분을 확인해 주세요.")
    if result.returncode != 0:
        msg = result.stderr.decode(errors="ignore").strip()
        sys.exit(f"[오류] adb 명령 실패: {msg}")
    return result.stdout if binary else result.stdout.decode(errors="ignore")


def screenshot():
    """폰 화면을 찍어서 이미지로 돌려줍니다."""
    png = adb("exec-out", "screencap", "-p", binary=True)
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        sys.exit("[오류] 화면을 가져오지 못했어요. 폰 화면이 켜져 있는지 확인해 주세요.")
    return img


def tap(x, y):
    adb("shell", "input", "tap", str(int(x)), str(int(y)))


def load_templates():
    templates = []
    for path in sorted(TEMPLATE_DIR.glob("*.png")):
        img = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            templates.append((path.stem, img))
    return templates


def find(screen, template):
    """화면에서 template 그림을 찾습니다. 찾으면 (가운데 x, y, 점수), 못 찾으면 None."""
    th, tw = template.shape[:2]
    if th > screen.shape[0] or tw > screen.shape[1]:
        return None
    result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(result)
    if score >= MATCH_THRESHOLD:
        return x + tw // 2, y + th // 2, score
    return None


def cmd_check():
    out = adb("devices")
    devices = [l for l in out.splitlines()[1:] if l.strip()]
    if not devices:
        print("연결된 폰이 없어요. USB 연결과 'USB 디버깅' 설정을 확인해 주세요.")
        return
    for line in devices:
        if "unauthorized" in line:
            print("폰 화면에 'USB 디버깅 허용' 창이 떠 있으면 [허용]을 눌러 주세요.")
            return
    img = screenshot()
    h, w = img.shape[:2]
    print(f"연결 성공! 화면 크기: {w} x {h}")


def cmd_crop():
    TEMPLATE_DIR.mkdir(exist_ok=True)
    print("폰 화면을 가져오는 중...")
    img = screenshot()
    h, w = img.shape[:2]
    scale = min(1.0, 900 / max(h, w))  # 모니터에 맞게 줄여서 보여주기
    view = cv2.resize(img, (int(w * scale), int(h * scale)))

    print("창이 뜨면 마우스로 버튼 부분을 드래그해서 네모로 감싼 뒤 Enter(또는 Space)를 누르세요.")
    print("취소하려면 c 를 누르세요.")
    x, y, rw, rh = cv2.selectROI("버튼 영역 선택", view, showCrosshair=False)
    cv2.destroyAllWindows()
    if rw == 0 or rh == 0:
        print("선택이 취소됐어요.")
        return

    x, y, rw, rh = (int(v / scale) for v in (x, y, rw, rh))
    piece = img[y:y + rh, x:x + rw]
    name = input("저장할 이름을 입력하세요 (예: x, skip, confirm): ").strip() or "button"
    path = TEMPLATE_DIR / f"{name}.png"
    ok, buf = cv2.imencode(".png", piece)
    buf.tofile(str(path))  # 한글 경로도 저장되도록
    print(f"저장했어요: {path}")


def cmd_run():
    templates = load_templates()
    if not templates:
        sys.exit("templates 폴더에 버튼 그림이 없어요. 먼저 'python autotap.py crop' 으로 만들어 주세요.")
    print("찾을 버튼:", ", ".join(name for name, _ in templates))
    print("자동 터치를 시작합니다. 멈추려면 Ctrl + C 를 누르세요.\n")

    count = 0
    try:
        while True:
            screen = screenshot()
            tapped = False
            for name, template in templates:
                hit = find(screen, template)
                if hit:
                    x, y, score = hit
                    tap(x, y)
                    count += 1
                    print(f"[{time.strftime('%H:%M:%S')}] '{name}' 터치 ({x}, {y}) "
                          f"일치도 {score:.2f}  / 총 {count}번")
                    tapped = True
                    break  # 한 번에 하나만 누르고 화면 다시 확인
            time.sleep(AFTER_TAP_WAIT if tapped else CHECK_INTERVAL)
    except KeyboardInterrupt:
        print(f"\n멈췄어요. 총 {count}번 터치했어요.")


def main():
    commands = {"check": cmd_check, "crop": cmd_crop, "run": cmd_run}
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        print(__doc__)
        return
    commands[sys.argv[1]]()


if __name__ == "__main__":
    main()
