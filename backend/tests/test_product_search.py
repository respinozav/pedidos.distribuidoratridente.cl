from decimal import Decimal
from pathlib import Path
import sys
import uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.controllers.routes import list_admin_products, list_products
from app.models.entities import Base, Categoria, Producto, Usuario


def setup_in_memory_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine, tables=[Categoria.__table__, Producto.__table__])
    session = Session(engine)

    cat = Categoria(id=uuid.uuid4(), nombre="CONFITES", activo=True, orden=1)
    session.add(cat)

    p1 = Producto(
        id=uuid.uuid4(),
        categoria_id=cat.id,
        codigo="779",
        nombre="ALFAJOR BON O BON BLANCO",
        precio=Decimal("650"),
        cantidad=100,
        activo=True,
    )
    p2 = Producto(
        id=uuid.uuid4(),
        categoria_id=cat.id,
        codigo="840",
        nombre="DETERGENTE LIQUIDO 3L",
        precio=Decimal("4990"),
        cantidad=50,
        activo=True,
    )
    p3 = Producto(
        id=uuid.uuid4(),
        categoria_id=cat.id,
        codigo="TRID-99",
        nombre="BEBIDA COCA COLA 1.5L",
        precio=Decimal("1500"),
        cantidad=30,
        activo=True,
    )
    session.add_all([p1, p2, p3])
    session.commit()
    return session


def test_list_admin_products_search_by_name():
    session = setup_in_memory_db()
    admin = Usuario(id=uuid.uuid4(), nombre="Admin", activo=True)

    res = list_admin_products(database=session, _=admin, search="bon o bon", page=1, page_size=10)
    assert res.total == 1
    assert res.items[0].codigo == "779"
    assert res.items[0].nombre == "ALFAJOR BON O BON BLANCO"
    print("  [OK] test_list_admin_products_search_by_name")


def test_list_admin_products_search_by_code():
    session = setup_in_memory_db()
    admin = Usuario(id=uuid.uuid4(), nombre="Admin", activo=True)

    # Búsqueda exacta por código
    res = list_admin_products(database=session, _=admin, search="779", page=1, page_size=10)
    assert res.total == 1
    assert res.items[0].codigo == "779"

    # Búsqueda parcial por código con espacios
    res_partial = list_admin_products(database=session, _=admin, search="  84  ", page=1, page_size=10)
    assert res_partial.total == 1
    assert res_partial.items[0].codigo == "840"

    # Búsqueda alfanumérica por código
    res_sku = list_admin_products(database=session, _=admin, search="TRID", page=1, page_size=10)
    assert res_sku.total == 1
    assert res_sku.items[0].codigo == "TRID-99"
    print("  [OK] test_list_admin_products_search_by_code")


def test_list_products_search_by_name_and_code():
    session = setup_in_memory_db()

    # Búsqueda por nombre en catálogo público
    res_name = list_products(database=session, search="COCA", page=1, page_size=10)
    assert res_name.total == 1
    assert res_name.items[0].codigo == "TRID-99"

    # Búsqueda por código en catálogo público
    res_code = list_products(database=session, search="840", page=1, page_size=10)
    assert res_code.total == 1
    assert res_code.items[0].codigo == "840"
    assert res_code.items[0].nombre == "DETERGENTE LIQUIDO 3L"
    print("  [OK] test_list_products_search_by_name_and_code")


def test_search_non_matching_returns_empty():
    session = setup_in_memory_db()
    admin = Usuario(id=uuid.uuid4(), nombre="Admin", activo=True)

    res = list_admin_products(database=session, _=admin, search="INEXISTENTE_XYZ_999", page=1, page_size=10)
    assert res.total == 0
    assert len(res.items) == 0
    print("  [OK] test_search_non_matching_returns_empty")


if __name__ == "__main__":
    print("\nIniciando pruebas de búsqueda de productos por nombre y código:")
    test_list_admin_products_search_by_name()
    test_list_admin_products_search_by_code()
    test_list_products_search_by_name_and_code()
    test_search_non_matching_returns_empty()
    print("\n¡TODAS LAS PRUEBAS DE BUSQUEDA POR NOMBRE Y CODIGO PASARON CON EXITO!\n")
