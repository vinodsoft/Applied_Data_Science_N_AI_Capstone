import axios, { type AxiosInstance, type InternalAxiosRequestConfig } from 'axios';

const apiClient: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1/',
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = localStorage.getItem('token');
    if (token && config.headers) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    const aiModel = localStorage.getItem('selected_ai_model');
    if (aiModel && config.headers) {
      config.headers['ai-model'] = aiModel;
    }
    return config;
  },
  (error:unknown) => Promise.reject(error)
);

export default apiClient;