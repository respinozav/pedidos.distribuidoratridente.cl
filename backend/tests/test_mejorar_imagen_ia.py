"""Pruebas unitarias para el servicio y endpoint de mejora de imágenes con IA (Gemini / Pillow)."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import base64
import io
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app.controllers.routes import router
from app.api.dependencies import get_current_admin
from app.models.entities import Rol, Usuario
from app.services.image_optimizer_ia import (
    clean_base64_string,
    compress_to_jpg_strict,
    ensure_white_background_and_rgb,
    process_product_image_ai,
)


def make_test_image_base64(width=300, height=300, color=(200, 40, 40), format="JPEG") -> str:
    """Crea una imagen de prueba y retorna su string Base64."""
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format=format)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def test_clean_base64_string_with_and_without_prefix():
    """Valida que clean_base64_string maneje correctamente prefijos data: y espacios."""
    raw = make_test_image_base64()
    with_prefix = f"data:image/jpeg;base64,{raw}"

    bytes1, prefix1 = clean_base64_string(raw)
    bytes2, prefix2 = clean_base64_string(with_prefix)

    assert bytes1 == bytes2
    assert prefix1 == ""
    assert "data:image/jpeg;base64," in prefix2


def test_clean_base64_string_empty_raises_error():
    """Valida que un string vacío o inválido lance ValueError."""
    try:
        clean_base64_string("")
        raise AssertionError("Debió lanzar ValueError")
    except ValueError:
        pass


def test_ensure_white_background_and_rgb_with_alpha():
    """Valida que una imagen con canal alfa sea compuesta sobre fondo blanco puro #FFFFFF."""
    # Crear imagen RGBA con un círculo y fondo transparente
    rgba_img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    # Esquina superior izquierda transparente -> Debe quedar (255, 255, 255)
    rgb_result = ensure_white_background_and_rgb(rgba_img)

    assert rgb_result.mode == "RGB"
    # El pixel transparente debe ser blanco puro
    assert rgb_result.getpixel((0, 0)) == (255, 255, 255)


def test_compress_to_jpg_strict_guarantees_under_100_kb():
    """Garantiza que la compresión adaptativa estricta NUNCA supere los 102.400 bytes (100 KB)."""
    # Crear imagen grande con textura
    large_img = Image.new("RGB", (1200, 1200), (240, 240, 240))
    for x in range(200, 1000, 30):
        for y in range(200, 1000, 30):
            large_img.putpixel((x, y), (x % 255, y % 255, 100))

    compressed_bytes, w, h = compress_to_jpg_strict(large_img, max_bytes=102_400)

    assert len(compressed_bytes) <= 102_400, f"Excedió 100 KB: {len(compressed_bytes)} bytes"
    assert w > 0 and h > 0

    # Verificar que el resultado sea un JPEG válido
    verify_img = Image.open(io.BytesIO(compressed_bytes))
    assert verify_img.format == "JPEG"


def test_process_product_image_ai_fallback_on_quota():
    """Valida que cuando Gemini falle o la cuota esté agotada, se use el fallback de estudio fotográfico."""
    raw_b64 = make_test_image_base64(400, 400)

    with patch("app.services.image_optimizer_ia.call_gemini_image_edit") as mock_gemini:
        mock_gemini.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED Quota exceeded")

        result = process_product_image_ai(raw_b64)

        assert result["metodo"] == "estudio_pillow"
        assert result["peso_kb"] <= 100.0
        assert result["ancho"] > 0
        assert result["alto"] > 0
        assert "imagen_base64" in result
        assert len(result["imagen_base64"]) > 0


def test_process_product_image_ai_gemini_success():
    """Valida que cuando Gemini responda exitosamente, se retorne con método gemini."""
    raw_b64 = make_test_image_base64(300, 300)
    ai_simulated_img = Image.new("RGB", (400, 400), (255, 255, 255))
    ai_buf = io.BytesIO()
    ai_simulated_img.save(ai_buf, format="JPEG")
    ai_bytes = ai_buf.getvalue()

    with patch("app.services.image_optimizer_ia.get_gemini_api_key", return_value="fake-api-key"), \
         patch("app.services.image_optimizer_ia.call_gemini_image_edit", return_value=ai_bytes):

        result = process_product_image_ai(raw_b64)

        assert result["metodo"] == "gemini"
        assert result["peso_kb"] <= 100.0
        assert "IA Gemini" in result["mensaje"]


def test_endpoint_mejorar_imagen():
    """Valida el endpoint POST /api/productos/mejorar-imagen usando TestClient de FastAPI."""
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)

    # Mock del usuario admin para autenticación
    mock_admin = Usuario(
        nombre="Admin Test",
        correo="admin@tridente.cl",
        activo=True,
        rol=Rol(nombre="ADMINISTRADOR"),
    )
    app.dependency_overrides[get_current_admin] = lambda: mock_admin

    client = TestClient(app)

    raw_b64 = make_test_image_base64(200, 200)
    response = client.post(
        "/api/productos/mejorar-imagen",
        json={"imagen_base64": raw_b64, "categoria_nombre": "CONFITES"},
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert "imagen_base64" in data
    assert data["peso_kb"] <= 100.0
    assert data["formato"] == "JPEG"
    assert data["ancho"] > 0
    assert data["alto"] > 0


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    print("Running test_clean_base64_string_with_and_without_prefix...")
    test_clean_base64_string_with_and_without_prefix()
    print("PASS")

    print("Running test_clean_base64_string_empty_raises_error...")
    test_clean_base64_string_empty_raises_error()
    print("PASS")

    print("Running test_ensure_white_background_and_rgb_with_alpha...")
    test_ensure_white_background_and_rgb_with_alpha()
    print("PASS")

    print("Running test_compress_to_jpg_strict_guarantees_under_100_kb...")
    test_compress_to_jpg_strict_guarantees_under_100_kb()
    print("PASS")

    print("Running test_process_product_image_ai_fallback_on_quota...")
    test_process_product_image_ai_fallback_on_quota()
    print("PASS")

    print("Running test_process_product_image_ai_gemini_success...")
    test_process_product_image_ai_gemini_success()
    print("PASS")

    print("Running test_endpoint_mejorar_imagen...")
    test_endpoint_mejorar_imagen()
    print("PASS")

    print(">>> ALL IMAGE OPTIMIZER TESTS PASSED SUCCESSFULLY! <<<")

