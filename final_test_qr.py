import cv2
import numpy as np
import os

try:
    path = 'test_scam_qr.png'
    if os.path.exists(path):
        with open(path, 'rb') as f:
            content = f.read()
        np_arr = np.frombuffer(content, np.uint8)
        img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        detector = cv2.QRCodeDetector()
        data, _, _ = detector.detectAndDecode(img)
        if data:
            print("Successfully decoded with OpenCV:", data)
        else:
            print("OpenCV failed to decode, trying thresholding")
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 128, 255, cv2.THRESH_BINARY)
            data, _, _ = detector.detectAndDecode(thresh)
            if data:
                print("Successfully decoded with thresholding:", data)
            else:
                print("Failed all OpenCV attempts")
    else:
        print("File not found")
except Exception as e:
    print("Error:", e)
