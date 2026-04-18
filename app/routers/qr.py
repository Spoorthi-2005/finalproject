from fastapi import APIRouter, File, UploadFile, HTTPException
from ..services import scam

router = APIRouter(tags=["qr"])

@router.post("/decode")
async def decode_qr(file: UploadFile = File(...)):
    """Decode QR code and extract payment information"""
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    try:
        # Read file bytes
        image_bytes = await file.read()
        
        # Use existing scam.py QR decoder
        result = scam.decode_qr(image_bytes)
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"QR decoding failed: {str(e)}")
