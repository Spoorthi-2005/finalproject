import sys
import os
from pyzbar.pyzbar import decode
from PIL import Image

try:
    # Use the sample QR if it exists
    qr_path = 'test_scam_qr.png'
    if os.path.exists(qr_path):
        img = Image.open(qr_path)
        decoded = decode(img)
        if decoded:
            print("Successfully decoded QR with pyzbar:", decoded[0].data.decode('utf-8'))
        else:
            print("pyzbar found no QR in the image.")
    else:
        print("Sample QR file not found.")
except Exception as e:
    print("pyzbar error:", e)
