import axios from 'axios'

const instance = axios.create({
  baseURL: 'http://localhost:3000',
  timeout: 60000
})

// ============================================================================
// 类型定义
// ============================================================================

export interface ChatRequest {
  message: string
  sessionId?: string
  fileIds?: string[]
}

export interface ChatResponse {
  reply: string
  sessionId: string
}

export interface UploadedFile {
  id: string
  name: string
  size: number
}

export interface SessionMeta {
  id: string
  title: string
  created_at: string
  updated_at: string
  message_count: number
}

export interface Message {
  role: 'user' | 'assistant'
  content: string
}

export interface SessionDetail {
  id: string
  title: string
  created_at: string
  updated_at: string
  messages: Message[]
}

export interface HealthStatus {
  status: string
  sessions: number
}

// ============================================================================
// 聊天
// ============================================================================

/** 发送消息，返回 AI 回复。可传入 sessionId 维持多轮对话，fileIds 引用已上传文件。 */
export async function sendMessage(message: string, sessionId?: string, fileIds?: string[]): Promise<ChatResponse> {
  const body: ChatRequest = { message }
  if (sessionId) body.sessionId = sessionId
  if (fileIds && fileIds.length > 0) body.fileIds = fileIds
  const { data } = await instance.post<ChatResponse>('/api/chat', body)
  return data
}

/** 上传文件，返回文件标识。支持进度回调。 */
export async function uploadFile(file: File, onProgress?: (pct: number) => void): Promise<UploadedFile> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await instance.post<{ file: UploadedFile }>('/api/files/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) onProgress(Math.round((e.loaded / e.total) * 100))
    }
  })
  return data.file
}

// ============================================================================
// 会话管理
// ============================================================================

/** 获取全部会话列表（不含消息内容）。 */
export async function listSessions(): Promise<SessionMeta[]> {
  const { data } = await instance.get<{ sessions: SessionMeta[] }>('/api/sessions')
  return data.sessions
}

/** 获取某个会话的完整详情（含全部消息历史）。 */
export async function getSession(sessionId: string): Promise<SessionDetail> {
  const { data } = await instance.get<{ session: SessionDetail }>(`/api/sessions/${sessionId}`)
  return data.session
}

/** 重命名指定会话。 */
export async function renameSession(sessionId: string, title: string): Promise<SessionDetail> {
  const { data } = await instance.put<{ session: SessionDetail }>(`/api/sessions/${sessionId}`, null, {
    params: { title }
  })
  return data.session
}

/** 创建新会话。 */
export async function createSession(title: string = '新对话'): Promise<SessionDetail> {
  const { data } = await instance.post<{ session: SessionDetail }>('/api/sessions', null, {
    params: { title }
  })
  return data.session
}

/** 移除已上传文件的缓存（用户取消上传时调用）。 */
export async function deleteFile(fileId: string): Promise<boolean> {
  const { data } = await instance.delete<{ deleted: boolean }>(`/api/files/${fileId}`)
  return data.deleted
}

/** 删除指定会话。 */
export async function deleteSession(sessionId: string): Promise<boolean> {
  const { data } = await instance.delete<{ deleted: boolean }>(`/api/sessions/${sessionId}`)
  return data.deleted
}

// ============================================================================
// 健康检查
// ============================================================================

/** 检查后端是否存活。 */
export async function healthCheck(): Promise<HealthStatus> {
  const { data } = await instance.get<HealthStatus>('/api/health')
  return data
}
