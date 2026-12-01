import axios from 'axios';

// 仅读取数据：不修改后端、不访问导入/删除/恢复等写接口。
export async function fetchHousingRows() {
  const all = [];
  const pageSize = 500;
  let offset = 0;
  let total = 0;
  do {
    const response = await axios.get('/api/data/cases', {
      params: { offset, limit: pageSize },
      timeout: 15000
    });
    const body = response.data || {};
    if (body.code !== 200 || !body.data || !Array.isArray(body.data.items)) {
      throw new Error(body.message || '房源接口格式不正确');
    }
    const items = body.data.items;
    total = Number(body.data.total) || 0;
    if (total > 100000) {
      throw new Error('房源数据超过前端演示上限，需要后端服务端分页与筛选');
    }
    if (!items.length && offset < total) {
      throw new Error('后端分页提前返回空数据');
    }
    all.push(...items);
    offset += items.length;
  } while (offset < total);
  return all;
}

export function houseNumber(value) {
  if (value === null || value === undefined || String(value).trim() === '') return null;
  const num = Number(String(value).replace(/[,㎡万]/g, ''));
  return Number.isFinite(num) ? num : null;
}
