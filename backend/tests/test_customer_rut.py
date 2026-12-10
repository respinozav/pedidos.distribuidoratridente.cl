from uuid import uuid4

from pydantic import ValidationError

from app.schemas.dto import (
    CustomerCreate,
    CustomerOutput,
    CustomerUpdate,
    normalize_and_validate_rut,
)


def test_normalize_and_validate_rut_formats_correctly():
    # Con puntos y guion -> sin puntos y con guion
    assert normalize_and_validate_rut("76.599.560-4") == "76599560-4"
    assert normalize_and_validate_rut("76.632.099-6") == "76632099-6"
    # Sin puntos ni guion -> agrega guion
    assert normalize_and_validate_rut("765995604") == "76599560-4"
    # K minuscula -> K mayuscula (6000000-K -> 6*2 = 12, 12%11 = 1, 11-1 = 10 -> K)
    assert normalize_and_validate_rut(" 6.000.000-k ") == "6000000-K"
    assert normalize_and_validate_rut("6000000k") == "6000000-K"
    # RUT corto valido (usado por QA)
    assert normalize_and_validate_rut("2-7") == "2-7"
    # Opcional / vacio -> None
    assert normalize_and_validate_rut(None) is None
    assert normalize_and_validate_rut("   ") is None


def test_normalize_and_validate_rut_rejects_invalid_inputs():
    invalid_cases = [
        "76599560-5",      # DV incorrecto
        "6000000-0",       # DV incorrecto (espera K)
        "76-599-560-4",    # Multiples guiones
        "7659956-04",      # Guion mal ubicado
        "76599560-A",      # DV invalido
        "0-0",             # Cuerpo cero
        "abc-7",           # Letras en cuerpo
        "7",               # Sin cuerpo ni DV
    ]
    for bad in invalid_cases:
        try:
            normalize_and_validate_rut(bad)
            raise AssertionError(f"Se esperaba ValueError para RUT invalido: {bad!r}")
        except ValueError:
            pass


def test_customer_create_and_update_enforce_rut_format_without_breaking_output():
    created = CustomerCreate(
        rut=" 76.599.560-4 ",
        nombre="DISTRIBUIDORA LA PREVIA",
        correo="contacto@laprevials.cl",
        password="Password123!",
    )
    assert created.rut == "76599560-4"

    created_k = CustomerCreate(
        rut="6.000.000-k",
        nombre="Cliente K",
        correo="clientek@example.com",
        password="Password123!",
    )
    assert created_k.rut == "6000000-K"

    updated = CustomerUpdate(
        rut="76.632.099-6",
        nombre="Cliente Editado",
    )
    assert updated.rut == "76632099-6"

    for bad_rut in ("76.599.560-9", "6000000-1", "12-34-5"):
        try:
            CustomerCreate(
                rut=bad_rut,
                nombre="Invalido",
                correo="bad@example.com",
                password="Password123!",
            )
            raise AssertionError(f"CustomerCreate debio rechazar RUT invalido {bad_rut!r}")
        except ValidationError:
            pass

    # CustomerOutput no debe romperse con registros historicos heredados de BD
    legacy_out = CustomerOutput(
        id=uuid4(),
        rut="99999999-9",
        nombre="Cliente Historico",
        correo="legacy@example.com",
    )
    assert legacy_out.rut == "99999999-9"


if __name__ == "__main__":
    test_normalize_and_validate_rut_formats_correctly()
    test_normalize_and_validate_rut_rejects_invalid_inputs()
    test_customer_create_and_update_enforce_rut_format_without_breaking_output()
    print("TODOS LOS TESTS DE VALIDACION DE RUT PASARON EXITOSAMENTE!")
