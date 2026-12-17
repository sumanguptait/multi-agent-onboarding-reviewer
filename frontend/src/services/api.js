import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 60000,
});

export function extractErrorMessage(err) {
  if (err?.response?.data?.error?.message) {
    return err.response.data.error.message;
  }
  if (err?.response?.data?.detail) {
    return typeof err.response.data.detail === 'string'
      ? err.response.data.detail
      : JSON.stringify(err.response.data.detail);
  }
  return err?.message || 'An unexpected network error occurred';
}

export const healthService = {
  getHealth: async () => {
    const { data } = await apiClient.get('/health');
    return data;
  },
};

export const onboardingCaseService = {
  listCases: async () => {
    const { data } = await apiClient.get('/onboarding-cases');
    return data;
  },
  getCase: async (caseId) => {
    const { data } = await apiClient.get(`/onboarding-cases/${caseId}`);
    return data;
  },
  getCaseHistory: async (caseId) => {
    const { data } = await apiClient.get(`/onboarding-cases/${caseId}/history`);
    return data;
  },
  createCase: async (payload) => {
    const { data } = await apiClient.post('/onboarding-cases', payload);
    return data;
  },
  updateCase: async (caseId, payload) => {
    const { data } = await apiClient.put(`/onboarding-cases/${caseId}`, payload);
    return data;
  },
  deleteCase: async (caseId) => {
    await apiClient.delete(`/onboarding-cases/${caseId}`);
  },
  uploadCaseJson: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await apiClient.post('/onboarding-cases/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
};

export const reviewService = {
  triggerReview: async (caseId, autonomyMode = null) => {
    const body = autonomyMode ? { autonomy_mode: autonomyMode } : {};
    const { data } = await apiClient.post(`/onboarding-cases/${caseId}/review`, body);
    return data;
  },
  listReviews: async (caseId = null) => {
    const params = caseId ? { case_id: caseId } : {};
    const { data } = await apiClient.get('/reviews', { params });
    return data;
  },
  getReviewDetail: async (reviewId) => {
    const { data } = await apiClient.get(`/reviews/${reviewId}`);
    return data;
  },
  getReviewTrace: async (reviewId) => {
    const { data } = await apiClient.get(`/reviews/${reviewId}/trace`);
    return data;
  },
  getReviewAudit: async (reviewId) => {
    const { data } = await apiClient.get(`/reviews/${reviewId}/audit`);
    return data;
  },
  approveReview: async (reviewId, payload) => {
    const { data } = await apiClient.post(`/reviews/${reviewId}/approve`, payload);
    return data;
  },
  rejectReview: async (reviewId, payload) => {
    const { data } = await apiClient.post(`/reviews/${reviewId}/reject`, payload);
    return data;
  },
  requestManualReview: async (reviewId, payload) => {
    const { data } = await apiClient.post(`/reviews/${reviewId}/request-manual-review`, payload);
    return data;
  },
};

export const auditService = {
  listAuditEvents: async (caseId = null) => {
    const params = caseId ? { case_id: caseId } : {};
    const { data } = await apiClient.get('/audit-events', { params });
    return data;
  },
};
