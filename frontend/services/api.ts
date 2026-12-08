import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

let lastWakePing = 0;

/** Pre-warm cloud backend (e.g. Render free tier) so search is ready when user hits Enter. */
export function wakeBackend(force = false) {
  if (typeof window === 'undefined') return;
  const now = Date.now();
  if (!force && now - lastWakePing < 4 * 60 * 1000) return;
  lastWakePing = now;
  fetch(`${API_URL}/health`, { mode: 'cors', cache: 'no-store' }).catch(() => {});
}

const api = axios.create({
  baseURL: API_URL,
  // watsonx.ai & cold cloud wake-up can take longer than a local request.
  timeout: 90000,
  headers: { 'Content-Type': 'application/json' },
});

// Clear stale token automatically and retry once on transient cold-start 502/503/504/network errors
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const cfg = error?.config as (Record<string, unknown> & { method?: string; url?: string; _retried?: boolean }) | undefined;
    const status = error?.response?.status as number | undefined;
    const method = (cfg?.method || '').toLowerCase();
    const url = cfg?.url || '';
    const isSafeRead =
      method === 'get' ||
      ['/api/recommend', '/api/search', '/api/compare', '/api/chat'].some((p) => url.startsWith(p));
    if (cfg && !cfg._retried && isSafeRead && (!status || status >= 502)) {
      cfg._retried = true;
      await new Promise((r) => setTimeout(r, 1200));
      return api.request(cfg);
    }
    if (typeof window !== 'undefined' && status === 401) {
      localStorage.removeItem('intellishop_token');
    }
    return Promise.reject(error);
  },
);

// Search products by text
export async function searchProducts(query: string, filters?: Record<string, unknown>, maxResults = 10) {
  const { data } = await api.post('/api/search', { query, filters, max_results: maxResults });
  return data;
}

// Get recommendations
export async function getRecommendations(query: string, preferences?: Record<string, unknown>, maxResults = 5) {
  const { data } = await api.post('/api/recommend', { query, preferences, max_results: maxResults });
  return data;
}

// Compare products
export async function compareProducts(productIds: string[]) {
  const { data } = await api.post('/api/compare', { product_ids: productIds });
  return data;
}

// Get product details
export async function getProduct(id: string) {
  const { data } = await api.get(`/api/products/${id}`);
  return data;
}

// Get all products
export async function listProducts() {
  const { data } = await api.get('/api/products');
  return data;
}

// Get price intelligence
export async function getPriceIntelligence(id: string) {
  const { data } = await api.get(`/api/products/${id}/price-intelligence`);
  return data;
}

// Get review analysis
export async function getReviewAnalysis(id: string) {
  const { data } = await api.get(`/api/products/${id}/review-analysis`);
  return data;
}

// Get sustainability
export async function getSustainability(id: string) {
  const { data } = await api.get(`/api/products/${id}/sustainability`);
  return data;
}

// Get trend
export async function getTrend(id: string) {
  const { data } = await api.get(`/api/products/${id}/trend`);
  return data;
}

// Get cross-store prices for a final selected product
export async function getStorePrices(id: string) {
  const { data } = await api.get(`/api/products/${id}/store-prices`);
  return data;
}

// Search autocomplete suggestions
export async function getSuggestions(q: string): Promise<string[]> {
  const { data } = await api.get('/api/search/suggest', { params: { q } });
  return data;
}

// Get trending
export async function getTrending() {
  const { data } = await api.get('/api/trends');
  return data;
}

// Chat
export async function sendChat(message: string, conversationId?: string, context?: Record<string, unknown>) {
  const { data } = await api.post('/api/chat', { message, conversation_id: conversationId, context });
  return data;
}

export async function clearChat(conversationId: string) {
  await api.delete(`/api/chat/${conversationId}`);
}

// Auth
export async function register(email: string, password: string) {
  const { data } = await api.post('/api/auth/register', { email, password });
  return data;
}

export async function login(email: string, password: string) {
  const { data } = await api.post('/api/auth/login', { email, password });
  return data;
}

export async function getMe() {
  const { data } = await api.get('/api/auth/me');
  return data;
}

// Price alerts
export async function getPriceAlerts() {
  const { data } = await api.get('/api/price-alerts');
  return data;
}

export async function createPriceAlert(productId: string, targetPrice: number, currency = 'INR') {
  const { data } = await api.post('/api/price-alerts', {
    product_id: productId,
    target_price: targetPrice,
    currency,
  });
  return data;
}

export async function deletePriceAlert(id: string) {
  await api.delete(`/api/price-alerts/${id}`);
}

// Shopping lists
export async function getShoppingLists() {
  const { data } = await api.get('/api/shopping-lists');
  return data;
}

export async function createShoppingList(name: string, items: unknown[] = []) {
  const { data } = await api.post('/api/shopping-lists', { name, items });
  return data;
}

export async function updateShoppingList(id: string, updates: { name?: string; items?: unknown[] }) {
  const { data } = await api.put(`/api/shopping-lists/${id}`, updates);
  return data;
}

export async function deleteShoppingList(id: string) {
  await api.delete(`/api/shopping-lists/${id}`);
}

// Image search
export async function imageSearch(file: File, description?: string) {
  const form = new FormData();
  form.append('file', file);
  if (description) form.append('description', description);
  const { data } = await api.post('/api/multimodal-search', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

// Voice search
export async function voiceSearch(transcript: string) {
  const form = new FormData();
  form.append('transcript', transcript);
  const { data } = await api.post('/api/voice-search', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export default api;
