from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app.api.endpoints.prospectos_camila import (
    get_configuracion_prospectos_camila,
    unsubscribe_prospecto_camila,
    update_configuracion_prospectos_camila,
)
from app.core.database import SessionLocal, engine
from app.models.entities import (
    CamilaLog,
    Cliente,
    ConfiguracionProspectosCamila,
    LogCorreoProspecto,
    ProspectoCamilaPreferencia,
)
from app.schemas.prospectos_camila import ConfiguracionProspectosCamilaUpdate
from app.services.prospectos_camila import (
    listar_prospectos_camila,
    procesar_correos_prospectos_camila,
)


def _ensure_tables() -> None:
    ConfiguracionProspectosCamila.__table__.create(bind=engine, checkfirst=True)
    ProspectoCamilaPreferencia.__table__.create(bind=engine, checkfirst=True)
    LogCorreoProspecto.__table__.create(bind=engine, checkfirst=True)


def test_prospectos_camila_config_job_and_unsubscribe() -> None:
    _ensure_tables()
    db = SessionLocal()
    marker = uuid4().hex[:8]
    created_camila_ids = []
    created_client_ids = []
    created_pref_emails = []
    orig_cfg = None

    try:
        admin = SimpleNamespace(id=uuid4(), nombre="Admin Test")

        # Guardar estado previo de config si existía
        existing_cfg = db.get(ConfiguracionProspectosCamila, 1)
        if existing_cfg:
            orig_cfg = {
                "hora_envio": existing_cfg.hora_envio,
                "dia_semana": existing_cfg.dia_semana,
                "asunto_invitacion": existing_cfg.asunto_invitacion,
                "plantilla_invitacion": existing_cfg.plantilla_invitacion,
                "activo": existing_cfg.activo,
            }
            db.delete(existing_cfg)
            db.commit()

        # 1. Defaults: jueves (3) a las 09:00:00, activo=True
        cfg = get_configuracion_prospectos_camila(db, admin)
        assert cfg.dia_semana == 3
        assert cfg.hora_envio.strftime("%H:%M:%S") == "09:00:00"
        assert cfg.activo is True
        assert "Distribuidora Tridente" in cfg.asunto_invitacion

        # 2. Actualización de día, hora y plantilla
        updated_cfg = update_configuracion_prospectos_camila(
            ConfiguracionProspectosCamilaUpdate(dia_semana=4, hora_envio="11:30"),
            db,
            admin,
        )
        assert updated_cfg.dia_semana == 4
        assert updated_cfg.hora_envio.strftime("%H:%M:%S") == "11:30:00"

        # 3. Crear datos de prueba: 1 prospecto elegible, 1 prospecto que ya es cliente, 1 sin correo
        email_elegible = f"prospecto_{marker}@example.com"
        email_cliente = f"yacliente_{marker}@example.com"
        created_pref_emails.extend([email_elegible, email_cliente])

        c_elegible = CamilaLog(
            id=uuid4(),
            razon_social=f"Almacén {marker}",
            correo=email_elegible,
            whatsapp="+56911112222",
            estado="COMPLETADA",
        )
        c_ya_cliente = CamilaLog(
            id=uuid4(),
            razon_social=f"Cliente Existente {marker}",
            correo=email_cliente,
            whatsapp="+56933334444",
            estado="COMPLETADA",
        )
        c_sin_correo = CamilaLog(
            id=uuid4(),
            razon_social=f"Solo Wsp {marker}",
            correo=None,
            whatsapp="+56955556666",
            estado="COMPLETADA",
        )
        db.add_all([c_elegible, c_ya_cliente, c_sin_correo])
        created_camila_ids.extend([c_elegible.id, c_ya_cliente.id, c_sin_correo.id])

        cli = Cliente(
            id=uuid4(),
            rut=f"99.{marker[:3]}.111-K",
            nombre=f"Cliente Existente {marker}",
            correo=email_cliente,
            password_hash="hashed",
            activo=True,
        )
        db.add(cli)
        created_client_ids.append(cli.id)
        db.commit()

        # 4. Listar prospectos y verificar clasificación
        page = listar_prospectos_camila(db, search=marker, page=1, page_size=20)
        assert page.total == 3
        by_name = {item.razon_social: item for item in page.items}
        assert by_name[c_elegible.razon_social].ya_es_cliente is False
        assert by_name[c_ya_cliente.razon_social].ya_es_cliente is True

        # 5. Ejecutar job de envío (mockeando SMTP) y capturar link con llave única
        sent_messages = []

        def fake_smtp_send(**kwargs):
            sent_messages.append(kwargs)
            return True

        with patch(
            "app.services.prospectos_camila._get_smtp_settings",
            return_value={"configured": True, "host": "smtp.test", "port": 465, "username": "u", "password": "p"},
        ), patch("app.services.prospectos_camila._enviar_email_smtp", side_effect=fake_smtp_send):
            res1 = procesar_correos_prospectos_camila(db, forzar_reenvio=False)
            assert res1["enviados"] >= 1
            sent_to_marker = [m for m in sent_messages if m["destinatario"] == email_elegible]
            assert len(sent_to_marker) == 1
            assert "/api/prospectos-camila/desuscribir?token=" in sent_to_marker[0]["cuerpo_html"]
            assert not any(m["destinatario"] == email_cliente for m in sent_messages)

            # Segunda ejecución el mismo día sin forzar -> debe omitir el ya enviado hoy
            sent_messages.clear()
            res2 = procesar_correos_prospectos_camila(db, forzar_reenvio=False)
            assert not any(m["destinatario"] == email_elegible for m in sent_messages)
            assert res2["omitidos_ya_enviados_hoy"] >= 1

        # 6. Verificar desuscripción pública mediante la llave (token)
        pref = (
            db.query(ProspectoCamilaPreferencia)
            .filter(ProspectoCamilaPreferencia.correo == email_elegible)
            .one()
        )
        assert pref.unsubscribe_token
        assert pref.no_recibir_mas is False

        html_resp = unsubscribe_prospecto_camila(db, token=pref.unsubscribe_token)
        assert html_resp.status_code == 200
        assert "No recibirás más correos de invitación" in html_resp.body.decode("utf-8")

        db.refresh(pref)
        assert pref.no_recibir_mas is True

        # Con forzar_reenvio=True, sigue respetando la desuscripción del cliente
        sent_messages.clear()
        with patch(
            "app.services.prospectos_camila._get_smtp_settings",
            return_value={"configured": True, "host": "smtp.test", "port": 465, "username": "u", "password": "p"},
        ), patch("app.services.prospectos_camila._enviar_email_smtp", side_effect=fake_smtp_send):
            res3 = procesar_correos_prospectos_camila(db, forzar_reenvio=True)
            assert not any(m["destinatario"] == email_elegible for m in sent_messages)
            assert res3["omitidos_desuscritos"] >= 1

        # Reactivación con accion=reactivar
        html_react = unsubscribe_prospecto_camila(db, token=pref.unsubscribe_token, accion="reactivar")
        assert html_react.status_code == 200
        db.refresh(pref)
        assert pref.no_recibir_mas is False
    finally:
        db.query(LogCorreoProspecto).filter(
            LogCorreoProspecto.destinatario.in_(created_pref_emails)
        ).delete(synchronize_session=False)
        db.query(ProspectoCamilaPreferencia).filter(
            ProspectoCamilaPreferencia.correo.in_(created_pref_emails)
        ).delete(synchronize_session=False)
        if created_camila_ids:
            db.query(CamilaLog).filter(CamilaLog.id.in_(created_camila_ids)).delete(synchronize_session=False)
        if created_client_ids:
            db.query(Cliente).filter(Cliente.id.in_(created_client_ids)).delete(synchronize_session=False)

        cfg_row = db.get(ConfiguracionProspectosCamila, 1)
        if orig_cfg and cfg_row:
            for k, v in orig_cfg.items():
                setattr(cfg_row, k, v)
        elif not orig_cfg and cfg_row:
            db.delete(cfg_row)
        db.commit()
        db.close()


if __name__ == "__main__":
    test_prospectos_camila_config_job_and_unsubscribe()
    print("OK: test_prospectos_camila_config_job_and_unsubscribe passed")
