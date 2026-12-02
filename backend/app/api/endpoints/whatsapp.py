from fastapi import APIRouter
from app.api.dependencies import SuperAdminUser
from app.services.whatsapp_service import WhatsAppService

router = APIRouter(prefix="/whatsapp", tags=["WhatsApp"])
ws_service = WhatsAppService()


@router.get("/status")
async def get_whatsapp_status(_: SuperAdminUser):
    return await ws_service.get_instance_state()


@router.get("/qr")
async def get_whatsapp_qr(_: SuperAdminUser, force_new: bool = False):
    return await ws_service.create_and_get_qr(force_new=force_new)


@router.post("/restart")
async def restart_whatsapp(_: SuperAdminUser):
    return await ws_service.restart_instance()


@router.post("/logout")
@router.delete("/logout")
async def logout_whatsapp(_: SuperAdminUser):
    return await ws_service.logout_instance()

