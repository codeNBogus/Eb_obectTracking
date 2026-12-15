"""상공 설치 Pi 카메라로 아루코 마커(DICT_4X4_50) 검출: 프레임마다 검출된 마커의 ID만 출력하고,
마지막 프레임에 검출 결과를 그려서 저장한다."""
import time

import cv2
from picamera2 import Picamera2

N_FRAMES = 100
ARUCO_DICT = cv2.aruco.DICT_4X4_50

# OpenCV 4.7+ (ArucoDetector 클래스)와 그 이전(함수형 API) 둘 다 지원
try:
    _dictionary = cv2.aruco.getPredefinedDictionary(ARUCO_DICT)
    _params = cv2.aruco.DetectorParameters()
    _detector = cv2.aruco.ArucoDetector(_dictionary, _params)
    detect_markers = _detector.detectMarkers
except AttributeError:
    _dictionary = cv2.aruco.Dictionary_get(ARUCO_DICT)
    _params = cv2.aruco.DetectorParameters_create()
    detect_markers = lambda frame: cv2.aruco.detectMarkers(frame, _dictionary, parameters=_params)

picam2 = Picamera2()
# RGB888은 메모리상 BGR 순서라 OpenCV에 그대로 넘길 수 있다
config = picam2.create_video_configuration(main={"size": (640, 480), "format": "RGB888"})
picam2.configure(config)
picam2.start()
time.sleep(1)  # 자동 노출/화이트밸런스 안정화

frame = corners = ids = None
t0 = time.time()
for _ in range(N_FRAMES):
    frame = picam2.capture_array()
    corners, ids, _ = detect_markers(frame)
elapsed = time.time() - t0
picam2.stop()

print(f"{N_FRAMES} frames in {elapsed:.2f}s -> {N_FRAMES / elapsed:.1f} fps")

if ids is not None:
    for marker_id in ids.flatten():
        print(f"id={marker_id}")
else:
    print("마지막 프레임에서 마커를 찾지 못함")

annotated = cv2.aruco.drawDetectedMarkers(frame.copy(), corners, ids)
cv2.imwrite("aruco_frame.jpg", annotated)
print("saved aruco_frame.jpg")
