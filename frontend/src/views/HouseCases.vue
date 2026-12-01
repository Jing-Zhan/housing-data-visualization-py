<template>
  <main class="house-cases">
    <header class="page-intro">
      <div>
        <span class="eyebrow">HOUSING DATA / LISTINGS</span>
        <h2>二手房房源明细</h2>
        <p>通过 Flask 分页接口读取房源，可按区域、户型、装修及关键字筛选。</p>
      </div>
      <div class="source-status">
        <span class="status-light" :class="{ bad: !!error }"></span>
        {{ error ? '接口异常' : loading ? '正在读取' : '房源列表已加载' }}
      </div>
    </header>

    <section class="summary">
      <div class="metric"><span>当前数据集</span><strong>{{ formatCount(rows.length) }}</strong><small>已加载房源记录</small></div>
      <div class="metric"><span>筛选后房源</span><strong>{{ formatCount(filteredRows.length) }}</strong><small>按当前条件计算</small></div>
      <div class="metric"><span>平均总价</span><strong>{{ averagePrice }}</strong><small>万元 / 套</small></div>
      <div class="metric"><span>平均面积</span><strong>{{ averageArea }}</strong><small>平方米 / 套</small></div>
    </section>

    <section class="search-panel">
      <div class="section-heading">
        <div><h3>房源筛选</h3><small>筛选和分页不需要刷新网页</small></div>
        <button class="btn ghost" @click="resetFilters">清空条件</button>
      </div>
      <div class="filters">
        <label><span>区域</span>
          <select v-model="filters.department"><option value="">全部区域</option><option v-for="v in choices('department')" :key="v" :value="v">{{ v }}</option></select>
        </label>
        <label><span>户型</span>
          <select v-model="filters.type"><option value="">全部户型</option><option v-for="v in choices('type')" :key="v" :value="v">{{ v }}</option></select>
        </label>
        <label><span>装修</span>
          <select v-model="filters.gender"><option value="">全部装修</option><option v-for="v in choices('gender')" :key="v" :value="v">{{ v }}</option></select>
        </label>
        <label><span>搜索小区 / 描述</span>
          <input v-model.trim="filters.keyword" type="search" placeholder="例如：近地铁、阳光花园" />
        </label>
        <label><span>每页显示</span>
          <select v-model.number="pageSize"><option :value="10">10 条</option><option :value="20">20 条</option><option :value="50">50 条</option></select>
        </label>
      </div>
      <div class="filter-footer">
        <span>正在查看：{{ activeFiltersText }}</span>
        <button class="btn primary" :disabled="loading" @click="fetchAll">
          {{ loading ? '正在读取…' : '刷新房源' }}
        </button>
      </div>
    </section>

    <section class="listing-panel">
      <div class="section-heading">
        <div><h3>房源列表</h3><small>第 {{ currentPage }} / {{ totalPages }} 页 · 共 {{ filteredRows.length }} 条匹配</small></div>
        <small class="data-note">数据来源：Flask /api/data/cases</small>
      </div>
      <div v-if="error" class="notice error" role="alert">
        房源获取失败：{{ error }}。请确认 Flask 已启动，且后端配置为 DATA_SOURCE=mock。
      </div>
      <div v-else-if="loading" class="notice">正在从后端读取房源，请稍候…</div>
      <div v-else-if="!filteredRows.length" class="notice">没有匹配的房源。可以清空筛选条件再试。</div>
      <div v-else class="table-scroll">
        <table>
          <thead>
            <tr>
              <th>#</th><th>区域 / 小区</th><th>户型 / 装修</th>
              <th>面积</th><th>总价</th><th>房龄</th><th>挂牌日期</th><th>房源信息</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(item, i) in pagedRows" :key="item.detailUrl || (currentPage + '-' + i)">
              <td class="muted">{{ (currentPage - 1) * pageSize + i + 1 }}</td>
              <td><strong>{{ safe(item.department) }}</strong><span class="sub">{{ safe(item.docHospital) }}</span></td>
              <td><strong>{{ safe(item.type) }}</strong><span class="sub">{{ safe(item.gender) }}</span></td>
              <td>{{ numberWithUnit(item.height, '㎡') }}</td>
              <td class="accent">{{ numberWithUnit(item.weight, '万') }}</td>
              <td>{{ numberWithUnit(item.age, '年') }}</td>
              <td>{{ safe(item.time) }}</td>
              <td class="description">
                <span :title="item.content || ''">{{ safe(item.content) }}</span>
                <a v-if="isWebUrl(item.detailUrl)" :href="item.detailUrl" target="_blank" rel="noopener noreferrer">查看链接</a>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>第 {{ currentPage }} 页，共 {{ totalPages }} 页</span>
        <div class="pager-actions">
          <button class="btn ghost" :disabled="currentPage <= 1 || loading" @click="currentPage--">上一页</button>
          <button class="btn ghost" :disabled="currentPage >= totalPages || loading" @click="currentPage++">下一页</button>
        </div>
      </div>
    </section>
    <p class="tip">说明：当前版通过后端 offset/limit 接口分批读取数据，再在浏览器内筛选和分页；适合课程 Mock 演示。正式大数据量与服务端筛选功能需要后端提供相应参数支持。</p>
  </main>
</template>

<script>
import { fetchHousingRows } from '../api/housing';

const cleanNumber = value => {
  if (value === null || value === undefined || String(value).trim() === '') return null;
  const n = Number(String(value).replace(/[,㎡万]/g, ''));
  return Number.isFinite(n) ? n : null;
};

export default {
  name: 'HouseCases',
  data() {
    return {
      rows: [],
      loading: false,
      error: '',
      pageSize: 10,
      currentPage: 1,
      filters: { department: '', type: '', gender: '', keyword: '' }
    };
  },
  computed: {
    filteredRows() {
      const f = this.filters;
      return this.rows.filter(row => {
        if (f.department && String(row.department || '') !== f.department) return false;
        if (f.type && String(row.type || '') !== f.type) return false;
        if (f.gender && String(row.gender || '') !== f.gender) return false;
        const search = f.keyword.toLocaleLowerCase();
        if (search) {
          const haystack = [row.docHospital, row.content, row.department, row.type]
            .map(v => String(v || '')).join(' ').toLocaleLowerCase();
          if (!haystack.includes(search)) return false;
        }
        return true;
      });
    },
    totalPages() { return Math.max(1, Math.ceil(this.filteredRows.length / this.pageSize)); },
    pagedRows() {
      const from = (this.currentPage - 1) * this.pageSize;
      return this.filteredRows.slice(from, from + this.pageSize);
    },
    averagePrice() { return this.average('weight'); },
    averageArea() { return this.average('height'); },
    activeFiltersText() {
      const tags = [
        this.filters.department, this.filters.type,
        this.filters.gender, this.filters.keyword && ('关键词：' + this.filters.keyword)
      ].filter(Boolean);
      return tags.length ? tags.join(' / ') : '全部房源';
    }
  },
  watch: {
    'filters.department'() { this.currentPage = 1; },
    'filters.type'() { this.currentPage = 1; },
    'filters.gender'() { this.currentPage = 1; },
    'filters.keyword'() { this.currentPage = 1; },
    pageSize() { this.currentPage = 1; }
  },
  mounted() {
    ['department', 'type', 'gender'].forEach(key => {
      if (typeof this.$route.query[key] === 'string') {
        this.filters[key] = this.$route.query[key];
      }
    });
    this.fetchAll();
  },
  methods: {
    safe(value) { return value === null || value === undefined || value === '' ? '—' : value; },
    formatCount(value) { return Number(value || 0).toLocaleString('zh-CN'); },
    numberWithUnit(value, unit) { const n = cleanNumber(value); return n === null ? '—' : `${n} ${unit}`; },
    isWebUrl(value) { return typeof value === 'string' && /^https?:\/\//i.test(value); },
    average(key) {
      const nums = this.filteredRows.map(r => cleanNumber(r[key])).filter(n => n !== null);
      return nums.length ? (nums.reduce((a, b) => a + b, 0) / nums.length).toFixed(1) : '—';
    },
    choices(key) {
      return [...new Set(this.rows.map(r => String(r[key] || '').trim()).filter(Boolean))]
        .sort((a,b) => a.localeCompare(b,'zh-CN'));
    },
    resetFilters() {
      this.filters = {department:'', type:'', gender:'', keyword:''};
      this.currentPage = 1;
    },
    async fetchAll() {
      if (this.loading) return;
      this.loading = true;
      this.error = '';
      try {
        this.rows = await fetchHousingRows();
        this.currentPage = 1;
      } catch (error) {
        this.rows = [];
        this.error = error.response && error.response.data && error.response.data.message
          ? error.response.data.message : (error.message || '网络连接失败');
      } finally {
        this.loading = false;
      }
    }
  }
};
</script>

<style scoped>
.house-cases{min-height:calc(100vh - 100px);padding:26px 36px 45px;color:#e3efff;font-family:"Microsoft YaHei",Arial,sans-serif}
.page-intro,.section-heading,.filter-footer,.pagination{display:flex;justify-content:space-between;align-items:center;gap:15px}
.page-intro{margin-bottom:22px}.eyebrow{color:#54d8d1;font-size:11px;font-weight:700;letter-spacing:2.4px}
h2{font-size:28px;margin:7px 0 6px;color:#f7fbff}h3{font-size:17px;margin:0 0 5px;color:#f4fbff}
.page-intro p{color:#9ab1d2;font-size:13px;margin:0}.source-status{color:#aac5e0;font-size:12px;white-space:nowrap}
.status-light{display:inline-block;width:8px;height:8px;border-radius:50%;background:#47d7a2;margin-right:6px;box-shadow:0 0 12px #47d7a2}
.status-light.bad{background:#f08092;box-shadow:0 0 12px #f08092}
.summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:20px}
.metric,.search-panel,.listing-panel{border:1px solid rgba(93,153,201,.28);background:linear-gradient(145deg,rgba(16,43,76,.95),rgba(7,24,48,.94));box-shadow:0 10px 30px rgba(0,0,0,.1);border-radius:13px}
.metric{padding:16px 20px;display:flex;flex-direction:column;gap:7px}.metric span{font-size:12px;color:#a5c4db}.metric strong{font-size:26px;color:#f7fbff}.metric small,.section-heading small{font-size:11px;color:#789ab9}
.search-panel,.listing-panel{padding:20px;margin-bottom:20px}
.section-heading{margin-bottom:17px}
.filters{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}.filters label{display:flex;flex-direction:column;gap:7px;font-size:12px;color:#a9c8e1}
.filters select,.filters input{min-width:0;width:100%;box-sizing:border-box;background:#09223e;color:#e8f6ff;border:1px solid #355977;border-radius:8px;padding:10px 11px;outline:none;font:inherit}
.filters select:focus,.filters input:focus{border-color:#4dd1db}
.filter-footer{margin-top:17px;color:#8dafcb;font-size:12px}
.btn{border-radius:8px;padding:9px 16px;cursor:pointer;font-size:12px;font-weight:600;white-space:nowrap}
.btn.primary{border:1px solid #50bcca;background:#176a88;color:#fff}.btn.ghost{border:1px solid #426581;background:rgba(28,60,94,.5);color:#d4e9ff}
.btn:disabled{opacity:.4;cursor:not-allowed}
.table-scroll{overflow-x:auto}.listing-panel table{width:100%;border-collapse:collapse;min-width:930px;text-align:left;font-size:12px}
th{background:#102e4d;color:#a9c7e3;font-weight:600;padding:14px 11px;white-space:nowrap}
td{padding:13px 11px;border-bottom:1px solid rgba(108,155,195,.14);color:#d0e2f7;white-space:nowrap}
td strong{display:block;font-size:12px;color:#f1f7ff}td .sub{display:block;color:#819dbb;font-size:11px;margin-top:5px}
td.muted{color:#8099b2}td.accent{color:#6bd5cd;font-weight:700}
td.description{max-width:230px;white-space:normal}td.description span{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:220px}
td.description a{color:#66badf;display:inline-block;margin-top:7px;font-size:11px}
tbody tr:hover{background:rgba(60,116,167,.13)}
.pagination{margin-top:17px;color:#96b1cc;font-size:12px}
.pager-actions{display:flex;gap:8px}.notice{padding:30px 12px;text-align:center;color:#9dbad5;border:1px dashed #315372;border-radius:9px;font-size:13px}
.notice.error{color:#ffc0c8;border-color:#a94e64}.tip{color:#7c98b5;font-size:11px;line-height:1.8}
@media(max-width:1100px){.filters{grid-template-columns:repeat(3,minmax(0,1fr))}.summary{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:690px){.house-cases{padding:18px}.page-intro{align-items:flex-start;flex-direction:column}.filters{grid-template-columns:repeat(2,minmax(0,1fr))}.summary{grid-template-columns:repeat(2,minmax(0,1fr))}.metric strong{font-size:21px}}
</style>
