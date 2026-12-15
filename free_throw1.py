"""
자유투 머신 - 최종 시연 코드
마커 ID를 인식해 왼쪽/중앙/오른쪽 골대로 회전한 뒤 서보로 발사한다.

배선
  TT 모터(L298N): ENA=GPIO12, IN1=GPIO5, IN2=GPIO6
  MG90S 서보:     신호=GPIO18 (전원은 DC-DC 모듈 5V)
  GND 공통

실행: python3 free_throw.py
종료: Ctrl+C (화면 창이 있으면 q)
"""
from time import sleep, time
import cv2
from gpiozero import Motor, AngularServo

# ============================================================
# 1. 여기 값만 테스트 결과에 맞게 바꾸세요
# ============================================================
MARKER_DICT = cv2.aruco.DICT_4X4_50   # 인쇄한 마커 사전 (4x4가 아니면 변경)

# 마커 ID -> 골대
MARKER_TO_TARGET = {1: "left", 2: "center", 3: "right"}

MOTOR_SPEED = 0.3          # motor_test.py 에서 쓴 speed 값
STEP_TIME_LEFT = 0.08      # 왼쪽으로 한 칸 이동 시간(초)
STEP_TIME_RIGHT = 0.08     # 오른쪽으로 한 칸 이동 시간(초)
POSITION_ORDER = [1, 2, 3] # 마커 ID 순서 = 왼쪽, 중앙, 오른쪽 (회전판 배치 순서)
START_POSITION = 2         # 시작할 때 손으로 맞춰둔 회전판 위치 (마커 ID 기준, 기본 중앙)

REST_ANGLE = 170           # 공을 올려두는 서보 각도 (손으로 맞춰둔 물리적 위치와 일치해야 함)
FIRE_ANGLE = 30            # 발사 각도 (servo_test.py 로 먼저 정상 동작 확인 후 조정)

STABLE_FRAMES = 5          # 같은 ID가 연속 몇 프레임 보여야 발사할지
CLEAR_FRAMES = 10          # 마커가 몇 프레임 사라져야 다음 발사를 받을지
SHOW_WINDOW = False        # 모니터/VNC가 있으면 True, 없으면 False
# ============================================================

motor = Motor(forward=5, backward=6, enable=12, pwm=True)
current_position = START_POSITION  # 회전판이 지금 어디에 있는지 기억 (마커 ID 기준)
# initial_angle=None: 생성 시 각도를 명령하지 않음 -> 사용자가 손으로 맞춰둔
# REST_ANGLE 위치(물리적 대기 자세)를 그대로 유지한 채 시작한다
servo = AngularServo(18, min_angle=0, max_angle=180,
                     min_pulse_width=0.0005, max_pulse_width=0.0025,
                     initial_angle=None)


# ---------- 카메라 ----------
def open_camera():
    try:
        from picamera2 import Picamera2
        cam = Picamera2()
        cam.configure(cam.create_preview_configuration(
            main={"size": (640, 480), "format": "RGB888"}))
        cam.start()
        sleep(1)
        return lambda: cam.capture_array(), cam.stop
    except Exception as e:
        print(f"Picamera2 사용 불가({e}), USB 카메라로 시도")
        cap = cv2.VideoCapture(0)
        return lambda: cap.read()[1], cap.release


# ---------- ArUco 검출 (OpenCV 신/구 버전 모두 지원) ----------
dictionary = cv2.aruco.getPredefinedDictionary(MARKER_DICT)
if hasattr(cv2.aruco, "ArucoDetector"):
    detector = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())
    def detect(gray):
        return detector.detectMarkers(gray)
else:
    params = cv2.aruco.DetectorParameters_create()
    def detect(gray):
        return cv2.aruco.detectMarkers(gray, dictionary, parameters=params)


# ---------- 동작 ----------
def turn_to(target_id):
    """현재 위치(current_position) 기준으로 target_id까지 몇 칸 이동할지 계산해서 회전한다.
    예: 1->1 이면 0칸(회전 없음), 1->2 면 오른쪽 1칸, 3->1 이면 왼쪽 2칸."""
    global current_position
    steps = POSITION_ORDER.index(target_id) - POSITION_ORDER.index(current_position)
    if steps != 0:
        if steps > 0:
            multiplier = 1.65 if abs(steps) == 2 else abs(steps)
            seconds = multiplier * STEP_TIME_RIGHT
            motor.forward(MOTOR_SPEED)   # 오른쪽으로 이동 (motor_test.py 'l' 방향)
        else:
            multiplier = 1.6 if abs(steps) == 2 else abs(steps)
            seconds = multiplier * STEP_TIME_LEFT
            motor.backward(MOTOR_SPEED)  # 왼쪽으로 이동 (motor_test.py 'r' 방향)
        sleep(seconds)
        motor.stop()
        sleep(0.3)  # 회전판 흔들림이 멈출 때까지 대기
    current_position = target_id


def fire():
    servo.angle = FIRE_ANGLE
    sleep(1)
    servo.angle = REST_ANGLE
    sleep(0.5)
    servo.detach()


def shoot(target_id):
    print(f"[발사] {MARKER_TO_TARGET[target_id]} 골대")
    turn_to(target_id)
    fire()
    print("[발사 완료] 공을 다시 올리고 마커를 치웠다가 보여주세요")


# ---------- 메인 루프 ----------
def main():
    grab, close_cam = open_camera()

    last_id, stable, clear = None, 0, CLEAR_FRAMES
    armed = True
    printed_id = None
    print("준비 완료. 마커를 보여주세요 (1=왼쪽, 2=중앙, 3=오른쪽)")

    try:
        while True:
            frame = grab()
            if frame is None:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            corners, ids, _ = detect(gray)

            raw_ids = sorted(int(i) for i in ids.flatten()) if ids is not None else []

            found = None
            if ids is not None:
                known = [int(i) for i in ids.flatten() if int(i) in MARKER_TO_TARGET]
                if len(known) == 1:
                    found = known[0]

            state = (found, tuple(raw_ids))
            if state != printed_id:
                if found is not None:
                    print(f"[감지] id={found}")
                elif raw_ids:
                    print(f"[감지됨(모르는 ID)] raw_ids={raw_ids}")
                else:
                    print("[감지없음]")
                printed_id = state

            # 마커가 사라진 프레임 수를 세어 재장전
            if found is None:
                clear += 1
                stable = 0
                last_id = None
                if clear >= CLEAR_FRAMES and not armed:
                    armed = True
                    print("다음 발사 대기 중")
            else:
                clear = 0
                stable = stable + 1 if found == last_id else 1
                last_id = found

            if armed and found is not None and stable >= STABLE_FRAMES:
                armed = False
                shoot(found)

            if SHOW_WINDOW:
                if ids is not None:
                    cv2.aruco.drawDetectedMarkers(frame, corners, ids)
                status = "READY" if armed else "WAIT (remove marker)"
                cv2.putText(frame, status, (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                cv2.imshow("free throw", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        motor.stop()
        servo.detach()
        close_cam()
        if SHOW_WINDOW:
            cv2.destroyAllWindows()
        print("종료")


if __name__ == "__main__":
    main()
