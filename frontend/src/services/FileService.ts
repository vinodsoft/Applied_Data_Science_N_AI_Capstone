import type { AxiosResponse, AxiosProgressEvent } from 'axios';
import apiClient from './ApiClient';

export interface UploadResponse {
  success: boolean;
  error?: string;
  file_path?: string;
  filename?: string;
  collection_name?: string;
  document_id?: string;
  session_id?: string;
}

export interface AdminLoginRequest {
  username: string;
  password: string;
}

export interface AdminLoginResponse {
  success: boolean;
  message: string;
  admin_id?: string;
  admin_name?: string;
  token?: string;
}

export interface AdminLogoutResponse {
  success: boolean;
  message?: string;
}

export interface AdminLlmDetails {
  provider: string;
  base_url: string | null;
  api_key: string | null;
  default_model: string | null;
  embedding_model: string | null;
}

export interface AdminDashboardData {
  knowledgebase_count: number;
  session_count: number;
  upload_count: number;
  users_count: number;
  llm: AdminLlmDetails[];
  active_llm_provider: string;
  active_embedding_model: string | null;
}

export interface AdminDashboardResponse {
  success: boolean;
  message: string;
  data: AdminDashboardData;
}

export interface KnowledgebaseRecord {
  [key: string]: unknown;
}

export interface KnowledgeSourceMetadataRecord {
  source_id: string;
  document_type: string | null;
  document_id: string;
  name: string | null;
  year: string | number | null;
  link: string | null;
  start_page: number | null;
  end_page: number | null;
  skip_pages: string | null;
  start_section_no: string | null;
  end_section_no: string | null;
  created_at: string | null;
  is_chunk_created: 'Yes' | 'No';
  is_embedding_created: 'Yes' | 'No';
  onboard_status: 'Inactive' | 'Pending' | 'Active';
}

export interface KnowledgebasePagination {
  page_number?: number;
  page?: number;
  limit?: number;
  total?: number;
  total_pages?: number;
  pages?: number;
}

export interface KnowledgebaseResponse {
  success: boolean;
  message?: string;
  page_number: number;
  limit: number;
  total: number;
  total_pages: number;
  rows: KnowledgebaseRecord[];
}

export interface KnowledgeSourceMetadataResponse {
  success: boolean;
  message?: string;
  page_number: number;
  limit: number;
  total: number;
  total_pages: number;
  rows: KnowledgeSourceMetadataRecord[];
}

export interface KnowledgebaseIngestionEvent {
  type: 'progress' | 'error' | 'complete';
  stage?: string;
  document_id?: string;
  refresh_table?: boolean;
  message: string;
  success?: boolean;
  report?: {
    processed_sources: number;
    failed_sources: number;
    total_sources: number;
  };
}

export interface VisitorSessionRecord {
  session_id: string;
  ip_address: string;
  browser_agent: string;
  ai_model: string;
  created_at: string;
}

export interface UserSessionsResponse {
  success: boolean;
  message?: string;
  page_number: number;
  limit: number;
  total: number;
  total_pages: number;
  rows: VisitorSessionRecord[];
}

export interface AdminUserRecord {
  id: string | number;
  name: string;
  username: string;
  created_at: string;
}

export interface AdminUsersResponse {
  success: boolean;
  message?: string;
  page_number: number;
  limit: number;
  total: number;
  total_pages: number;
  rows: AdminUserRecord[];
}

export interface AddAdminUserRequest {
  name: string;
  username: string;
  password: string;
}

export interface UpdateAdminUserRequest {
  id: string | number;
  name: string;
  username: string;
  password?: string;
}

export interface AddAdminUserResponse {
  success: boolean;
  message?: string;
  user?: AdminUserRecord;
}

export interface ContractRecord {
  document_id: string;
  session_id: string;
  original_name: string;
  file_name: string;
  collection_name?: string;
  pages_count: string | number;
  timestamp: string;
  file_size: string | number;
  file_link: string;
}

export interface ContractVectorRecord {
  id: string | number;
  text: string;
  metadata: Record<string, unknown>;
  vector: number[];
}

export interface ContractVectorsResponse {
  success: boolean;
  message?: string;
  document_id?: string;
  page_number: number;
  limit: number;
  total: number;
  total_pages: number;
  rows: Array<Record<string, unknown>>;
}

export interface ContractsResponse {
  success: boolean;
  message?: string;
  page_number: number;
  limit: number;
  total: number;
  total_pages: number;
  rows: ContractRecord[];
}

export interface DocumentMetadata {
  session_id: string;
  document_id: string;
  doc_name: string;
  original_name?: string;
  file_name?: string;
  page_count?: number;
}

export interface DocumentPageResponse {
  success?: boolean;
  session_id?: string;
  document_id?: string;
  page_no?: number;
  page_count?: number;
  page_content?: string;
  content?: string;
  text?: string;
  data?: string | Record<string, unknown>;
}

export interface DocumentResponse {
  success: boolean;
  session_id: string;
  doc_list: DocumentMetadata[];
}

export interface AnalyzeDocumentResponse {
  success?: boolean;
  document_id?: string;
  session_id?: string;
  message?: string;
}

export interface StopActivityRequest {
  document_id: string;
  activity: 'analyse' | 'apply_remidiation';
}

export interface StopActivityResponse {
  success: boolean;
  message?: string;
}

export interface AIModel {
  id: string;
  name: string;
}

export interface AIModelProvider {
  name: string;
  models: AIModel[];
}

export interface AvailableModelsResponse {
  success: boolean;
  available_models: AIModelProvider[];
  message?: string;
  selected_model_id?: string;
}

export interface SetModelResponse {
  success: boolean;
  message?: string;
}

export interface AnalyzeStreamMessage {
  id: string | number;
  time: string;
  text: string;
  type?: 'success' | 'error' | 'citation' | 'complete';
}

export interface CitationPayload {
  chunk_id: string;
  issues: string;
  reference_document_name: string;
  source_link?: string;
  original_clause:string;
  recommended_fix: string;
  confidence: number;
  severity: 'high' | 'medium' | 'low' | 'none';
  compliance_status?: string;
}

export interface RemediationPatch {
  chunk_id: string;
  compliance_status: string;
  severity: 'high' | 'medium' | 'low' | 'none';
  original_clause: string;
  issues: string;
  reference_document_name: string;
  recommended_fix: string;
  confidence: number;
}

export interface ApplyRemediationRequest {
  document_id: string;
  patches: RemediationPatch[];
}

export interface RemediationResult {
  chunk_id: string;
  severity: 'high' | 'medium' | 'low' | 'none';
  original_clause: string;
  patched_clause: string;
  change_summary: string;
  success: boolean;
}

export interface ApplyRemediationResponse {
  success: boolean;
  message: string;
  data: {
    document_id: string;
    remediations: RemediationResult[];
    successful_count: number;
    failed_count: number;
  };
}

export interface ApplyDownloadRequest {
  document_id: string;
  patches: RemediationResult[];
}

export interface CitationMessage {
  time: string;
  text: string;
  type?: 'success' | 'error' | 'citation';
}

/** Parses citation payloads returned as either JSON or Python-style dictionaries. */
export const parseCitationPayload = (text: string): Record<string, unknown> | null => {
  try {
    const parsed = JSON.parse(text);
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed)
      ? parsed as Record<string, unknown>
      : null;
  } catch {
    // Continue for the legacy Python-dict format.
  }

  let converted = '';
  let inSingleQuotedString = false;
  let escaped = false;

  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    const nextCharacter = text[index + 1];

    if (character === '\\' && inSingleQuotedString && !escaped) {
      escaped = true;
      converted += character;
      continue;
    }

    if (character === "'" && !escaped) {
      if (!inSingleQuotedString) {
        inSingleQuotedString = true;
        converted += '"';
      } else if (nextCharacter === undefined || /[\\s,}\]]/.test(nextCharacter)) {
        inSingleQuotedString = false;
        converted += '"';
      } else {
        // An apostrophe inside a value, for example "party's obligation".
        converted += character;
      }
    } else {
      converted += character;
    }

    escaped = character === '\\' && !escaped;
    if (character !== '\\') {
      escaped = false;
    }
  }

  try {
    const parsed = JSON.parse(converted);
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed)
      ? parsed as Record<string, unknown>
      : null;
  } catch {
    return null;
  }
};

export interface UploadOptions {
  onProgress?: (progressEvent: AxiosProgressEvent) => void;
}

const extractMessageText = (value: unknown): string | null => {
  if (typeof value === 'string' && value.trim().length > 0) {
    return value.trim();
  }

  if (Array.isArray(value)) {
    for (const item of value) {
      const extracted = extractMessageText(item);
      if (extracted) {
        return extracted;
      }
    }
  }

  if (value && typeof value === 'object') {
    const record = value as Record<string, unknown>;
    const candidateKeys = ['message', 'text', 'content', 'summary', 'output', 'detail', 'value', 'data', 'report'];

    for (const key of candidateKeys) {
      const extracted = extractMessageText(record[key]);
      if (extracted) {
        return extracted;
      }
    }
  }

  return null;
};

const parseAnalyzeStreamMessage = (rawEvent: string): AnalyzeStreamMessage | null => {
  const lines = rawEvent.split(/\r?\n/).map((line) => line.trim());
  const dataLines: string[] = [];
  let eventType: string | undefined;
  let id: string | number | undefined;

  for (const line of lines) {
    if (!line || line.startsWith(':')) {
      continue;
    }

    if (line.startsWith('event:')) {
      eventType = line.slice('event:'.length).trim();
      continue;
    }

    if (line.startsWith('id:')) {
      id = line.slice('id:'.length).trim();
      continue;
    }

    if (line.startsWith('data:')) {
      dataLines.push(line.slice('data:'.length).trim());
    }
  }

  const payload = dataLines.join('\n').trim();
  if (!payload) {
    return null;
  }

  let parsedValue: unknown;

  try {
    parsedValue = JSON.parse(payload);
  } catch {
    parsedValue = payload;
  }

  const record = typeof parsedValue === 'object' && parsedValue !== null ? parsedValue as Record<string, unknown> : {};
  const isCitation = eventType === 'citation' || record.type === 'citation';
  const isComplete = eventType === 'complete' || record.type === 'complete';
  const messageText = isCitation
    ? typeof record.citation === 'string'
      ? record.citation
      : JSON.stringify(record.citation ?? parsedValue)
    : isComplete
      ? typeof parsedValue === 'string'
        ? parsedValue
        : JSON.stringify(parsedValue)
      : extractMessageText(parsedValue);

  if (!messageText) {
    return null;
  }

  const normalizedType = isCitation
    ? 'citation'
    : eventType === 'error' || record.type === 'error'
    ? 'error'
    : eventType === 'success' || record.type === 'success'
      ? 'success'
      : eventType === 'complete' || record.type === 'complete'
      ? 'complete' : undefined;

  const normalizedIdValue = id ?? (typeof record.id === 'string' || typeof record.id === 'number' ? record.id : undefined) ?? (typeof record.event_id === 'string' || typeof record.event_id === 'number' ? record.event_id : undefined) ?? `${eventType ?? 'stream'}-${Date.now()}`;
  const timestamp = typeof record.time === 'string' ? record.time : new Date().toLocaleTimeString('en-GB', { hour12: false });

  return {
    id: normalizedIdValue,
    time: timestamp,
    text: messageText,
    type: normalizedType,
  };
};

export const FileService = {
  adminLogin: (payload: AdminLoginRequest): Promise<AxiosResponse<AdminLoginResponse>> => {
    return apiClient.post<AdminLoginResponse>('/admin/login', payload);
  },

  adminLogout: (): Promise<AxiosResponse<AdminLogoutResponse>> => {
    return apiClient.post<AdminLogoutResponse>('/admin/logout');
  },

  fetchAdminDashboard: (): Promise<AxiosResponse<AdminDashboardResponse>> => {
    return apiClient.get<AdminDashboardResponse>('/admin/dashboard');
  },

  updateLlmProviderApiKey: (name: string, apiKey: string): Promise<AxiosResponse<{ success: boolean; message: string; data?: unknown }>> => {
    return apiClient.post('/admin/llm-provider/api-key', { name, api_key: apiKey });
  },

  activateLlmProvider: (name: string): Promise<AxiosResponse<{ success: boolean; message: string; data?: unknown }>> => {
    return apiClient.post('/admin/llm-provider/activate', { name });
  },

  fetchKnowledgebaseMetadata: (pageNumber = 1, limit = 100): Promise<AxiosResponse<KnowledgeSourceMetadataResponse>> => {
    return apiClient.post<KnowledgeSourceMetadataResponse>('/admin/knowledgebase', {
      page_number: pageNumber,
      limit,
    });
  },

  ingestKnowledgebase: async (
    documentIds: string[],
    onMessage: (event: KnowledgebaseIngestionEvent) => void,
  ): Promise<void> => {
    const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1/').replace(/\/$/, '');
    const token = localStorage.getItem('token');
    const response = await fetch(`${apiBaseUrl}/admin/knowledgebase/ingest`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ document_ids: documentIds }),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(errorText || `Ingestion request failed with status ${response.status}`);
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('The ingestion response did not include a readable stream.');
    }

    const decoder = new TextDecoder();
    let buffer = '';
    let completed = false;
    const processEvent = (rawEvent: string) => {
      const data = rawEvent
        .split(/\r?\n/)
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice('data:'.length).trim())
        .join('\n');
      if (!data) return;

      const event = JSON.parse(data) as KnowledgebaseIngestionEvent;
      if (!event || !['progress', 'error', 'complete'].includes(event.type) || typeof event.message !== 'string') {
        throw new Error('The ingestion stream returned an invalid event.');
      }
      onMessage(event);
      if (event.type === 'complete') completed = true;
    };

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split(/\r?\n\r?\n/);
      buffer = events.pop() ?? '';
      for (const event of events) processEvent(event);
    }

    buffer += decoder.decode();
    if (buffer.trim()) processEvent(buffer);
    if (!completed) {
      throw new Error('The ingestion stream ended before completion.');
    }
  },

  fetchKnowledgebaseChunks: (documentId: string, pageNumber = 1, limit = 100): Promise<AxiosResponse<KnowledgebaseResponse>> => {
    return apiClient.post<KnowledgebaseResponse>('/admin/knowledgebase/chunks', {
      document_id: documentId,
      page_number: pageNumber,
      limit,
    });
  },

  fetchUserSessions: (pageNumber = 1, limit = 100): Promise<AxiosResponse<UserSessionsResponse>> => {
    return apiClient.post<UserSessionsResponse>('/admin/usersessions', {
      page_number: pageNumber,
      limit,
    });
  },

  fetchAdminUsers: (pageNumber = 1, limit = 100): Promise<AxiosResponse<AdminUsersResponse>> => {
    return apiClient.post<AdminUsersResponse>('/admin/users', {
      page_number: pageNumber,
      limit,
    });
  },

  addAdminUser: (payload: AddAdminUserRequest): Promise<AxiosResponse<AddAdminUserResponse>> => {
    return apiClient.post<AddAdminUserResponse>('/admin/users/add', payload);
  },

  updateAdminUser: (payload: UpdateAdminUserRequest): Promise<AxiosResponse<AddAdminUserResponse>> => {
    return apiClient.post<AddAdminUserResponse>('/admin/users/update', payload);
  },

  fetchContracts: (pageNumber = 1, limit = 100): Promise<AxiosResponse<ContractsResponse>> => {
    return apiClient.post<ContractsResponse>('/admin/contracts', {
      page_number: pageNumber,
      limit,
    });
  },

  fetchContractVectors: (
    documentId: string,
    collectionName: string,
    pageNumber = 1,
    limit = 100,
  ): Promise<AxiosResponse<ContractVectorsResponse>> => {
    return apiClient.post<ContractVectorsResponse>('/admin/contracts/vectors', {
      document_id: documentId,
      collection_name: collectionName,
      page_number: pageNumber,
      limit,
    });
  },

  fetchAIModels: (): Promise<AxiosResponse<AvailableModelsResponse>> => {
    return apiClient.get<AvailableModelsResponse>('/aimodels');
  },

  setAIModel: (modelId: string): Promise<AxiosResponse<SetModelResponse>> => {
    return apiClient.post<SetModelResponse>('/set_model', { model_id: modelId });
  },

  uploadFile: (file: File, options?: UploadOptions): Promise<AxiosResponse<UploadResponse>> => {
    const formData = new FormData();
    formData.append('document', file);
    return apiClient.post<UploadResponse>('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: options?.onProgress,
    });
  },

  fetchDocuments : () : Promise<AxiosResponse<DocumentResponse>> => {
    return apiClient.get<DocumentResponse>('/doclist', {
      headers: {
        'Content-Type': 'application/json',
      }
    });
  },

  fetchDocumentFile: (fileName: string): Promise<AxiosResponse<Blob>> => {
    return apiClient.get<Blob>(`/mydocs/${encodeURIComponent(fileName)}`, {
      responseType: 'blob',
    });
  },

  fetchDocumentPage: (docId: string, pageNo: number): Promise<AxiosResponse<DocumentPageResponse>> => {
    return apiClient.get<DocumentPageResponse>(`/doc-content/${docId}?page=${pageNo}`, {
      headers: {
        'Content-Type': 'application/json',
      }
    });
  },

  analyzeDocument: (docId: string): Promise<AxiosResponse<AnalyzeDocumentResponse>> => {
    return apiClient.post<AnalyzeDocumentResponse>('/analyze', {
      document_id: docId,
    }, {
      headers: {
        'Content-Type': 'application/json',
      }
    });
  },

  applyRemediation: (
    payload: ApplyRemediationRequest,
    signal?: AbortSignal,
  ): Promise<AxiosResponse<ApplyRemediationResponse>> => {
    return apiClient.post<ApplyRemediationResponse>('/apply_remidiation', payload, {
      headers: {
        'Content-Type': 'application/json',
      },
      signal,
    });
  },

  applyDownload: (payload: ApplyDownloadRequest): Promise<AxiosResponse<Blob>> => {
    return apiClient.post<Blob>('/apply_download', payload, {
      responseType: 'blob',
      headers: {
        'Content-Type': 'application/json',
      },
    });
  },

  stopActivity: (payload: StopActivityRequest): Promise<AxiosResponse<StopActivityResponse>> => {
    return apiClient.post<StopActivityResponse>('/stop', payload, {
      headers: {
        'Content-Type': 'application/json',
      },
    });
  },

  analyzeDocumentStream: async (
    docId: string,
    onMessage: (message: AnalyzeStreamMessage) => void,
    signal?: AbortSignal,
  ): Promise<void> => {
    const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1/').replace(/\/$/, '');
    const aiModel = localStorage.getItem('selected_ai_model');
    const response = await fetch(`${apiBaseUrl}/analyze`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream',
        ...(aiModel ? { 'ai-model': aiModel } : {}),
      },
      body: JSON.stringify({ document_id: docId }),
      signal,
    });

    if (!response.ok) {
      throw new Error(`Analyze request failed with status ${response.status}`);
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('The analyze response did not include a readable stream.');
    }

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }

      buffer += decoder.decode(value, { stream: true });
      const chunks = buffer.split(/\r?\n\r?\n/);
      buffer = chunks.pop() ?? '';

      for (const chunk of chunks) {
        const parsedMessage = parseAnalyzeStreamMessage(chunk);
        
        if (parsedMessage) {
          onMessage(parsedMessage);
        }
      }
    }

    if (buffer.trim()) {
      const parsedMessage = parseAnalyzeStreamMessage(buffer);
      if (parsedMessage) {
        onMessage(parsedMessage);
      }
    }
  }
};
