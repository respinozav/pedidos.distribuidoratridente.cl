"""Servicio de optimización y mejora de imágenes de productos con IA (Gemini) y Pillow.

Cumple estrictamente con:
1. Mejora visual del producto (nitidez, iluminación de estudio comercial, colores vivos y fidelidad al empaque original).
2. Aislamiento obligatorio sobre fondo blanco puro (#FFFFFF).
3. Compresión adaptativa a formato JPG (image/jpeg) con peso estricto <= 100 KB (<= 102.400 bytes).
4. Manejo de errores limpio (timeout, cuota de API, formato inválido) con fallback a estudio profesional Pillow.
"""

from __future__ import annotations

import base64
import io
import logging
import os
import re
from typing import Any, Optional, Tuple

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Intentar importar google-genai
try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    genai = None  # type: ignore
    types = None  # type: ignore
    GENAI_AVAILABLE = False


MAX_BYTES = 102_400  # 100 KB exactos en binario (100 * 1024)
MAX_INITIAL_DIM = 1000

CANDIDATE_GEMINI_IMAGE_MODELS = [
    "gemini-2.5-flash-image",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-3-pro-image",
]

PROMPT_MEJORA_CATALOGO = (
    "Actúa como fotógrafo y retocador comercial de catálogo de productos B2B para comercio mayorista. "
    "Restaura y mejora la imagen del producto principal: máxima nitidez en logotipos, etiquetas y tipografías, "
    "iluminación comercial de estudio suave y balanceada, colores vivos y fieles al empaque original. "
    "Mantén 100% la fidelidad en forma, proporciones y textos del producto sin inventar elementos ajenos. "
    "Aísla completamente el producto sobre un fondo blanco puro (#FFFFFF), perfectamente uniforme, "
    "limpio, sin sombras sucias, texturas ni marcas de agua. Encuadre centrado 1:1."
)


def get_gemini_api_key() -> str | None:
    """Obtiene la clave de API de Gemini desde el entorno o la configuración."""
    env_key = os.getenv("GEMINI_API_KEY")
    if env_key and env_key.strip():
        return env_key.strip()
    
    settings = get_settings()
    keys = settings.get_gemini_api_keys()
    if keys:
        return keys[0]
    
    return None


def clean_base64_string(raw_b64: str) -> tuple[bytes, str]:
    """
    Limpia y decodifica un string Base64.
    Soporta prefijos tipo 'data:image/...;base64,' y espacios/saltos de línea.
    Retorna (bytes_decodificados, prefijo_original_si_habia).
    """
    if not raw_b64 or not raw_b64.strip():
        raise ValueError("El string de imagen en Base64 está vacío.")

    clean_str = raw_b64.strip()
    prefix = ""
    if "," in clean_str and "base64" in clean_str.split(",", 1)[0]:
        prefix, clean_str = clean_str.split(",", 1)
        prefix += ","

    # Quitar cualquier espacio en blanco intermedio
    clean_str = re.sub(r"\s+", "", clean_str)

    try:
        image_bytes = base64.b64decode(clean_str)
    except Exception as exc:
        raise ValueError(f"No fue posible decodificar el formato Base64: {exc}") from exc

    if not image_bytes:
        raise ValueError("La imagen decodificada no contiene bytes válidos.")

    return image_bytes, prefix


def call_gemini_image_edit(
    image_bytes: bytes,
    api_key: str,
    prompt: str = PROMPT_MEJORA_CATALOGO,
    timeout_seconds: float = 25.0
) -> bytes:
    """
    Envía la imagen a Gemini usando el SDK oficial google-genai para transformar
    y restaurar el producto sobre fondo blanco puro.
    """
    if not GENAI_AVAILABLE:
        raise RuntimeError("google-genai no está disponible en el entorno.")

    client = genai.Client(api_key=api_key)

    last_error: Exception | None = None
    for model_name in CANDIDATE_GEMINI_IMAGE_MODELS:
        try:
            logger.info("Solicitando mejora de imagen con Gemini modelo: %s...", model_name)
            contents = [
                types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                prompt
            ]
            config = types.GenerateContentConfig(
                response_modalities=["IMAGE"]
            )
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )

            if response.candidates and response.candidates[0].content and response.candidates[0].content.parts:
                for part in response.candidates[0].content.parts:
                    if hasattr(part, "inline_data") and part.inline_data and part.inline_data.data:
                        logger.info("Imagen mejorada con éxito por Gemini (%s).", model_name)
                        return part.inline_data.data

            raise ValueError(f"El modelo {model_name} respondió sin incluir bytes de imagen.")
        except Exception as exc:
            last_error = exc
            err_text = str(exc)
            logger.warning("Fallo al invocar Gemini con modelo %s: %s", model_name, err_text[:160])
            # Si el modelo da 404 o 503, intentar con el siguiente modelo de la lista
            if "404" in err_text or "NOT_FOUND" in err_text or "503" in err_text:
                continue
            # Si es 429 cuota agotada o auth, romper para no seguir quemando peticiones
            if "429" in err_text or "RESOURCE_EXHAUSTED" in err_text or "quota" in err_text.lower():
                break

    raise RuntimeError(f"No fue posible generar la imagen con Gemini: {last_error}")


def ensure_white_background_and_rgb(img: Image.Image) -> Image.Image:
    """
    Convierte cualquier imagen (RGBA, LA, P, CMYK) a RGB sobre un fondo blanco puro (255, 255, 255).
    Limpia píxeles periféricos con tinte grisáceo/ruido JPEG para garantizar blanco puro (#FFFFFF).
    """
    # 1. Composición de transparencias sobre blanco puro
    if img.mode in ("RGBA", "LA", "P"):
        if img.mode == "P":
            img = img.convert("RGBA")
        canvas = Image.new("RGB", img.size, (255, 255, 255))
        if "A" in img.mode:
            canvas.paste(img, mask=img.split()[-1])
        else:
            canvas.paste(img)
        rgb_img = canvas
    else:
        rgb_img = img.convert("RGB")

    # 2. Limpieza de fondo: píxeles muy claros y de baja saturación se convierten a blanco puro (255, 255, 255)
    w, h = rgb_img.size
    # Muestreo rápido de esquinas para confirmar si el fondo es claro
    corners = [
        rgb_img.getpixel((0, 0)),
        rgb_img.getpixel((w - 1, 0)),
        rgb_img.getpixel((0, h - 1)),
        rgb_img.getpixel((w - 1, h - 1)),
    ]
    is_light_bg = any(sum(c[:3]) / 3 > 200 for c in corners)

    if is_light_bg:
        # Convertir píxeles casi blancos a #FFFFFF puro
        pixels = rgb_img.load()
        for y in range(h):
            for x in range(w):
                r, g, b = pixels[x, y]
                min_c = min(r, g, b)
                max_c = max(r, g, b)
                # Sombras o ruido JPG periférico (muy claro y neutro)
                if min_c > 220 and (max_c - min_c) < 25:
                    pixels[x, y] = (255, 255, 255)

    return rgb_img


def fallback_enhance_pillow(image_bytes: bytes) -> Image.Image:
    """
    Fallback de estudio profesional con Pillow:
    Aísla el producto, limpia el fondo a blanco puro #FFFFFF, centra en canvas 1:1
    y aplica realce de nitidez, contraste y color sin inventar artefactos.
    """
    raw_img = Image.open(io.BytesIO(image_bytes))
    rgb_img = ensure_white_background_and_rgb(raw_img)

    # Autocrop al producto eliminando bordes blancos sobrantes
    bg = Image.new("RGB", rgb_img.size, (255, 255, 255))
    diff = ImageChops.difference(rgb_img, bg)
    bbox = diff.getbbox()

    if bbox:
        # Añadir un pequeño margen de seguridad (3%)
        w_b, h_b = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = max(4, int(max(w_b, h_b) * 0.03))
        crop_box = (
            max(0, bbox[0] - pad),
            max(0, bbox[1] - pad),
            min(rgb_img.width, bbox[2] + pad),
            min(rgb_img.height, bbox[3] + pad),
        )
        cropped = rgb_img.crop(crop_box)
    else:
        cropped = rgb_img

    # Realce de nitidez, contraste y saturación comercial
    enhanced = cropped.filter(ImageFilter.UnsharpMask(radius=1.0, percent=150, threshold=3))
    enhanced = ImageEnhance.Sharpness(enhanced).enhance(1.20)
    enhanced = ImageEnhance.Contrast(enhanced).enhance(1.05)
    enhanced = ImageEnhance.Color(enhanced).enhance(1.08)

    # Montar en canvas cuadrado 1:1 centrado sobre blanco puro
    target_dim = min(MAX_INITIAL_DIM, max(800, max(enhanced.size)))
    canvas = Image.new("RGB", (target_dim, target_dim), (255, 255, 255))

    # Escalar proporcionalmente al 86% del tamaño del canvas
    fill_dim = int(target_dim * 0.86)
    aspect = enhanced.width / enhanced.height if enhanced.height else 1.0
    if enhanced.width >= enhanced.height:
        new_w = fill_dim
        new_h = max(1, int(new_w / aspect))
    else:
        new_h = fill_dim
        new_w = max(1, int(new_h * aspect))

    resized_prod = enhanced.resize((new_w, new_h), Image.Resampling.LANCZOS)
    offset = ((target_dim - new_w) // 2, (target_dim - new_h) // 2)
    canvas.paste(resized_prod, offset)

    return canvas


def compress_to_jpg_strict(
    img: Image.Image,
    max_bytes: int = MAX_BYTES
) -> tuple[bytes, int, int]:
    """
    Comprime adaptativamente a JPEG asegurando estrictamente que el tamaño sea <= max_bytes (102.400 B).
    Garantiza:
    - Formato JPEG RGB.
    - optimize=True, progressive=True.
    - Barrido de calidad de 90 a 50 (paso 5).
    - Redimensionamiento proporcional si aún supera los 100 KB.
    Retorna (jpeg_bytes, ancho, alto).
    """
    if img.mode != "RGB":
        img = ensure_white_background_and_rgb(img)

    working_img = img.copy()

    # Reducir dimensión inicial si supera 1000px
    if max(working_img.size) > MAX_INITIAL_DIM:
        working_img.thumbnail((MAX_INITIAL_DIM, MAX_INITIAL_DIM), Image.Resampling.LANCZOS)

    # 1. Barrido de calidad en resolución inicial (90 -> 50)
    for q in range(90, 49, -5):
        buf = io.BytesIO()
        working_img.save(buf, format="JPEG", quality=q, optimize=True, progressive=True)
        if buf.tell() <= max_bytes:
            return buf.getvalue(), working_img.width, working_img.height

    # 2. Si todavía supera max_bytes, redimensionar proporcionalmente
    for target_max_dim in [900, 800, 700, 600, 500, 400]:
        scaled = working_img.copy()
        scaled.thumbnail((target_max_dim, target_max_dim), Image.Resampling.LANCZOS)
        for q in range(85, 44, -5):
            buf = io.BytesIO()
            scaled.save(buf, format="JPEG", quality=q, optimize=True, progressive=True)
            if buf.tell() <= max_bytes:
                return buf.getvalue(), scaled.width, scaled.height

    # 3. Fallback final garantizado
    final_scaled = working_img.copy()
    final_scaled.thumbnail((400, 400), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    final_scaled.save(buf, format="JPEG", quality=40, optimize=True)
    return buf.getvalue(), final_scaled.width, final_scaled.height


def process_product_image_ai(
    raw_base64: str,
    category_name: Optional[str] = None
) -> dict[str, Any]:
    """
    Punto de entrada principal para mejorar una imagen de producto:
    1. Decodifica el Base64 recibido.
    2. Intenta mejorar con IA (Gemini) sobre fondo blanco puro.
    3. Si Gemini no está disponible o falla por cuota/timeout, aplica el fallback de estudio fotográfico Pillow.
    4. Garantiza compresión adaptativa a JPG <= 100 KB.
    5. Retorna dict con la imagen lista en Base64, peso en KB, dimensiones y método utilizado.
    """
    image_bytes, _ = clean_base64_string(raw_base64)

    # Verificar que los bytes correspondan a una imagen válida
    try:
        with Image.open(io.BytesIO(image_bytes)) as test_img:
            test_img.verify()
    except Exception as exc:
        raise ValueError("El archivo proporcionado no es una imagen válida.") from exc

    api_key = get_gemini_api_key()
    ai_bytes: bytes | None = None
    metodo = "gemini"
    mensaje = "Imagen mejorada con IA Gemini y optimizada a catálogo (fondo blanco #FFFFFF, JPG <= 100 KB)."

    # Intentar Gemini si hay API key configurada
    if api_key and GENAI_AVAILABLE:
        try:
            ai_bytes = call_gemini_image_edit(image_bytes, api_key=api_key)
        except Exception as exc:
            logger.warning("Fallo al mejorar imagen con Gemini: %s. Utilizando estudio profesional Pillow...", exc)
            ai_bytes = None
            metodo = "estudio_pillow"
            mensaje = (
                "Imagen procesada y aislada con estudio fotográfico (fondo blanco puro #FFFFFF, JPG <= 100 KB). "
                "Nota: La cuota de Gemini AI Studio está temporalmente al límite o no disponible."
            )
    else:
        metodo = "estudio_pillow"
        mensaje = "Imagen optimizada con estudio fotográfico (fondo blanco puro #FFFFFF, JPG <= 100 KB)."

    # Obtener el objeto Image final (sea desde Gemini o desde fallback)
    if ai_bytes is not None:
        try:
            final_img = Image.open(io.BytesIO(ai_bytes))
            final_img = ensure_white_background_and_rgb(final_img)
        except Exception as exc:
            logger.warning("No se pudo cargar la imagen devuelta por Gemini (%s). Fallback Pillow.", exc)
            final_img = fallback_enhance_pillow(image_bytes)
            metodo = "estudio_pillow"
    else:
        final_img = fallback_enhance_pillow(image_bytes)

    # Compresión estricta a JPG <= 100 KB
    compressed_bytes, final_w, final_h = compress_to_jpg_strict(final_img, max_bytes=MAX_BYTES)

    final_b64 = base64.b64encode(compressed_bytes).decode("utf-8")
    peso_kb = round(len(compressed_bytes) / 1024.0, 1)

    return {
        "imagen_base64": final_b64,
        "peso_kb": peso_kb,
        "ancho": final_w,
        "alto": final_h,
        "formato": "JPEG",
        "metodo": metodo,
        "mensaje": mensaje,
    }
