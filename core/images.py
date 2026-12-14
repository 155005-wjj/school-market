import io
import uuid

from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_PIXELS = 30_000_000
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_SIDE = 1600


def normalize_image(uploaded):
    """校验真实图片格式并重新编码，返回安全的 ContentFile。"""
    if uploaded is None:
        raise ValueError("请选择图片文件")
    if uploaded.size > MAX_IMAGE_BYTES:
        raise ValueError("单张图片不能超过 8 MB")
    uploaded.seek(0)
    try:
        with Image.open(uploaded) as image:
            image_format = image.format
            if image_format not in ALLOWED_FORMATS:
                raise ValueError("仅支持 JPG、PNG、WEBP 图片")
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ValueError("图片像素尺寸过大")
            image.load()
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            output = io.BytesIO()
            if image.mode in ("RGBA", "LA", "P"):
                image.convert("RGBA").save(output, format="PNG", optimize=True)
                extension = "png"
            else:
                image.convert("RGB").save(output, format="JPEG", quality=88, optimize=True)
                extension = "jpg"
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValueError("图片无法读取，请上传有效的 JPG、PNG 或 WEBP 文件") from None
    filename = f"{uuid.uuid4().hex}.{extension}"
    return ContentFile(output.getvalue(), name=filename)


def build_thumbnail_placeholder():
    return ""
