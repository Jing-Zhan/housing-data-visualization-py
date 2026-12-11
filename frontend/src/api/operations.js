import axios from 'axios';

const http = axios.create({ baseURL: '/api', timeout: 30000 });

export function apiError(error) {
  const body = error.response && error.response.data;
  const message = body && body.message;
  const code = error.response && error.response.status;
  return (code === 501 ? '后端功能尚未接入：' : '') + (message || error.message || '请求失败');
}

export async function requestData(method, path, { params, data, timeout } = {}) {
  const response = await http({ method, url: path, params, data, timeout });
  const body = response.data || {};
  if (body.code !== 200) throw new Error(body.message || '请求未成功');
  return body.data === undefined || body.data === null ? {} : body.data;
}

export const getSystemHealth = () => requestData('get', '/health');
export const getDatabaseHealth = () => requestData('get', '/data/health');
export const getSourceStatuses = () => requestData('get', '/data/sources/status');
export const getVersions = params => requestData('get', '/data/versions', { params });
export const setSourceEnabled = (code, enabled) => requestData('post', `/data/sources/${encodeURIComponent(code)}/${enabled ? 'enable' : 'disable'}`);
export const restoreVersion = id => requestData('post', `/data/versions/${encodeURIComponent(id)}/restore`);
export const getAggregate = params => requestData('get', '/data/aggregate', { params });
export const getDashboardCases = params => requestData('get', '/dashboard/cases', { params });
export const getSimilar = (content, topK) => requestData('post', '/ai/similar', { data: { content, topK } });

// 模型预测：dataset 决定训练数据，指标与页面上看到的数据同源
export const getModels = dataset => requestData('get', '/ai/models', { params: { dataset } });
export const getModelEvaluation = dataset => requestData('get', '/ai/model', { params: { dataset } });
export const runPrediction = payload => requestData('post', '/ai/predict', { data: payload });

// 模型配置：读到的永远是掩码，明文密钥不会再回到浏览器
export const getAgentConfig = () => requestData('get', '/ai/config');
export const saveAgentConfig = payload => requestData('put', '/ai/config', { data: payload });
export const clearAgentConfig = () => requestData('delete', '/ai/config');

// 对话历史：落 MySQL，重启与刷新都还在
export const getChatSessions = params => requestData('get', '/ai/sessions', { params });
export const getChatSession = id => requestData('get', `/ai/sessions/${encodeURIComponent(id)}`);
export const deleteChatSession = id => requestData('delete', `/ai/sessions/${encodeURIComponent(id)}`);
