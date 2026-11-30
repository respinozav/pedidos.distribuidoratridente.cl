from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi import HTTPException

from app.controllers.routes import create_product
from app.models.entities import Categoria, Usuario
from app.schemas.dto import ProductInput
from app.services.defontana_service import DefontanaService


def test_create_product_endpoint_without_code_gets_assigned_code_from_defontana():
    """Valida que al crear un producto sin código, el sistema calcula el siguiente correlativo, lo envía a Defontana y se persiste localmente si es aceptado."""
    fake_category_id = uuid4()
    fake_cat = Categoria(id=fake_category_id, nombre="BEBIDAS", activo=True)
    fake_admin = Usuario(id=uuid4(), nombre="Admin", activo=True)

    mock_db = MagicMock()
    # 1. database.scalar(select(Categoria)) -> fake_cat
    # 2. get_next_product_code:
    #    database.scalars(select(Producto.codigo)).all() -> ["714"]
    #    database.scalar(select(Producto.id).where(Producto.codigo == '715')) -> None (libre)
    # 3. duplicate_assigned check:
    #    database.scalar(select(Producto.id).where(Producto.codigo == '715')) -> None
    mock_db.scalars.return_value.all.return_value = ["714"]
    mock_db.scalar.side_effect = [
        fake_cat,  # Categoría encontrada
        None,      # No colisión local con '715' en get_next_product_code
        None,      # No colisión local previa a persistir
    ]

    payload = ProductInput(
        codigo=None,  # El usuario NO ingresa código
        nombre="BEBIDA COLA 500ML",
        categoria_id=fake_category_id,
        precio=Decimal("1500"),
        cantidad=24,
        activo=True,
        afecto=True,
    )

    with patch("app.controllers.routes.DefontanaService") as MockDefontanaService, \
         patch("app.controllers.routes.Repository") as MockRepo, \
         patch("app.controllers.routes.invalidate_catalog_cache"), \
         patch("app.controllers.routes.procesar_avisos_stock_disponible"):

        mock_instance = MockDefontanaService.return_value
        mock_instance.is_configured.return_value = True
        mock_instance.resolve_product.return_value = None  # Código '715' libre en Defontana
        # Defontana responde exitosamente confirmando el código '715'
        mock_instance.create_product.return_value = (True, "715", None)
        MockRepo.return_value.add.side_effect = lambda entity: entity

        created = create_product(payload=payload, database=mock_db, _=fake_admin)

        # 1. Verifica que se invocó create_product en Defontana con el código correlativo 715
        mock_instance.create_product.assert_called_once_with(
            name="BEBIDA COLA 500ML",
            price=Decimal("1500"),
            category_name="BEBIDAS",
            code="715",
        )
        # 2. Verifica que se persistió en la BD local con el código 715 tras aprobación de Defontana
        mock_db.commit.assert_called_once()
        assert created.codigo == "715"
        assert created.precio == Decimal("1500")

    print("  [OK] test_create_product_endpoint_without_code_gets_assigned_code_from_defontana")


def test_create_product_endpoint_blocks_save_when_defontana_rejects():
    """Valida que si Defontana rechaza la creación o falla, no se toca la BD local y se lanza 400."""
    fake_category_id = uuid4()
    fake_cat = Categoria(id=fake_category_id, nombre="BEBIDAS", activo=True)
    fake_admin = Usuario(id=uuid4(), nombre="Admin", activo=True)

    mock_db = MagicMock()
    mock_db.scalars.return_value.all.return_value = ["714"]
    mock_db.scalar.side_effect = [
        fake_cat,  # Categoría encontrada
        None,      # No colisión local con '715'
    ]

    payload = ProductInput(
        codigo=None,
        nombre="BEBIDA NARANJA 500ML",
        categoria_id=fake_category_id,
        precio=Decimal("1600"),
        cantidad=12,
        activo=True,
        afecto=True,
    )

    with patch("app.controllers.routes.DefontanaService") as MockDefontanaService, \
         patch("app.controllers.routes.Repository") as MockRepo:

        mock_instance = MockDefontanaService.return_value
        mock_instance.is_configured.return_value = True
        mock_instance.resolve_product.return_value = None
        mock_instance.create_product.return_value = (False, None, "Categoría rechazada por ERP Defontana")

        # Debe lanzar HTTPException 400 y NO guardar nada en la BD
        failed = False
        try:
            create_product(payload=payload, database=mock_db, _=fake_admin)
        except HTTPException as exc:
            failed = True
            assert exc.status_code == 400
            assert "Categoría rechazada por ERP Defontana" in exc.detail
            mock_db.commit.assert_not_called()
            MockRepo.return_value.add.assert_not_called()

        assert failed, "Debió haber lanzado HTTPException por rechazo de Defontana"

    print("  [OK] test_create_product_endpoint_blocks_save_when_defontana_rejects")


def test_create_product_endpoint_local_dev_fallback_without_defontana():
    """Valida que en ambiente local sin Defontana configurado, genera el siguiente correlativo numérico sin bloquear."""
    fake_category_id = uuid4()
    fake_cat = Categoria(id=fake_category_id, nombre="CONFITES", activo=True)
    fake_admin = Usuario(id=uuid4(), nombre="Admin", activo=True)

    mock_db = MagicMock()
    mock_db.scalars.return_value.all.return_value = ["5"]
    mock_db.scalar.side_effect = [
        fake_cat,  # Categoría encontrada
        None,      # No colisión local con '6'
        None,      # duplicate check
    ]

    payload = ProductInput(
        codigo=None,
        nombre="CHOCOLATE DE PRUEBA LOCAL",
        categoria_id=fake_category_id,
        precio=Decimal("800"),
        cantidad=10,
        activo=True,
        afecto=True,
    )

    with patch("app.controllers.routes.DefontanaService") as MockDefontanaService, \
         patch("app.controllers.routes.Repository") as MockRepo, \
         patch("app.controllers.routes.invalidate_catalog_cache"), \
         patch("app.controllers.routes.procesar_avisos_stock_disponible"):

        mock_instance = MockDefontanaService.return_value
        mock_instance.is_configured.return_value = False
        MockRepo.return_value.add.side_effect = lambda entity: entity

        created = create_product(payload=payload, database=mock_db, _=fake_admin)

        mock_instance.create_product.assert_not_called()
        mock_db.commit.assert_called_once()
        assert created.codigo == "6"
        assert created.nombre == "CHOCOLATE DE PRUEBA LOCAL"

    print("  [OK] test_create_product_endpoint_local_dev_fallback_without_defontana")


def test_defontana_service_create_product_sends_assigned_code_and_extracts_response():
    """Valida que DefontanaService.create_product envíe el código en el payload requerido por Articulo_sale_saveProduct."""
    service = DefontanaService()
    captured_payload = {}

    def mock_save_product(payload):
        nonlocal captured_payload
        captured_payload = payload
        return {"success": True, "code": "840", "message": "Producto creado con éxito"}

    with patch.object(service, "is_configured", return_value=True), \
         patch.object(service, "_find_category_id", return_value=42), \
         patch.object(service, "save_product", side_effect=mock_save_product):

        ok, assigned_code, err = service.create_product(
            name="DETERGENTE LIQUIDO 3L",
            price=Decimal("4990"),
            category_name="LIMPIEZA",
            code="840",
        )

        assert ok is True
        assert assigned_code == "840"
        assert err is None
        assert captured_payload["code"] == "840"  # Código presente en payload para evitar excepción de EF Core
        assert captured_payload["name"] == "DETERGENTE LIQUIDO 3L"
        assert captured_payload["price"] == 4990.0
        assert captured_payload["unit"] == "UN"
        assert captured_payload["category"] == "LIMPIEZA"  # Categoría en string para Defontana ERP
        assert captured_payload["categoryName"] == "LIMPIEZA"
        assert captured_payload["categoria"] == "LIMPIEZA"
        assert captured_payload["categoryID"] == 42
        assert captured_payload["isService"] is False
        assert captured_payload["usaLotes"] is False

    print("  [OK] test_defontana_service_create_product_sends_assigned_code_and_extracts_response")


def test_get_next_product_code_ignores_high_barcodes():
    """Valida que get_next_product_code ignore códigos EAN/barra (> 1.000.000) y continúe la secuencia correlativa normal."""
    from app.controllers.routes import get_next_product_code

    mock_db = MagicMock()
    # Simular que en la BD existen códigos normales (20, 715) y códigos de barra (14020211, 780123456789)
    mock_db.scalars.return_value.all.return_value = ["20", "714", "715", "14020211", "780123456789"]
    mock_db.scalar.return_value = None  # No hay colisión local con '716'

    next_code = get_next_product_code(mock_db, defontana_service=None)
    assert next_code == "716", f"Esperado 716 pero obtuvo {next_code} (no debe saltar a 14020212 por código de barra)"
    print("  [OK] test_get_next_product_code_ignores_high_barcodes")


def test_defontana_service_create_product_fails_on_connection_error():
    """Valida regla de cero tolerancia: ante fallo de conexión/auth con Defontana, create_product reporta error y no enmascara."""
    service = DefontanaService()
    with patch.object(service, "is_configured", return_value=True), \
         patch.object(service, "save_product", side_effect=Exception("Login failed: invalid password")):
        ok, assigned_code, err = service.create_product(
            name="TEST CONEXION FALLIDA",
            price=Decimal("1000"),
            category_name="CONFITES",
            code="716",
        )
        assert ok is False
        assert assigned_code is None
        assert "Login failed" in err
    print("  [OK] test_defontana_service_create_product_fails_on_connection_error")


def test_defontana_service_create_product_requires_code():
    """Valida que DefontanaService.create_product exija código para evitar fallo de tracking en el ERP."""
    service = DefontanaService()
    with patch.object(service, "is_configured", return_value=True):
        ok, assigned_code, err = service.create_product(
            name="PRODUCTO SIN CODIGO",
            price=Decimal("1000"),
            category_name="CONFITES",
            code=None,
        )
        assert ok is False
        assert assigned_code is None
        assert "requiere un código" in err

    print("  [OK] test_defontana_service_create_product_requires_code")


def test_defontana_service_create_product_handles_rejection():
    """Valida que DefontanaService.create_product reporte adecuadamente si Defontana rechaza la creación."""
    service = DefontanaService()

    def mock_save_product(payload):
        return {"success": False, "message": "Categoría no válida o bloqueada"}

    with patch.object(service, "is_configured", return_value=True), \
         patch.object(service, "_find_category_id", return_value=99), \
         patch.object(service, "save_product", side_effect=mock_save_product):

        ok, assigned_code, err = service.create_product(
            name="PRODUCTO RECHAZADO",
            price=Decimal("1000"),
            category_name="ERROR",
            code="999",
        )

        assert ok is False
        assert assigned_code is None
        assert "Categoría no válida o bloqueada" in err

    print("  [OK] test_defontana_service_create_product_handles_rejection")


if __name__ == "__main__":
    print("\nIniciando pruebas de creación de productos gobernada por Defontana:")
    test_create_product_endpoint_without_code_gets_assigned_code_from_defontana()
    test_create_product_endpoint_blocks_save_when_defontana_rejects()
    test_create_product_endpoint_local_dev_fallback_without_defontana()
    test_defontana_service_create_product_sends_assigned_code_and_extracts_response()
    test_defontana_service_create_product_requires_code()
    test_defontana_service_create_product_handles_rejection()
    test_get_next_product_code_ignores_high_barcodes()
    test_defontana_service_create_product_fails_on_connection_error()
    print("\n¡TODAS LAS PRUEBAS DE CREACION DE PRODUCTO GOBERNADA POR DEFONTANA PASARON CON EXITO!\n")
