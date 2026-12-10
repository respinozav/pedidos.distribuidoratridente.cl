from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from app.controllers.routes import (
    add_address,
    add_customer_profile_address,
    create_customer,
    update_address,
    update_customer,
    update_customer_profile,
    update_customer_profile_address,
)
from app.models.entities import Cliente, Direccion
from app.schemas.dto import AddressInput, CustomerCreate, CustomerProfileUpdate, CustomerUpdate


def test_create_customer_triggers_defontana_sync_with_rut_2_7() -> None:
    mock_db = MagicMock()
    admin = SimpleNamespace(id=uuid4(), nombre="QA Admin")
    payload = CustomerCreate(
        rut="2-7",
        nombre="Cliente QA",
        correo="qa27@example.com",
        password="Password123!",
    )

    with patch("app.controllers.routes.Repository") as mock_repo, \
         patch("app.controllers.routes.DefontanaService") as mock_df_cls:
        created_entity = Cliente(id=uuid4(), rut="2-7", nombre="Cliente QA", correo="qa27@example.com")
        mock_repo.return_value.add.return_value = created_entity

        res = create_customer(payload=payload, database=mock_db, _=admin)

        assert res is created_entity
        mock_db.commit.assert_called_once()
        mock_df_cls.return_value.sync_client.assert_called_once_with(
            created_entity,
            action="CREAR_CLIENTE",
            session_hint=mock_db,
        )


def test_update_customer_triggers_defontana_sync() -> None:
    customer_id = uuid4()
    entity = Cliente(id=customer_id, rut="2-7", nombre="Cliente QA", correo="qa27@example.com")
    principal_addr = Direccion(id=uuid4(), cliente_id=customer_id, direccion="Av. Central 100", comuna="Santiago", principal=True, activo=True)
    mock_db = MagicMock()
    mock_db.scalar.return_value = principal_addr
    admin = SimpleNamespace(id=uuid4(), nombre="QA Admin")
    payload = CustomerUpdate(rut="2-7", nombre="Cliente QA Editado", correo="qa27@example.com")

    with patch("app.controllers.routes.Repository") as mock_repo, \
         patch("app.controllers.routes.DefontanaService") as mock_df_cls:
        mock_repo.return_value.get.return_value = entity

        res = update_customer(customer_id=customer_id, payload=payload, database=mock_db, _=admin)

        assert res is entity
        mock_db.commit.assert_called_once()
        mock_df_cls.return_value.sync_client.assert_called_once_with(
            entity,
            principal_addr,
            action="ACTUALIZAR_CLIENTE",
            session_hint=mock_db,
        )


def test_address_create_and_update_trigger_defontana_sync() -> None:
    customer_id = uuid4()
    address_id = uuid4()
    customer = Cliente(id=customer_id, rut="2-7", nombre="Cliente QA", correo="qa27@example.com")
    address = Direccion(id=address_id, cliente_id=customer_id, direccion="Calle Nueva 123", comuna="Providencia", principal=True, activo=True)

    mock_db = MagicMock()
    mock_db.get.return_value = customer
    mock_db.scalars.return_value = []
    admin = SimpleNamespace(id=uuid4(), nombre="QA Admin")

    with patch("app.controllers.routes.Repository") as mock_repo, \
         patch("app.controllers.routes.DefontanaService") as mock_df_cls:
        mock_repo.return_value.add.return_value = address
        add_address(
            customer_id=customer_id,
            payload=AddressInput(direccion="Calle Nueva 123", comuna="Providencia", principal=True, activo=True),
            database=mock_db,
            _=admin,
        )
        mock_df_cls.return_value.sync_client.assert_called_once_with(
            customer,
            address,
            action="SINCRONIZAR_DIRECCION",
            session_hint=mock_db,
        )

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


def test_customer_profile_and_profile_addresses_trigger_defontana_sync() -> None:
    customer_id = uuid4()
    address_id = uuid4()
    customer = Cliente(id=customer_id, rut="2-7", nombre="Cliente QA", correo="qa27@example.com")
    address = Direccion(id=address_id, cliente_id=customer_id, direccion="Av. Perfil 789", comuna="Ñuñoa", principal=True, activo=True)

    mock_db = MagicMock()
    mock_db.scalar.side_effect = [address, customer]

    with patch("app.controllers.routes.DefontanaService") as mock_df_cls:
        update_customer_profile(
            payload=CustomerProfileUpdate(nombre="Cliente QA Perfil", celular="+56911112222"),
            database=mock_db,
            current_customer=customer,
        )
        mock_df_cls.return_value.sync_client.assert_called_once_with(
            customer,
            address,
            action="ACTUALIZAR_CLIENTE",
            session_hint=mock_db,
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


if __name__ == "__main__":
    test_create_customer_triggers_defontana_sync_with_rut_2_7()
    test_update_customer_triggers_defontana_sync()
    test_address_create_and_update_trigger_defontana_sync()
    test_customer_profile_and_profile_addresses_trigger_defontana_sync()
    print("ALL CUSTOMER DEFONTANA SYNC TESTS PASSED")
