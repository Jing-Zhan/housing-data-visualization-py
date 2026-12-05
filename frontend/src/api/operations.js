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
