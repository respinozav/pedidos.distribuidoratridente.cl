from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from sqlalchemy import Column, MetaData, String, Table, create_engine
from sqlalchemy.orm import Session, registry

from app.controllers.routes import (
    add_customer_profile_address,
    create_customer,
    update_address,
    update_customer,
    update_customer_profile,
    update_customer_profile_address,
)
from app.models.entities import Cliente, Direccion
from app.schemas.dto import AddressInput, CustomerCreate, CustomerProfileUpdate, CustomerUpdate
import app.services.defontana_service as df_mod  # noqa: F401 - registra listeners SQLAlchemy


def _make_sqlite_cliente_session():
    engine = create_engine("sqlite:///:memory:")
    mapper_registry = registry(metadata=MetaData())
    clientes_tbl = Table(
        "clientes_hook_test",
        mapper_registry.metadata,
        Column("id", String(36), primary_key=True),
        Column("rut", String(20), nullable=True),
        Column("nombre", String(180), nullable=True),
        Column("correo", String(255), nullable=True),
        Column("celular", String(30), nullable=True),
        Column("vendedor_id", String(36), nullable=True),
        Column("eliminado_at", String(30), nullable=True),
    )

    class ClienteStub:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    ClienteStub.__name__ = "Cliente"
    mapper_registry.map_imperatively(ClienteStub, clientes_tbl)
    mapper_registry.metadata.create_all(engine)
    return engine, ClienteStub


def test_sqlalchemy_hooks_sync_cliente_create_update_and_ignore_rollback() -> None:
    engine, ClienteStub = _make_sqlite_cliente_session()
    calls = []

    def fake_sync(self, cliente, direccion=None, *, action="SINCRONIZAR_CLIENTE", session_hint=None):
        calls.append((cliente.rut, cliente.nombre, cliente.correo, action))
        return True, None

    with patch.object(df_mod.DefontanaService, "sync_client", fake_sync):
        with Session(engine) as db:
            cli = ClienteStub(
                id=str(uuid4()),
                rut="2-7",
                nombre="Cliente QA",
                correo="qa27@example.com",
                celular=None,
                vendedor_id=None,
                eliminado_at=None,
            )
            db.add(cli)
            db.commit()
            assert calls == [("2-7", "Cliente QA", "qa27@example.com", "CREAR_CLIENTE")]

            # Cambio irrelevante (vendedor_id) NO dispara Defontana
            calls.clear()
            cli.vendedor_id = str(uuid4())
            db.commit()
            assert calls == []

            # Cambio relevante (nombre/correo) SÍ dispara ACTUALIZAR_CLIENTE
            cli.nombre = "Cliente QA Editado"
            db.commit()
            assert calls == [("2-7", "Cliente QA Editado", "qa27@example.com", "ACTUALIZAR_CLIENTE")]

            # Rollback NO dispara Defontana
            calls.clear()
            cli2 = ClienteStub(
                id=str(uuid4()),
                rut="3-5",
                nombre="Cliente Rollback",
                correo="rb@example.com",
                celular=None,
                vendedor_id=None,
                eliminado_at=None,
            )
            db.add(cli2)
            db.flush()
            db.rollback()
            assert calls == []


def test_create_and_update_customer_endpoints_commit_cleanly() -> None:
    mock_db = MagicMock()
    admin = SimpleNamespace(id=uuid4(), nombre="QA Admin")
    payload = CustomerCreate(
        rut="2-7",
        nombre="Cliente QA",
        correo="qa27@example.com",
        password="Password123!",
    )

    with patch("app.controllers.routes.Repository") as mock_repo:
        created_entity = Cliente(id=uuid4(), rut="2-7", nombre="Cliente QA", correo="qa27@example.com")
        mock_repo.return_value.add.return_value = created_entity

        res = create_customer(payload=payload, database=mock_db, _=admin)
        assert res is created_entity
        mock_db.commit.assert_called_once()

    customer_id = uuid4()
    entity = Cliente(id=customer_id, rut="2-7", nombre="Cliente QA", correo="qa27@example.com")
    mock_db2 = MagicMock()
    with patch("app.controllers.routes.Repository") as mock_repo:
        mock_repo.return_value.get.return_value = entity
        res2 = update_customer(
            customer_id=customer_id,
            payload=CustomerUpdate(rut="2-7", nombre="Cliente QA 2", correo="qa27@example.com"),
            database=mock_db2,
            _=admin,
        )
        assert res2 is entity
        mock_db2.commit.assert_called_once()


def test_update_address_and_profile_addresses_trigger_defontana_sync() -> None:
    customer_id = uuid4()
    address_id = uuid4()
    customer = Cliente(id=customer_id, rut="2-7", nombre="Cliente QA", correo="qa27@example.com")
    address = Direccion(id=address_id, cliente_id=customer_id, direccion="Calle Nueva 123", comuna="Providencia", principal=True, activo=True)
    admin = SimpleNamespace(id=uuid4(), nombre="QA Admin")

    mock_db2 = MagicMock()
    mock_db2.get.side_effect = [address, customer]
    mock_db2.scalars.return_value = [address]

    with patch("app.controllers.routes.Repository"), \
         patch("app.controllers.routes.DefontanaService") as mock_df_cls:
        update_address(
            customer_id=customer_id,
            address_id=address_id,
            payload=AddressInput(direccion="Calle Actualizada 456", comuna="Las Condes", principal=True, activo=True),
            database=mock_db2,
            _=admin,
        )
        mock_df_cls.return_value.sync_client.assert_called_once_with(
            customer,
            address,
            action="ACTUALIZAR_DIRECCION",
            session_hint=mock_db2,
        )

    mock_db_add = MagicMock()
    mock_db_add.scalars.return_value = []
    with patch("app.controllers.routes.Repository") as mock_repo, \
         patch("app.controllers.routes.DefontanaService") as mock_df_cls:
        mock_repo.return_value.add.return_value = address
        add_customer_profile_address(
            payload=AddressInput(direccion="Av. Perfil 789", comuna="Ñuñoa", principal=True, activo=True),
            database=mock_db_add,
            current_customer=customer,
        )
        mock_df_cls.return_value.sync_client.assert_called_once_with(
            customer,
            address,
            action="SINCRONIZAR_DIRECCION",
            session_hint=mock_db_add,
        )

    mock_db_upd = MagicMock()
    mock_db_upd.get.return_value = address
    mock_db_upd.scalars.return_value = [address]
    with patch("app.controllers.routes.Repository"), \
         patch("app.controllers.routes.DefontanaService") as mock_df_cls:
        update_customer_profile_address(
            address_id=address_id,
            payload=AddressInput(direccion="Av. Perfil Mod 790", comuna="Ñuñoa", principal=True, activo=True),
            database=mock_db_upd,
            current_customer=customer,
        )
        mock_df_cls.return_value.sync_client.assert_called_once_with(
            customer,
            address,
            action="ACTUALIZAR_DIRECCION",
            session_hint=mock_db_upd,
        )

    mock_db_prof = MagicMock()
    mock_db_prof.scalar.return_value = customer
    update_customer_profile(
        payload=CustomerProfileUpdate(nombre="Cliente Perfil", celular="+56911112222"),
        database=mock_db_prof,
        current_customer=customer,
    )
    mock_db_prof.commit.assert_called_once()


if __name__ == "__main__":
    test_sqlalchemy_hooks_sync_cliente_create_update_and_ignore_rollback()
    test_create_and_update_customer_endpoints_commit_cleanly()
    test_update_address_and_profile_addresses_trigger_defontana_sync()
    print("ALL CUSTOMER DEFONTANA SYNC TESTS PASSED")
