"""
QR code generator — encodes a URL or text into a PNG QR image.
Uses the `qrcode` library (pip install qrcode[pil]).
"""
import io
from utils.logger import get_logger

logger = get_logger(__name__)

try:
    import qrcode
    from qrcode.image.pure import PyPNGImage
    _QR_OK = True
except ImportError:
    _QR_OK = False
    logger.warning("qrcode library not installed — QR generation disabled")


def generate_qr(data: str, box_size: int = 10, border: int = 4) -> dict:
    """
    Generate a QR code PNG from a string.

    Returns:
        {"success": True,  "png_bytes": bytes, "data": str}
        {"success": False, "error": str}
    """
    if not _QR_OK:
        return {"success": False, "error": "qrcode library not available."}
    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=box_size,
            border=border,
        )
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        logger.info("QR generated", data_length=len(data), png_size=len(png_bytes))
        return {"success": True, "png_bytes": png_bytes, "data": data}
    except Exception as exc:
        logger.error("QR generation failed", error=str(exc))
        return {"success": False, "error": str(exc)}


def generate_qr_base64(data: str) -> dict:
    """Same as generate_qr but returns base64-encoded PNG for embedding in HTML/email."""
    import base64
    result = generate_qr(data)
    if result.get("success"):
        b64 = base64.b64encode(result["png_bytes"]).decode()
        result["png_base64"] = b64
        del result["png_bytes"]
    return result
