import { api } from "./api";

const API_URL = "/settings";

export const getSettings = async () => {
  const response = await api.get(API_URL);
  return response.data;
};

export const updateSettings = async (data) => {
  const response = await api.put(API_URL, data);
  return response.data;
};

export const getWhatsAppStatus = async () => {
  const response = await api.get("/whatsapp/status");
  return response.data;
};

export const getWhatsAppQR = async (forceNew = false) => {
  const response = await api.get("/whatsapp/qr", {
    params: forceNew ? { force_new: true } : undefined,
  });
  return response.data;
};

export const disconnectWhatsApp = async () => {
  const response = await api.post("/whatsapp/logout");
  return response.data;
};

export const restartWhatsApp = async () => {
  const response = await api.post("/whatsapp/restart");
  return response.data;
};

export const sendTestEmail = async (data) => {
  const response = await api.post(`${API_URL}/test-email`, data);
  return response.data;
};

export const getActiveCarts = async () => {
  const response = await api.get("/admin/carritos");
  return response.data;
};

export const adminDeleteCart = async (cartId) => {
  const response = await api.delete(`/admin/carritos/${cartId}`);
  return response.data;
};


