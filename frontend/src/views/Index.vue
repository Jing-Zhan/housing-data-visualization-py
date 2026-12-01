<template>
  <div class="housing-dashboard">
    <div class="dashboard-intro">
      <div>
        <div class="eyebrow">HOUSING DATA · DASHBOARD</div>
        <h2>城市二手房数据分析大屏</h2>
        <p>区域 · 户型 · 房龄 · 面积 · 总价 · 房源特征</p>
      </div>
      <div class="status" :class="{ bad: !!error }">
        <span class="status-dot"></span>
        {{ error ? '数据连接异常' : loading ? '数据加载中' : '已连接房源数据' }}
        <small v-if="updatedAt">{{ updatedAt }}</small>
      </div>
    </div>

    <div class="toolbar">
      <label v-for="field in filterFields" :key="field.key" class="filter">
        <span>{{ field.label }}</span>
        <select v-model="filters[field.key]">
          <option value="">全部{{ field.label }}</option>
          <option v-for="opt in optionValues(field.key)" :key="opt" :value="opt">{{ opt }}</option>
        </select>
      </label>
      <button class="quiet-btn" type="button" @click="openDetails">查看筛选房源</button>
      <button class="quiet-btn" type="button" @click="resetFilters">重置筛选</button>
      <button class="primary-btn" type="button" :disabled="loading" @click="loadData">{{ loading ? '加载中…' : '刷新数据' }}</button>
    </div>

    <div v-if="error" class="notice" role="alert">
      无法加载房源数据：{{ error }}。请确认 Flask 后端在 5000 端口运行，并检查前端代理配置。
    </div>
    <div v-if="!loading && !error && !allRows.length" class="notice">当前数据源没有房源记录。</div>
    <div v-if="!loading && !error && allRows.length && !filteredRows.length" class="notice">当前筛选条件下没有匹配的房源。</div>

    <section class="kpis" aria-label="房源指标">
      <div v-for="stat in kpis" :key="stat.label" class="kpi">
        <span>{{ stat.label }}</span><strong>{{ stat.value }}</strong><small>{{ stat.note }}</small>
      </div>
    </section>

    <div class="chart-grid">
      <section v-for="item in chartDefs" :key="item.id" class="chart-panel">
        <div class="panel-header"><h3>{{ item.title }}</h3><span>{{ item.subtitle }}</span></div>
        <div class="echart" :ref="item.id" :aria-label="item.title" role="img"></div>
      </section>
    </div>

    <section class="listing-panel">
      <div class="panel-header"><h3>房源明细预览</h3><span>显示筛选后的前 12 条 · 共 {{ filteredRows.length }} 条</span></div>
      <div class="table-scroll">
        <table>
          <thead><tr><th>区域</th><th>小区</th><th>户型</th><th>装修</th><th>房龄</th><th>面积</th><th>总价</th><th>挂牌日期</th></tr></thead>
          <tbody>
            <tr v-for="(house,i) in filteredRows.slice(0, 12)" :key="house.detailUrl || i">
              <td>{{ house.department || '—' }}</td><td>{{ house.docHospital || '—' }}</td>
              <td>{{ house.type || '—' }}</td><td>{{ house.gender || '—' }}</td>
              <td>{{ formatNumber(house.age,'年') }}</td><td>{{ formatNumber(house.height,'㎡') }}</td>
              <td>{{ formatNumber(house.weight,'万') }}</td><td>{{ house.time || '—' }}</td>
            </tr>
            <tr v-if="!filteredRows.length"><td colspan="8" class="empty">暂无房源</td></tr>
          </tbody>
        </table>
      </div>
      <p class="footnote">数据来自本项目 Flask API；图表随当前筛选条件实时更新。图表统计以已加载记录为准。</p>
    </section>
  </div>
</template>

<script>
import { fetchHousingRows } from '../api/housing';
import * as echarts from 'echarts';

const COLORS = ['#42d6d1','#6da6ff','#f7b874','#b49afb','#8bd9a2','#f27e9b','#77c7e5','#efcf7b'];
const TEXT = '#d7e7ff';
const AXIS = '#6e829f';
const numeric = v => {
  const n = Number(String(v == null ? '' : v).replace(/[,㎡万]/g, ''));
  return Number.isFinite(n) && String(v == null ? '' : v).trim() !== '' ? n : null;
};
const tally = (rows, key) => {
  const counts = new Map();
  rows.forEach(r => { const name = String(r[key] || '未填写'); counts.set(name, (counts.get(name) || 0) + 1); });
  return [...counts].map(([name,value]) => ({name,value})).sort((a,b) => b.value - a.value);
};
const bucket = (rows, key, steps, labels) => {
  const counts = labels.map(name => ({name,value:0}));
  rows.forEach(r => { const n = numeric(r[key]); if (n === null) return;
    const i = steps.findIndex(max => n <= max); counts[i < 0 ? counts.length - 1 : i].value += 1;
  });
  return counts;
};
const average = (rows,key) => {
  const numbers = rows.map(r=>numeric(r[key])).filter(n=>n!==null);
  return numbers.length ? numbers.reduce((a,b)=>a+b,0)/numbers.length : null;
};
const bgAxis = { axisLine:{lineStyle:{color:AXIS}}, axisLabel:{color:TEXT, fontSize:11}, axisTick:{show:false} };

export default {
  name: 'Index',
  data() {
    return {
      allRows: [], loading: false, error: '', updatedAt: '',
      filters: {department:'', type:'', gender:'', time:''},
      filterFields: [{key:'department',label:'区域'},{key:'type',label:'户型'},{key:'gender',label:'装修'},{key:'time',label:'挂牌日期'}],
      chartDefs: [
        {id:'age',title:'01 / 房龄分布',subtitle:'按房龄分段'},
        {id:'layout',title:'02 / 户型分布',subtitle:'房源数量'},
        {id:'region',title:'03 / 区域房源分布',subtitle:'各区房源量'},
        {id:'decor',title:'04 / 装修类型占比',subtitle:'装修类别'},
        {id:'area',title:'05 / 建筑面积分布',subtitle:'单位：㎡'},
        {id:'price',title:'06 / 挂牌总价分布',subtitle:'单位：万元'},
        {id:'trend',title:'07 / 挂牌日期分布',subtitle:'按日期统计'},
        {id:'average',title:'08 / 各区域平均总价',subtitle:'单位：万元'},
        {id:'keywords',title:'09 / 房源卖点关键词',subtitle:'描述命中次数'}
      ]
    };
  },
  computed: {
    filteredRows() {
      return this.allRows.filter(r => Object.keys(this.filters).every(k => !this.filters[k] || String(r[k] || '') === this.filters[k]));
    },
    kpis() {
      const rows = this.filteredRows, a = average(rows,'height'), p = average(rows,'weight');
      const mainType = tally(rows,'type')[0], mainArea = tally(rows,'department')[0];
      return [
        {label:'房源总量',value:rows.length.toLocaleString('zh-CN'),note:'当前筛选结果'},
        {label:'平均建筑面积',value:a===null?'—':a.toFixed(1)+' ㎡',note:'有效面积均值'},
        {label:'平均挂牌总价',value:p===null?'—':p.toFixed(1)+' 万',note:'有效总价均值'},
        {label:'热门户型',value:mainType ? mainType.name : '—',note:mainType ? mainType.value+' 套' : '无数据'},
        {label:'热门区域',value:mainArea ? mainArea.name : '—',note:mainArea ? mainArea.value+' 套' : '无数据'}
      ];
    }
  },
  watch: {filteredRows() { this.$nextTick(this.drawCharts); }},
  created() { this._chartInstances = Object.create(null); },
  mounted() { window.addEventListener('resize',this.onResize); this.loadData(); },
  beforeDestroy() { window.removeEventListener('resize',this.onResize); Object.keys(this._chartInstances).forEach(k=>this._chartInstances[k].dispose()); },
  methods: {
    optionValues(key) {
      return [...new Set(this.allRows.map(r => String(r[key] || '')).filter(Boolean))].sort((a,b) => a.localeCompare(b,'zh-CN'));
    },
    resetFilters() { Object.keys(this.filters).forEach(k=>{this.filters[k]='';}); },
    openDetails() {
      const query = {};
      ['department','type','gender'].forEach(k => { if (this.filters[k]) query[k] = this.filters[k]; });
      this.$router.push({ path: '/houses', query });
    },
    formatNumber(value,unit) { const n=numeric(value); return n===null?'—':`${n}${unit}`; },
    onResize() { Object.keys(this._chartInstances).forEach(k=>this._chartInstances[k].resize()); },
    async loadData() {
      if (this.loading) return;
      this.loading=true; this.error='';
      try {
        // 统一读取接口：与房源明细使用同一后端数据源和分页逻辑。
        const rows = await fetchHousingRows();
        this.allRows=rows;
        this.updatedAt=new Date().toLocaleString('zh-CN',{hour12:false});
      } catch(e) { this.error=(e && e.response && e.response.data && e.response.data.message) || e.message || '网络异常'; this.allRows=[]; }
      finally {this.loading=false; this.$nextTick(this.drawCharts);}
    },
    optionBase(title) {
      return {color:COLORS,backgroundColor:'transparent',animationDuration:450,
        tooltip:{trigger:'item',backgroundColor:'#102540',borderColor:'#325473',textStyle:{color:TEXT}},
        grid:{left:55,right:20,top:32,bottom:45,containLabel:false},
        textStyle:{color:TEXT}, title:{show:false,text:title},
        xAxis:{...bgAxis,axisLabel:{color:TEXT,fontSize:10,interval:0,rotate:20},splitLine:{show:false}},
        yAxis:{...bgAxis,splitLine:{lineStyle:{color:'rgba(150,190,235,.1)'}}} };
    },
    chart(id,option) {
      const el=this.$refs[id] && this.$refs[id][0];
      if (!el) return;
      if (!this._chartInstances[id]) this._chartInstances[id]=echarts.init(el);
      this._chartInstances[id].setOption(option,true);
    },
    bar(id,data,horizontal=false) {
      const o=this.optionBase(id);const d=data.slice(0,10);
      o.xAxis=horizontal ? {...bgAxis,type:'value'} : {...bgAxis,type:'category',data:d.map(v=>v.name),axisLabel:{color:TEXT,rotate:20,fontSize:10}};
      o.yAxis=horizontal ? {...bgAxis,type:'category',data:d.map(v=>v.name).reverse(),axisLabel:{color:TEXT,fontSize:10}} : {...bgAxis,type:'value',minInterval:1,splitLine:{lineStyle:{color:'rgba(150,190,235,.10)'}}};
      o.series=[{type:'bar',barMaxWidth:30,data:(horizontal?d.slice().reverse():d).map((v,i)=>({value:v.value,itemStyle:{color:COLORS[i%COLORS.length],borderRadius:horizontal?[0,6,6,0]:[6,6,0,0]}}))}];
      o.tooltip={...o.tooltip,trigger:'axis'};
      this.chart(id,o);
    },
    donut(id,data) {
      const o=this.optionBase(id);delete o.xAxis;delete o.yAxis;delete o.grid;
      o.legend={bottom:0,textStyle:{color:TEXT,fontSize:10},type:'scroll'};
      o.series=[{type:'pie',radius:['42%','68%'],center:['50%','43%'],label:{color:TEXT,fontSize:10,formatter:'{b} {d}%'},data}];
      this.chart(id,o);
    },
    drawCharts() {
      if (this.loading || this.error) return;
      const rows=this.filteredRows;
      this.donut('age',bucket(rows,'age',[5,10,15,20,30,Infinity],['5年内','5–10年','10–15年','15–20年','20–30年','30年以上']));
      this.bar('layout',tally(rows,'type'),true);
      this.bar('region',tally(rows,'department'));
      this.donut('decor',tally(rows,'gender'));
      this.bar('area',bucket(rows,'height',[60,90,120,150,200,Infinity],['≤60','60–90','90–120','120–150','150–200','200以上']));
      this.bar('price',bucket(rows,'weight',[200,400,600,800,1000,Infinity],['≤200','200–400','400–600','600–800','800–1000','1000以上']));
      const trend=tally(rows,'time').sort((a,b)=>a.name.localeCompare(b.name));
      const t=this.optionBase('trend');t.xAxis={...bgAxis,type:'category',data:trend.map(x=>x.name),axisLabel:{color:TEXT,rotate:35,fontSize:10}};
      t.yAxis={...bgAxis,type:'value',minInterval:1,splitLine:{lineStyle:{color:'rgba(150,190,235,.1)'}}};
      t.series=[{type:'line',smooth:true,symbolSize:5,areaStyle:{color:'rgba(66,214,209,.13)'},lineStyle:{width:3,color:COLORS[0]},itemStyle:{color:COLORS[0]},data:trend.map(x=>x.value)}];t.tooltip={...t.tooltip,trigger:'axis'};
      this.chart('trend',t);
      const groups=tally(rows,'department').slice(0,8).map(s=>({name:s.name,value:average(rows.filter(r=>String(r.department||'未填写')===s.name),'weight')})).filter(s=>s.value!==null);
      this.bar('average',groups.map(s=>({name:s.name,value:Math.round(s.value*10)/10})));
      const keywords=['满五唯一','近地铁','学区','精装','南北通透','低楼层','电梯房','拎包入住'];
      const hit=keywords.map(name=>({name,value:rows.filter(r=>String(r.content||'').includes(name)).length})).filter(x=>x.value>0).sort((a,b)=>b.value-a.value);
      this.bar('keywords',hit.length?hit:[{name:'暂无命中',value:0}],true);
      this.$nextTick(this.onResize);
    }
  }
};
</script>

<style scoped>
.housing-dashboard{color:#e6f1ff;padding:10px 12px 36px;max-width:1800px;margin:auto;font-family:'Microsoft YaHei',sans-serif}
.dashboard-intro{display:flex;justify-content:space-between;gap:18px;align-items:center;margin:4px 0 17px;padding:12px 14px;border-bottom:1px solid rgba(100,171,229,.3)}
.eyebrow{font-size:10px;letter-spacing:3px;color:#58d8d0;font-weight:700}.dashboard-intro h2{font-size:25px;letter-spacing:1px;margin:6px 0}.dashboard-intro p{color:#91aaca;font-size:12px;margin:0}
.status{font-size:12px;color:#a5ebd1;text-align:right;white-space:nowrap}.status small{display:block;margin-top:6px;color:#8ea7c8}.status.bad{color:#ffabb8}.status-dot{width:8px;height:8px;display:inline-block;border-radius:50%;background:currentColor;margin-right:6px}
.toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:end;padding:12px;margin-bottom:14px;background:rgba(14,37,69,.78);border:1px solid rgba(73,124,173,.33);border-radius:12px}
.filter{display:flex;flex-direction:column;gap:6px;min-width:140px;flex:1;font-size:12px;color:#a4bedf}.filter select{border:1px solid #355476;background:#10294b;color:#eef7ff;border-radius:7px;min-height:35px;padding:6px 9px;max-width:100%}
.quiet-btn,.primary-btn{min-height:35px;border-radius:7px;padding:0 15px;cursor:pointer;font-size:12px}.quiet-btn{color:#d4e6fb;background:#1b385b;border:1px solid #395677}.primary-btn{color:#042e39;background:#4ee2d7;border:0;font-weight:bold}.primary-btn:disabled{opacity:.5;cursor:wait}
.notice{margin-bottom:12px;padding:12px 16px;border-radius:8px;border:1px solid #a57644;color:#ffddab;background:rgba(111,68,33,.2);font-size:13px}
.kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin-bottom:14px}.kpi{min-width:0;background:linear-gradient(135deg,rgba(17,47,85,.94),rgba(11,28,55,.92));border:1px solid rgba(84,147,198,.4);border-radius:12px;padding:17px 14px;box-shadow:inset 0 1px rgba(131,213,255,.08)}.kpi span{color:#8fb5d5;font-size:12px;display:block}.kpi strong{font-size:23px;font-weight:700;color:#5ae6d8;display:block;margin:8px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.kpi small{color:#849bb9;font-size:10px}
.chart-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.chart-panel,.listing-panel{border-radius:12px;background:linear-gradient(145deg,rgba(16,41,75,.94),rgba(7,23,49,.96));border:1px solid rgba(76,135,192,.38);box-shadow:0 12px 24px rgba(0,0,0,.11)}.chart-panel{min-width:0;padding:12px}.panel-header{display:flex;gap:10px;align-items:baseline;justify-content:space-between;padding:4px 4px 12px;border-bottom:1px solid rgba(93,151,200,.15)}.panel-header h3{font-size:14px;color:#dceeff;margin:0;letter-spacing:.5px}.panel-header span{color:#7798ba;font-size:10px;white-space:nowrap}.echart{width:100%;height:242px}
.listing-panel{margin-top:12px;padding:14px}.table-scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:790px;font-size:12px}th{color:#79d3db;background:rgba(64,126,163,.14);font-weight:500}td,th{text-align:left;padding:12px 10px;border-bottom:1px solid rgba(114,163,198,.16)}td{color:#d1e0f4}tbody tr:hover{background:rgba(77,144,189,.1)}.empty{text-align:center;color:#9eb4cf}.footnote{color:#708da9;font-size:11px;margin:13px 4px 0}
@media(max-width:1100px){.kpis{grid-template-columns:repeat(3,minmax(0,1fr))}.chart-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:720px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.chart-grid{grid-template-columns:1fr}.dashboard-intro{align-items:flex-start;flex-direction:column}.dashboard-intro h2{font-size:20px}.filter{min-width:calc(50% - 10px)}}
</style>
