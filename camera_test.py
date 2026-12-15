"""Pi 카메라 출력 테스트: 640x480 프레임을 받아 FPS를 재고 마지막 프레임을 저장한다."""
import time

import cv2
from picamera2 import Picamera2

N_FRAMES = 100

picam2 = Picamera2()
# RGB888은 메모리상 BGR 순서라 OpenCV에 그대로 넘길 수 있다
config = picam2.create_video_configuration(main={"size": (640, 480), "format": "RGB888"})
picam2.configure(config)
picam2.start()
time.sleep(1)  # 자동 노출/화이트밸런스 안정화

t0 = time.time()
for _ in range(N_FRAMES):
    frame = picam2.capture_array()
elapsed = time.time() - t0
picam2.stop()

print(f"frame shape: {frame.shape}, dtype: {frame.dtype}")
print(f"{N_FRAMES} frames in {elapsed:.2f}s -> {N_FRAMES / elapsed:.1f} fps")
cv2.imwrite("frame.jpg", frame)
print("saved frame.jpg")
