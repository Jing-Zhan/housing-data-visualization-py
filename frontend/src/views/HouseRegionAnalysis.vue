<template>
  <main class="regional">
    <header><div class="eyebrow">HOUSING / REGIONAL ANALYSIS</div>
      <h2>区域房源热度分析</h2>
      <p>按区域比较房源量与挂牌均价。此页为区域热度图，不是区县地理边界地图。</p>
    </header>
    <div class="tools">
      <label>显示指标
        <select v-model="metric"><option value="count">房源数量（套）</option><option value="price">平均挂牌总价（万元）</option></select>
      </label>
      <button type="button" :disabled="loading" @click="loadData">{{ loading ? '加载中…' : '刷新数据' }}</button>
    </div>
    <div v-if="error" class="notice">{{ error }}</div>
    <div v-else-if="!rows.length" class="notice">{{ loading ? '正在加载房源' : '暂无区域数据' }}</div>
    <div v-else class="region-grid">
      <div class="region-card" v-for="r in regions" :key="r.name"
           :style="{ background: shade(r) }">
        <strong>{{ r.name }}</strong><span>{{ metric === 'count' ? r.count + ' 套' : (r.price === null ? '暂无价格' : r.price.toFixed(1) + ' 万元') }}</span>
        <small>房源 {{ r.count }} 套 · 均价 {{ r.price === null ? '—' : r.price.toFixed(1) + ' 万元' }}</small>
      </div>
    </div>
    <p class="tip">统计来源：GET /api/data/cases。挂牌总价不是成交价，Mock 数据仅用于测试。</p>
  </main>
</template>

<script>
import { fetchHousingRows, houseNumber } from '../api/housing';
export default {
  name: 'HouseRegionAnalysis',
  data() { return { rows: [], loading: false, error: '', metric: 'count' }; },
  computed: {
    regions() {
      const grouped = {};
      this.rows.forEach(row => {
        const name = String(row.department || '未填写');
        if (!grouped[name]) grouped[name] = { name, count: 0, totalPrice: 0, validPrice: 0 };
        grouped[name].count++;
        const n = houseNumber(row.weight);
        if (n !== null) { grouped[name].totalPrice += n; grouped[name].validPrice++; }
      });
      return Object.values(grouped).map(r => ({
        name: r.name, count: r.count, price: r.validPrice ? r.totalPrice / r.validPrice : null
      })).sort((a, b) => b.count - a.count);
    },
    maxValue() {
      const values = this.regions.map(r => this.metric === 'count' ? r.count : (r.price || 0));
      return Math.max(1, ...values);
    }
  },
  mounted() { this.loadData(); },
  methods: {
    shade(row) {
      const n = this.metric === 'count' ? row.count : (row.price || 0);
      const opacity = (0.13 + 0.65 * n / this.maxValue).toFixed(2);
      return `rgba(61,189,194,${opacity})`;
    },
    async loadData() {
      if (this.loading) return;
      this.loading = true;
      this.error = '';
      try { this.rows = await fetchHousingRows(); }
      catch (e) { this.rows = []; this.error = e.message || '房源读取失败'; }
      finally { this.loading = false; }
    }
  }
};
</script>

<style scoped>
.regional{padding:28px;color:#e7f4ff;font-family:'Microsoft YaHei',sans-serif;min-height:75vh}
.eyebrow{letter-spacing:2.5px;font-size:11px;color:#58d8d0}
h2{font-size:27px;margin:8px 0}p{font-size:13px;color:#a2bad4}
.tools{display:flex;align-items:end;gap:16px;margin:24px 0}
label{font-size:13px;display:flex;gap:8px;flex-direction:column}
select,button{border:1px solid #3c6383;border-radius:7px;background:#153555;color:#eaf7ff;padding:10px}
.region-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px}
.region-card{min-height:140px;border-radius:12px;border:1px solid #5084a1;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:10px;box-shadow:0 5px 20px #0002}
.region-card strong{font-size:21px}.region-card span{font-size:25px;font-weight:bold}.region-card small{font-size:11px;color:#d9eff6}
.notice{padding:20px;border:1px solid #476782;border-radius:8px}
.tip{font-size:12px;color:#8aaac7;line-height:1.8;margin-top:22px}
@media(max-width:850px){.region-grid{grid-template-columns:repeat(2,1fr)}}
@media(max-width:600px){.region-grid{grid-template-columns:1fr}}
</style>
