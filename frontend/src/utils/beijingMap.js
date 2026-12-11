/* Shared Beijing district map loader.
 * Always prefer same-origin GeoJSON stored in frontend/public/maps/.
 * External URLs are optional fallbacks, never a requirement after local install.
 */
import * as echarts from 'echarts';
import bundledBeijing from '../../public/maps/beijing.json';

export const BEIJING_MAP_NAME = 'housing-beijing-districts-detailed';
// \/ 才是转义的斜杠；\/?$ 表示「结尾可选的一个斜杠」
const MAP_BASE = (process.env.BASE_URL || '/').replace(/\/?$/, '/');
const LOCAL_MAPS = [
  `${MAP_BASE}maps/beijing.json`,
  `${MAP_BASE}maps/beijing-districts.geojson`
];
const REMOTE = [
  { label: 'GitHub', url: 'https://raw.githubusercontent.com/anzhou99/GeoJsons/main/110000_full.json' },
  { label: 'DataV', url: 'https://geo.datav.aliyun.com/areas_v3/bound/110000_full.json' }
];
let sharedPromise = null;

export function normalizeDistrict(name) {
  const raw = String(name || '').trim().replace(/^(北京市|北京)/, '');
  if (!raw) return '';
  if (/^(东城|西城|朝阳|海淀|丰台|石景山|门头沟|房山|通州|顺义|昌平|大兴|怀柔|平谷|密云|延庆)$/.test(raw)) return `${raw}区`;
  if (raw === '密云县') return '密云区';
  if (raw === '延庆县') return '延庆区';
  return raw;
}

// Exact labels shared with Beijing's published administrative divisions.
// https://mzj.beijing.gov.cn/art/2026/1/26/art_9984_690896.html
const DISTRICT_BY_BOARD = {
  梨园:'通州区', '九棵树(家乐福)':'通州区',
  回龙观:'昌平区', 霍营:'昌平区', 南口:'昌平区',
  天宫院:'大兴区', 中关村:'海淀区', 万柳:'海淀区', 学院路:'海淀区',
  望京:'朝阳区', 常营:'朝阳区', 双井:'朝阳区', 劲松:'朝阳区',
  安定门:'东城区', 西单:'西城区', 月坛:'西城区', 广安门:'西城区',
  马家堡:'丰台区', 西罗园:'丰台区', 和义:'丰台区',
  溪翁庄镇:'密云区'
};

export function listingDistrict(label) {
  const value=normalizeDistrict(label);
  return Object.prototype.hasOwnProperty.call(DISTRICT_BY_BOARD,value) ? DISTRICT_BY_BOARD[value] : value;
}

function countVertices(value) {
  if (!Array.isArray(value) || !value.length) return 0;
  if (typeof value[0] === 'number' && typeof value[1] === 'number') return 1;
  return value.reduce((sum, child) => sum + countVertices(child), 0);
}

function validate(data) {
  if (!data || data.type !== 'FeatureCollection' || !Array.isArray(data.features)) {
    throw new Error('不是标准 GeoJSON FeatureCollection');
  }
  const features = data.features.filter(f => f && f.geometry && ['Polygon', 'MultiPolygon'].includes(f.geometry.type) && f.properties && (f.properties.name || f.properties.fullname));
  const districts = new Set(features.map(f => normalizeDistrict(f.properties.name || f.properties.fullname)));
  if (districts.size < 12 || districts.size > 30) throw new Error(`区县数量异常：${districts.size}`);
  const points = features.reduce((sum, f) => sum + countVertices(f.geometry.coordinates), 0);
  if (points < 300) throw new Error(`边界坐标过少：${points}`);
  return { geo: { ...data, features }, points };
}

async function fetchJson(url, timeoutMs) {
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const response = await fetch(url, controller ? { signal: controller.signal, cache: 'no-cache' } : { cache: 'no-cache' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return validate(await response.json());
  } finally {
    if (timer) clearTimeout(timer);
  }
}

export function loadBeijingMap() {
  if (sharedPromise) return sharedPromise;
  sharedPromise = (async () => {
    const errors = [];
    // Bundle the existing local boundary so history routes and deployments
    // without copied public/maps assets can still render offline.
    try {
      const local = validate(bundledBeijing);
      echarts.registerMap(BEIJING_MAP_NAME, local.geo);
      return { ...local, source: '内置北京行政区边界' };
    } catch (err) {
      errors.push(`内置地图：${err.message}`);
    }
    // The uploaded Beijing GeoJSON is packaged with the frontend.
    // Prefer the known local copy and keep the older filename as a fallback.
    for (const url of LOCAL_MAPS) {
      try {
        const local = await fetchJson(url, 5500);
        echarts.registerMap(BEIJING_MAP_NAME, local.geo);
        return { ...local, source: `本地地图文件 (${url})` };
      } catch (err) {
        errors.push(`${url}：${err.message}`);
      }
    }
    // An online source is only a fallback for first-time setup.
    const attempts = await Promise.allSettled(REMOTE.map(source => fetchJson(source.url, 6500).then(result => ({ ...result, source: source.label }))));
    const valid = attempts.filter(x => x.status === 'fulfilled').map(x => x.value).sort((a, b) => b.points - a.points);
    if (valid.length) {
      echarts.registerMap(BEIJING_MAP_NAME, valid[0].geo);
      return valid[0];
    }
    attempts.forEach((x, i) => { if (x.status === 'rejected') errors.push(`${REMOTE[i].label}：${x.reason.message}`); });
    throw new Error('北京地图边界不可用。请检查前端 public/maps/beijing.json 是否能通过浏览器访问；' + errors.join('；'));
  })().catch(err => { sharedPromise = null; throw err; });
  return sharedPromise;
}

export function readMapView(chart) {
  if (!chart) return null;
  // A newly initialized ECharts instance has no model until setOption().
  const opts = chart.getOption();
  const s = opts && opts.series && opts.series[0];
  return s ? { zoom: Number(s.zoom) || 1, center: Array.isArray(s.center) ? [...s.center] : null } : null;
}

export function resetMapView(chart) {
  if (chart) chart.setOption({ series: [{ zoom: 1, center: null }] });
}
