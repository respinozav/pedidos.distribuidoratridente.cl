"""Servicio de optimización y mejora de imágenes de productos con IA (Gemini) y Pillow.

Cumple estrictamente con:
1. Mejora visual del producto con IA Gemini (nitidez, iluminación comercial, colores vivos y fidelidad al empaque original).
2. Aislamiento obligatorio sobre fondo blanco puro (#FFFFFF).
3. Compresión adaptativa a formato JPG (image/jpeg) con peso estricto <= 100 KB (<= 102.400 bytes).
4. Sin fallbacks silenciosos: si Gemini falla o no hay clave configurada, se reporta el error exacto con HTTP 500/502.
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
    timeout_seconds: float = 30.0
) -> bytes:
    """
    Envía la imagen a Gemini usando el SDK oficial google-genai para transformar
    y restaurar el producto sobre fondo blanco puro.
    NO realiza fallbacks silenciosos: si falla, propaga el error detallado.
    """
    if not GENAI_AVAILABLE:
        raise RuntimeError("El paquete 'google-genai' no está disponible o instalado en el entorno.")

    masked_key = f"{api_key[:6]}...{api_key[-4:]}" if len(api_key) > 10 else "***"
    print(f"[IA-OPTIMIZER] Inicializando genai.Client con API Key {masked_key} (len={len(api_key)})...")
    logger.info("[IA-OPTIMIZER] Inicializando genai.Client con API Key %s (len=%d)...", masked_key, len(api_key))

    client = genai.Client(api_key=api_key)

    last_error: Exception | None = None
    for model_name in CANDIDATE_GEMINI_IMAGE_MODELS:
        try:
            print(f"[IA-OPTIMIZER] Invocando Gemini modelo: '{model_name}' (imagen de entrada: {len(image_bytes)} bytes)...")
            logger.info("[IA-OPTIMIZER] Invocando Gemini modelo: '%s' (imagen de entrada: %d bytes)...", model_name, len(image_bytes))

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

            if response.candidates:
                for cand in response.candidates:
                    if cand.content and cand.content.parts:
                        for part in cand.content.parts:
                            if hasattr(part, "inline_data") and part.inline_data and part.inline_data.data:
                                out_bytes = part.inline_data.data
                                mime = getattr(part.inline_data, "mime_type", "desconocido")
                                print(f"[IA-OPTIMIZER] ¡ÉXITO! Modelo '{model_name}' devolvió nueva imagen ({len(out_bytes)} bytes, mime={mime}).")
                                logger.info("[IA-OPTIMIZER] ¡ÉXITO! Modelo '%s' devolvió nueva imagen (%d bytes, mime=%s).", model_name, len(out_bytes), mime)
                                return out_bytes

            cand_info = ""
            if response.candidates:
                cand_info = f"finish_reason={response.candidates[0].finish_reason}"
            raise ValueError(f"El modelo '{model_name}' respondió sin incluir bytes de imagen ({cand_info}).")

        except Exception as exc:
            last_error = exc
            err_text = str(exc)
            print(f"[IA-OPTIMIZER] Falló modelo '{model_name}': {err_text}")
            logger.warning("[IA-OPTIMIZER] Falló modelo '%s': %s", model_name, err_text)
            # Si el modelo no existe (404 / NOT_FOUND) o 503, intentar el siguiente
            if "404" in err_text or "NOT_FOUND" in err_text or "503" in err_text:
                continue
            # Si es 429 cuota agotada o 401/403 de autenticación, romper de inmediato para reportar el error exacto
            break

    raise RuntimeError(f"Fallo en llamada a Gemini AI: {last_error}")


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
    corners = [
        rgb_img.getpixel((0, 0)),
        rgb_img.getpixel((w - 1, 0)),
        rgb_img.getpixel((0, h - 1)),
        rgb_img.getpixel((w - 1, h - 1)),
    ]
    is_light_bg = any(sum(c[:3]) / 3 > 200 for c in corners)

    if is_light_bg:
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
    Estudio fotográfico local con Pillow (solo para utilidades offline, NO usado como fallback en endpoint).
    Aísla el producto, limpia el fondo a blanco puro #FFFFFF, centra en canvas 1:1
    y aplica realce de nitidez, contraste y color sin inventar artefactos.
    """
    raw_img = Image.open(io.BytesIO(image_bytes))
    rgb_img = ensure_white_background_and_rgb(raw_img)

    bg = Image.new("RGB", rgb_img.size, (255, 255, 255))
    diff = ImageChops.difference(rgb_img, bg)
    bbox = diff.getbbox()

    if bbox:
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

    enhanced = cropped.filter(ImageFilter.UnsharpMask(radius=1.0, percent=150, threshold=3))
    enhanced = ImageEnhance.Sharpness(enhanced).enhance(1.20)
    enhanced = ImageEnhance.Contrast(enhanced).enhance(1.05)
    enhanced = ImageEnhance.Color(enhanced).enhance(1.08)

    target_dim = min(MAX_INITIAL_DIM, max(800, max(enhanced.size)))
    canvas = Image.new("RGB", (target_dim, target_dim), (255, 255, 255))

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
    Punto de entrada principal para mejorar una imagen de producto con IA Gemini:
    1. Decodifica el Base64 recibido.
    2. Valida la presencia de GEMINI_API_KEY y la librería google-genai (lanza error si faltan).
    3. Invoca la IA de Gemini para mejorar y generar el producto sobre fondo blanco puro.
    4. SIN fallback silencioso: si Gemini falla, propaga la excepción real para que el cliente conozca la causa.
    5. Comprime adaptativamente la imagen devuelta por la IA a JPG <= 100 KB.
    6. Retorna dict con la imagen lista en Base64, peso en KB, dimensiones y método.
    """
    image_bytes, _ = clean_base64_string(raw_base64)
    orig_kb = round(len(image_bytes) / 1024.0, 1)

    # Verificar que los bytes correspondan a una imagen válida
    try:
        with Image.open(io.BytesIO(image_bytes)) as test_img:
            test_img.verify()
    except Exception as exc:
        raise ValueError("El archivo proporcionado no es una imagen válida.") from exc

    api_key = get_gemini_api_key()
    if not api_key or not api_key.strip():
        print("[IA-OPTIMIZER] ERROR: GEMINI_API_KEY no encontrada en el entorno ni en la configuración.")
        logger.error("[IA-OPTIMIZER] GEMINI_API_KEY no configurada.")
        raise RuntimeError(
            "GEMINI_API_KEY no está configurada en el servidor. Por favor verifica que la variable esté definida en el archivo .env o en los secretos de GitHub Actions."
        )

    if not GENAI_AVAILABLE:
        print("[IA-OPTIMIZER] ERROR: La librería google-genai no está instalada en el entorno.")
        logger.error("[IA-OPTIMIZER] google-genai no disponible.")
        raise RuntimeError("El paquete oficial 'google-genai' no está instalado en el entorno Python del backend.")

    print(f"[IA-OPTIMIZER] Iniciando mejora de imagen con Gemini. Tamaño entrada: {orig_kb} KB. Categoría: {category_name or 'N/A'}")
    logger.info("[IA-OPTIMIZER] Iniciando mejora de imagen con Gemini. Tamaño entrada: %s KB. Categoría: %s", orig_kb, category_name or 'N/A')

    # Llamada obligatoria a Gemini (si falla, lanza RuntimeError)
    ai_bytes = call_gemini_image_edit(image_bytes, api_key=api_key)

    if not ai_bytes:
        raise RuntimeError("Gemini no devolvió bytes de imagen válidos.")

    ai_kb = round(len(ai_bytes) / 1024.0, 1)
    print(f"[IA-OPTIMIZER] Procesando imagen devuelta por IA con Pillow ({ai_kb} KB)...")
    logger.info("[IA-OPTIMIZER] Procesando imagen devuelta por IA con Pillow (%s KB)...", ai_kb)

    try:
        ai_img = Image.open(io.BytesIO(ai_bytes))
        final_img = ensure_white_background_and_rgb(ai_img)
    except Exception as exc:
        raise RuntimeError(f"No fue posible abrir la imagen devuelta por Gemini: {exc}") from exc

    # Compresión estricta a JPG <= 100 KB
    compressed_bytes, final_w, final_h = compress_to_jpg_strict(final_img, max_bytes=MAX_BYTES)
    peso_kb = round(len(compressed_bytes) / 1024.0, 1)

    print(f"[IA-OPTIMIZER] Compresión final exitosa: {peso_kb} KB ({final_w}x{final_h} px). Original: {orig_kb} KB.")
    logger.info("[IA-OPTIMIZER] Compresión final exitosa: %s KB (%dx%d px). Original: %s KB.", peso_kb, final_w, final_h, orig_kb)

    final_b64 = base64.b64encode(compressed_bytes).decode("utf-8")

    return {
        "imagen_base64": final_b64,
        "peso_kb": peso_kb,
        "ancho": final_w,
        "alto": final_h,
        "formato": "JPEG",
        "metodo": "gemini",
        "mensaje": "Imagen mejorada exitosamente con IA Gemini sobre fondo blanco puro (#FFFFFF) y optimizada a catálogo (JPG <= 100 KB).",
    }
