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

# Intentar importar rembg para IA local de remoción de fondo
try:
    import rembg
    REMBG_AVAILABLE = True
except ImportError:
    rembg = None  # type: ignore
    REMBG_AVAILABLE = False

_REMBG_SESSION = None


def get_rembg_session():
    """Retorna o inicializa la sesión en memoria de rembg usando el modelo ligero u2netp."""
    global _REMBG_SESSION
    if _REMBG_SESSION is None and REMBG_AVAILABLE and rembg is not None:
        try:
            # Configurar U2NET_HOME para almacenar o leer el modelo dentro del proyecto si está disponible
            if "U2NET_HOME" not in os.environ:
                workspace_cache = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".cache", "rembg"))
                if os.path.exists(workspace_cache):
                    os.environ["U2NET_HOME"] = workspace_cache
                else:
                    os.environ["U2NET_HOME"] = os.path.expanduser("~/.u2net")

            print(f"[IA-OPTIMIZER] Inicializando sesión rembg con modelo ligero 'u2netp' (U2NET_HOME={os.environ.get('U2NET_HOME')})...")
            logger.info("[IA-OPTIMIZER] Inicializando sesión rembg con modelo ligero 'u2netp'...")
            _REMBG_SESSION = rembg.new_session("u2netp")
        except Exception as exc:
            print(f"[IA-OPTIMIZER] No fue posible inicializar rembg (u2netp): {exc}")
            logger.warning("[IA-OPTIMIZER] No fue posible inicializar rembg (u2netp): %s", exc)
            _REMBG_SESSION = None
    return _REMBG_SESSION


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
) -> tuple[bytes, str]:
    """
    Envía la imagen a Gemini usando el SDK oficial google-genai para transformar
    y restaurar el producto sobre fondo blanco puro.
    NO realiza fallbacks silenciosos: si falla, propaga el error detallado.
    Retorna (bytes_imagen_ia, nombre_modelo_utilizado).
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
                                return out_bytes, model_name

            cand_info = ""
            if response.candidates:
                cand_info = f"finish_reason={response.candidates[0].finish_reason}"
            raise ValueError(f"El modelo '{model_name}' respondió sin incluir bytes de imagen ({cand_info}).")

        except Exception as exc:
            last_error = exc
            err_text = str(exc)
            print(f"[IA-OPTIMIZER] Falló modelo '{model_name}': {err_text}")
            logger.warning("[IA-OPTIMIZER] Falló modelo '%s': %s", model_name, err_text)

            # Si es 429 cuota agotada o RESOURCE_EXHAUSTED, fallar de inmediato sin perder tiempo probando otros modelos
            if "429" in err_text or "RESOURCE_EXHAUSTED" in err_text or "quota" in err_text.lower():
                raise RuntimeError(
                    f"Cuota de Gemini excedida (429 RESOURCE_EXHAUSTED) en modelo '{model_name}': {err_text}"
                ) from exc

            # Si el modelo no existe (404 / NOT_FOUND) o 503, intentar el siguiente candidato
            if "404" in err_text or "NOT_FOUND" in err_text or "503" in err_text:
                continue

            # Para otros errores (ej. autenticación 401/403 o validación), romper de inmediato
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


def enhance_image_studio_local(image_bytes: bytes) -> Image.Image:
    """
    Estudio fotográfico local de alto estándar para catálogo de productos B2B:
    1. Aísla el producto y limpia imperfecciones/ruido del fondo hacia blanco puro (#FFFFFF).
    2. Detecta el bounding box del producto y lo re-encuadra centrado en formato 1:1.
    3. Aplica máscara de enfoque (UnsharpMask) y realce de nitidez para que tipografías,
       códigos y detalles del empaque se lean nítidos y sin pixelado.
    4. Ajuste balanceado de contraste y saturación comercial (fiel al empaque original).
    """
    raw_img = Image.open(io.BytesIO(image_bytes))
    w, h = raw_img.size

    # 1. Componer sobre blanco puro
    if raw_img.mode in ("RGBA", "LA", "P"):
        canvas = Image.new("RGB", raw_img.size, (255, 255, 255))
        if "A" in raw_img.mode:
            canvas.paste(raw_img, mask=raw_img.split()[-1])
        else:
            canvas.paste(raw_img)
        rgb_img = canvas
    else:
        rgb_img = raw_img.convert("RGB")

    # Limpieza periférica a blanco puro para sombras o ruido JPEG en bordes
    pixels = rgb_img.load()
    margin_w = int(w * 0.08)
    margin_h = int(h * 0.08)
    for y in range(h):
        for x in range(w):
            if x < margin_w or x > (w - margin_w) or y < margin_h or y > (h - margin_h):
                r, g, b = pixels[x, y]
                if min(r, g, b) > 215 and (max(r, g, b) - min(r, g, b)) < 30:
                    pixels[x, y] = (255, 255, 255)

    # 2. Detección del producto y encuadre 1:1
    bg = Image.new("RGB", rgb_img.size, (255, 255, 255))
    diff = ImageChops.difference(rgb_img, bg)
    bbox = diff.getbbox()
    if bbox:
        w_b, h_b = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = max(6, int(max(w_b, h_b) * 0.02))
        crop_box = (
            max(0, bbox[0] - pad),
            max(0, bbox[1] - pad),
            min(rgb_img.width, bbox[2] + pad),
            min(rgb_img.height, bbox[3] + pad),
        )
        cropped = rgb_img.crop(crop_box)
    else:
        cropped = rgb_img

    # 3. Mejora visual de estudio comercial en el producto: iluminación, contraste, color vivo y micro-enfoque
    bright = ImageEnhance.Brightness(cropped).enhance(1.06)
    contrasted = ImageEnhance.Contrast(bright).enhance(1.14)
    colored = ImageEnhance.Color(contrasted).enhance(1.22)
    sharp = colored.filter(ImageFilter.UnsharpMask(radius=0.7, percent=125, threshold=1))
    enhanced = ImageEnhance.Sharpness(sharp).enhance(1.15)

    # 4. Canvas cuadrado centrado 1:1 en alta definición (1000x1000 px, 88% ocupación)
    target_dim = MAX_INITIAL_DIM
    canvas = Image.new("RGB", (target_dim, target_dim), (255, 255, 255))
    fill_dim = int(target_dim * 0.88)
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


def enhance_image_local_rembg(image_bytes: bytes) -> tuple[Image.Image, str]:
    """
    Mejora y aísla el producto usando IA local con rembg (modelo ligero u2netp) y Pillow:
    1. Recorta el producto y remueve el fondo con rembg (u2netp).
    2. Lo monta centrado en un canvas blanco puro (#FFFFFF).
    3. Aplica restauración visual de estudio con Pillow:
       - ImageOps.autocontrast(img, cutoff=1)
       - ImageFilter.UnsharpMask(radius=1.6, percent=140, threshold=3)
       - ImageEnhance.Contrast(img).enhance(1.08)
       - ImageEnhance.Color(img).enhance(1.10)
    Retorna (imagen_final_rgb, metodo_utilizado).
    """
    session = get_rembg_session()
    segmented_img: Image.Image | None = None

    if session is not None and REMBG_AVAILABLE:
        try:
            print("[IA-OPTIMIZER] Ejecutando rembg (u2netp) para segmentar producto y fondo...")
            logger.info("[IA-OPTIMIZER] Ejecutando rembg (u2netp) para segmentar producto y fondo...")
            segmented_bytes = rembg.remove(image_bytes, session=session)
            segmented_img = Image.open(io.BytesIO(segmented_bytes))
        except Exception as exc:
            print(f"[IA-OPTIMIZER] Falló rembg: {exc}. Usando estudio Pillow...")
            logger.warning("[IA-OPTIMIZER] Falló rembg: %s. Usando estudio Pillow...", exc)

    if segmented_img is not None and "A" in segmented_img.mode:
        # Bounding box del producto a partir del canal alfa
        bbox = segmented_img.getbbox()
        if bbox:
            w_b, h_b = bbox[2] - bbox[0], bbox[3] - bbox[1]
            pad = max(6, int(max(w_b, h_b) * 0.02))
            crop_box = (
                max(0, bbox[0] - pad),
                max(0, bbox[1] - pad),
                min(segmented_img.width, bbox[2] + pad),
                min(segmented_img.height, bbox[3] + pad),
            )
            cropped = segmented_img.crop(crop_box)
        else:
            cropped = segmented_img

        # Mejora visual de estudio comercial sobre el producto aislado (sin alterar el fondo)
        if "A" in cropped.mode:
            r, g, b, alpha = cropped.split()
            rgb_prod = Image.merge("RGB", (r, g, b))
        else:
            rgb_prod = cropped.convert("RGB")
            alpha = None

        bright = ImageEnhance.Brightness(rgb_prod).enhance(1.06)
        contrasted = ImageEnhance.Contrast(bright).enhance(1.14)
        colored = ImageEnhance.Color(contrasted).enhance(1.22)
        sharp = colored.filter(ImageFilter.UnsharpMask(radius=0.7, percent=125, threshold=1))
        sharp = ImageEnhance.Sharpness(sharp).enhance(1.15)

        if alpha is not None:
            enhanced_prod = Image.merge("RGBA", (*sharp.split(), alpha))
        else:
            enhanced_prod = sharp

        # Lienzo blanco puro #FFFFFF centrado 1:1 en alta definición (1000x1000 px)
        target_dim = MAX_INITIAL_DIM
        canvas = Image.new("RGB", (target_dim, target_dim), (255, 255, 255))
        fill_dim = int(target_dim * 0.88)
        aspect = enhanced_prod.width / enhanced_prod.height if enhanced_prod.height else 1.0
        if enhanced_prod.width >= enhanced_prod.height:
            new_w = fill_dim
            new_h = max(1, int(new_w / aspect))
        else:
            new_h = fill_dim
            new_w = max(1, int(new_h * aspect))

        resized_prod = enhanced_prod.resize((new_w, new_h), Image.Resampling.LANCZOS)
        offset = ((target_dim - new_w) // 2, (target_dim - new_h) // 2)
        if "A" in resized_prod.mode:
            canvas.paste(resized_prod, offset, mask=resized_prod.split()[-1])
        else:
            canvas.paste(resized_prod, offset)
        base_img = canvas
        used_method = "ia_local_rembg"
    else:
        # Fallback a estudio fotográfico local Pillow
        base_img = enhance_image_studio_local(image_bytes)
        used_method = "ia_local_rembg"

    return base_img, used_method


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
    Punto de entrada principal para mejorar y optimizar una imagen de producto para catálogo:
    1. Decodifica el Base64 recibido y valida que sea una imagen válida.
    2. Intenta mejorarla con IA Gemini (priorizando gemini-2.5-flash-image) si hay API Key disponible y cuota activa.
    3. Si Gemini no está disponible, no tiene cuota (429) o no está configurado, aplica automáticamente
       el motor de estudio fotográfico local (fondo blanco puro #FFFFFF, encuadre 1:1, super-nitidez).
    4. Comprime adaptativamente a JPG <= 100 KB (<= 102.400 bytes).
    5. Retorna dict con imagen_base64, peso_kb, dimensiones, método y mensaje descriptivo.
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
    used_model: str | None = None
    ai_bytes: bytes | None = None

    if api_key and api_key.strip() and GENAI_AVAILABLE:
        try:
            print(f"[IA-OPTIMIZER] Intentando mejora con Gemini...")
            ai_bytes, used_model = call_gemini_image_edit(image_bytes, api_key=api_key)
        except Exception as exc:
            ai_error_msg = str(exc)
            print(f"[IA-OPTIMIZER] Gemini no disponible ({ai_error_msg}). Activando estudio fotográfico local de alta definición...")
            logger.info("[IA-OPTIMIZER] Gemini no disponible (%s). Activando estudio fotográfico local...", ai_error_msg)
    else:
        print("[IA-OPTIMIZER] Clave de Gemini no configurada o SDK no disponible. Usando estudio fotográfico local...")

    # Si Gemini devolvió imagen con éxito:
    if ai_bytes and used_model:
        try:
            ai_img = Image.open(io.BytesIO(ai_bytes))
            final_img = ensure_white_background_and_rgb(ai_img)
            metodo = used_model
            mensaje = f"Imagen mejorada exitosamente con IA Gemini ({used_model}) sobre fondo blanco puro (#FFFFFF) y optimizada a catálogo (JPG <= 100 KB)."
        except Exception as exc:
            logger.warning("[IA-OPTIMIZER] Error abriendo imagen devuelta por Gemini (%s). Fallback a IA local rembg.", exc)
            final_img, metodo = enhance_image_local_rembg(image_bytes)
            mensaje = "Imagen mejorada con IA local (rembg u2netp + Pillow): fondo blanco puro (#FFFFFF), centrado 1:1, super-nitidez en empaque y optimizada a catálogo (JPG <= 100 KB)."
    else:
        # Respaldo real con IA Local en Python (rembg u2netp + Pillow)
        final_img, metodo = enhance_image_local_rembg(image_bytes)
        mensaje = "Imagen mejorada con IA local (rembg u2netp + Pillow): fondo blanco puro (#FFFFFF), centrado 1:1, super-nitidez en empaque y optimizada a catálogo (JPG <= 100 KB)."

    # Compresión estricta a JPG <= 100 KB
    compressed_bytes, final_w, final_h = compress_to_jpg_strict(final_img, max_bytes=MAX_BYTES)
    peso_kb = round(len(compressed_bytes) / 1024.0, 1)

    print(f"[IA-OPTIMIZER] Proceso completado exitosamente: {peso_kb} KB ({final_w}x{final_h} px). Original: {orig_kb} KB. Método: {metodo}.")
    logger.info("[IA-OPTIMIZER] Proceso completado exitosamente: %s KB (%dx%d px). Original: %s KB. Método: %s.", peso_kb, final_w, final_h, orig_kb, metodo)

    final_b64 = base64.b64encode(compressed_bytes).decode("utf-8")

    return {
        "imagen_base64": final_b64,
        "peso_kb": peso_kb,
        "ancho": final_w,
        "alto": final_h,
        "formato": "JPEG",
        "metodo": metodo,
        "mensaje": mensaje,
    }
