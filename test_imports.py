import sys
print("Python executable:", sys.executable)
try:
    import cv2
    print("OpenCV version:", cv2.__version__)
except Exception as e:
    print("OpenCV import failed:", e)

try:
    from pyzbar.pyzbar import decode
    print("pyzbar available")
except Exception as e:
    print("pyzbar import failed:", e)
