import axios from 'axios';

const client = axios.create({ baseURL: '/api', timeout: 16000 });

function unwrap(response) {
  const body = response.data || {};
  if (body.code !== 200) {
    throw new Error(body.message || '接口返回错误');
  }
  return body.data || {};
}
function friendly(error) {
  const status = error.response && error.response.status;
  const message = error.response && error.response.data && error.response.data.message;
  const result = new Error(message || (status === 503 ? '数据库暂不可用' :
    status === 501 ? '功能尚未接入' : error.message || '请求失败'));
  result.status = status;
  return result;
}

export async function getCases(params = {}) {
  try {
    const response = await client.get('/data/cases', {params});
    const data = unwrap(response);
    if (!Array.isArray(data.items)) throw new Error('房源列表数据格式错误');
    return {items:data.items, total:Number(data.total)||0, limit:data.limit, offset:data.offset};
  } catch (e) { throw friendly(e); }
}
export async function getOverview() {
  try { return unwrap(await client.get('/dashboard/overview')); }
  catch (e) { throw friendly(e); }
}
export async function getProfile() {
  try { return unwrap(await client.get('/domain/profile')); }
  catch (e) { throw friendly(e); }
}
export async function getModelStatus() {
  try { return unwrap(await client.get('/ai/model')); }
  catch (e) { throw friendly(e); }
}
export async function predictHousing(content) {
  try { return unwrap(await client.post('/ai/predict', {content})); }
  catch (e) { throw friendly(e); }
}
export function houseNumber(value) {
  if (value === null || value === undefined || String(value).trim() === '') return null;
  const n = Number(String(value).replace(/[,\s㎡万]/g,''));
  return Number.isFinite(n) ? n : null;
}
/**
 * Full scan is optional and capped: dashboard loads a first page immediately,
 * then asynchronously enriches its analytical charts. Never make claims that
 * partial results represent the entire database.
 */
export async function getChartRows(onProgress, maxRows=5000) {
  const pageSize=500;
  const first=await getCases({offset:0,limit:200});
  let rows=first.items.slice(), total=first.total;
  if (onProgress) onProgress(rows.slice(),total,false);
  let offset=rows.length;
  while (offset < total && offset < maxRows) {
    const batch=await getCases({offset,limit:Math.min(pageSize,maxRows-offset)});
    if (!batch.items.length) break;
    rows=rows.concat(batch.items);
    offset=rows.length;
    if (onProgress) onProgress(rows.slice(),total,false);
  }
  return {rows,total,complete:rows.length>=total};
}
