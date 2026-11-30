"""Pruebas unitarias para el servicio y endpoint de mejora de imágenes con IA Gemini y Pillow."""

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
    call_gemini_image_edit,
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
    rgba_img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    rgb_result = ensure_white_background_and_rgb(rgba_img)

    assert rgb_result.mode == "RGB"
    assert rgb_result.getpixel((0, 0)) == (255, 255, 255)


def test_compress_to_jpg_strict_guarantees_under_100_kb():
    """Garantiza que la compresión adaptativa estricta NUNCA supere los 102.400 bytes (100 KB)."""
    large_img = Image.new("RGB", (1200, 1200), (240, 240, 240))
    for x in range(200, 1000, 30):
        for y in range(200, 1000, 30):
            large_img.putpixel((x, y), (x % 255, y % 255, 100))

    compressed_bytes, w, h = compress_to_jpg_strict(large_img, max_bytes=102_400)

    assert len(compressed_bytes) <= 102_400, f"Excedió 100 KB: {len(compressed_bytes)} bytes"
    assert w > 0 and h > 0

    verify_img = Image.open(io.BytesIO(compressed_bytes))
    assert verify_img.format == "JPEG"


def test_process_product_image_ai_studio_fallback_without_api_key():
    """Valida que si no hay API key configurada, use estudio fotográfico local de forma segura."""
    raw_b64 = make_test_image_base64(300, 300)

    with patch("app.services.image_optimizer_ia.get_gemini_api_key", return_value=None):
        result = process_product_image_ai(raw_b64)
        assert result["metodo"] == "estudio_fotografico_local"
        assert result["peso_kb"] <= 100.0
        assert "estudio fotográfico" in result["mensaje"]
        assert result["ancho"] > 0
        assert result["alto"] > 0


def test_process_product_image_ai_studio_fallback_on_gemini_error():
    """Valida que cuando Gemini falle (por ejemplo cuota 429), use estudio fotográfico local de alta definición."""
    raw_b64 = make_test_image_base64(400, 400)

    with patch("app.services.image_optimizer_ia.get_gemini_api_key", return_value="fake-api-key"), \
         patch("app.services.image_optimizer_ia.call_gemini_image_edit") as mock_gemini:
        mock_gemini.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED Quota exceeded")

        result = process_product_image_ai(raw_b64)
        assert result["metodo"] == "estudio_fotografico_local"
        assert result["peso_kb"] <= 100.0
        assert "estudio fotográfico" in result["mensaje"]


def test_process_product_image_ai_gemini_success():
    """Valida que cuando Gemini responda exitosamente, se retorne con el modelo exacto y <= 100 KB."""
    raw_b64 = make_test_image_base64(300, 300)
    ai_simulated_img = Image.new("RGB", (400, 400), (255, 255, 255))
    ai_buf = io.BytesIO()
    ai_simulated_img.save(ai_buf, format="JPEG")
    ai_bytes = ai_buf.getvalue()

    with patch("app.services.image_optimizer_ia.get_gemini_api_key", return_value="fake-api-key"), \
         patch("app.services.image_optimizer_ia.call_gemini_image_edit", return_value=(ai_bytes, "gemini-2.5-flash-image")):

        result = process_product_image_ai(raw_b64)

        assert result["metodo"] == "gemini (gemini-2.5-flash-image)"
        assert result["peso_kb"] <= 100.0
        assert "gemini-2.5-flash-image" in result["mensaje"]
        assert result["ancho"] > 0
        assert result["alto"] > 0


def test_endpoint_mejorar_imagen_success():
    """Valida el endpoint POST /api/productos/mejorar-imagen cuando Gemini responde con éxito."""
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)

    mock_admin = Usuario(
        nombre="Admin Test",
        correo="admin@tridente.cl",
        activo=True,
        rol=Rol(nombre="ADMINISTRADOR"),
    )
    app.dependency_overrides[get_current_admin] = lambda: mock_admin

    client = TestClient(app)

    raw_b64 = make_test_image_base64(200, 200)
    ai_simulated_img = Image.new("RGB", (400, 400), (255, 255, 255))
    ai_buf = io.BytesIO()
    ai_simulated_img.save(ai_buf, format="JPEG")
    ai_bytes = ai_buf.getvalue()

    with patch("app.services.image_optimizer_ia.get_gemini_api_key", return_value="fake-api-key"), \
         patch("app.services.image_optimizer_ia.call_gemini_image_edit", return_value=(ai_bytes, "gemini-2.5-flash-image")):

        response = client.post(
            "/api/productos/mejorar-imagen",
            json={"imagen_base64": raw_b64, "categoria_nombre": "CONFITES"},
        )

        assert response.status_code == 200, response.text
        data = response.json()
        assert "imagen_base64" in data
        assert data["peso_kb"] <= 100.0
        assert data["formato"] == "JPEG"
        assert data["metodo"] == "gemini (gemini-2.5-flash-image)"
        assert "gemini-2.5-flash-image" in data["mensaje"]
        assert data["ancho"] > 0
        assert data["alto"] > 0


def test_endpoint_mejorar_imagen_fallback_to_studio_on_gemini_error():
    """Valida que cuando Gemini falle con 429 cuota, el endpoint responda 200 con estudio_fotografico_local."""
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)

    mock_admin = Usuario(
        nombre="Admin Test",
        correo="admin@tridente.cl",
        activo=True,
        rol=Rol(nombre="ADMINISTRADOR"),
    )
    app.dependency_overrides[get_current_admin] = lambda: mock_admin

    client = TestClient(app)

    raw_b64 = make_test_image_base64(200, 200)

    with patch("app.services.image_optimizer_ia.get_gemini_api_key", return_value="fake-api-key"), \
         patch("app.services.image_optimizer_ia.call_gemini_image_edit") as mock_gemini:
        mock_gemini.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED Quota exceeded on free tier")

        response = client.post(
            "/api/productos/mejorar-imagen",
            json={"imagen_base64": raw_b64, "categoria_nombre": "CONFITES"},
        )

        assert response.status_code == 200, response.text
        data = response.json()
        assert data["metodo"] == "estudio_fotografico_local"
        assert data["peso_kb"] <= 100.0
        assert "estudio fotográfico" in data["mensaje"]


def test_call_gemini_image_edit_abort_immediately_on_429():
    """Valida que call_gemini_image_edit lance error de inmediato en 429 sin llamar a otros modelos."""
    calls = []
    mock_client = MagicMock()

    def mock_generate(model, contents, config):
        calls.append(model)
        raise Exception("429 RESOURCE_EXHAUSTED Quota exceeded")

    mock_client.models.generate_content.side_effect = mock_generate

    with patch("app.services.image_optimizer_ia.genai.Client", return_value=mock_client), \
         patch("app.services.image_optimizer_ia.GENAI_AVAILABLE", True):
        try:
            call_gemini_image_edit(b"fakebytes", api_key="fake-key")
            raise AssertionError("Debió fallar con 429")
        except RuntimeError as exc:
            assert "429" in str(exc)
            # Solo debió probar el primer modelo ("gemini-2.5-flash-image") y abortar inmediatamente
            assert len(calls) == 1
            assert calls[0] == "gemini-2.5-flash-image"


def test_call_gemini_image_edit_tries_next_on_404():
    """Valida que si el primer modelo da 404 NOT_FOUND, pruebe el siguiente candidato."""
    calls = []
    mock_client = MagicMock()

    mock_part = MagicMock()
    mock_part.inline_data.data = b"image_output"
    mock_part.inline_data.mime_type = "image/jpeg"
    mock_candidate = MagicMock()
    mock_candidate.content.parts = [mock_part]
    mock_resp = MagicMock()
    mock_resp.candidates = [mock_candidate]

    def mock_generate(model, contents, config):
        calls.append(model)
        if model == "gemini-2.5-flash-image":
            raise Exception("404 Model not found")
        return mock_resp

    mock_client.models.generate_content.side_effect = mock_generate

    with patch("app.services.image_optimizer_ia.genai.Client", return_value=mock_client), \
         patch("app.services.image_optimizer_ia.GENAI_AVAILABLE", True):
        out_bytes, model_used = call_gemini_image_edit(b"fakebytes", api_key="fake-key")
        assert out_bytes == b"image_output"
        assert model_used == "gemini-3.1-flash-image"
        assert len(calls) == 2


if __name__ == "__main__":
    print("Ejecutando pruebas unitarias de test_mejorar_imagen_ia...")
    test_clean_base64_string_with_and_without_prefix()
    print("PASS: test_clean_base64_string_with_and_without_prefix")
    test_clean_base64_string_empty_raises_error()
    print("PASS: test_clean_base64_string_empty_raises_error")
    test_ensure_white_background_and_rgb_with_alpha()
    print("PASS: test_ensure_white_background_and_rgb_with_alpha")
    test_compress_to_jpg_strict_guarantees_under_100_kb()
    print("PASS: test_compress_to_jpg_strict_guarantees_under_100_kb")
    test_process_product_image_ai_studio_fallback_without_api_key()
    print("PASS: test_process_product_image_ai_studio_fallback_without_api_key")
    test_process_product_image_ai_studio_fallback_on_gemini_error()
    print("PASS: test_process_product_image_ai_studio_fallback_on_gemini_error")
    test_process_product_image_ai_gemini_success()
    print("PASS: test_process_product_image_ai_gemini_success")
    test_endpoint_mejorar_imagen_success()
    print("PASS: test_endpoint_mejorar_imagen_success")
    test_endpoint_mejorar_imagen_fallback_to_studio_on_gemini_error()
    print("PASS: test_endpoint_mejorar_imagen_fallback_to_studio_on_gemini_error")
    test_call_gemini_image_edit_abort_immediately_on_429()
    print("PASS: test_call_gemini_image_edit_abort_immediately_on_429")
    test_call_gemini_image_edit_tries_next_on_404()
    print("PASS: test_call_gemini_image_edit_tries_next_on_404")
    print("¡TODAS LAS PRUEBAS (11/11) PASARON EXITOSAMENTE!")
