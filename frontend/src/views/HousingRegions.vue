<template>
  <section class="page-shell region-page">
    <!-- The drawer handle stays in the top-right position of the original refresh button. -->
    <div class="region-drawer" :class="{ 'is-collapsed': !regionFilterExpanded }">
      <button type="button" class="region-drawer-handle"
        :aria-expanded="regionFilterExpanded ? 'true' : 'false'"
        aria-controls="region-filter-content"
        :aria-label="regionFilterExpanded ? '收起区域筛选与指标' : '展开区域筛选与指标'"
        @click="regionFilterExpanded=!regionFilterExpanded">
        <span>{{ regionFilterExpanded ? '收起' : '展开' }}</span>
        <span class="region-drawer-chevron" aria-hidden="true">{{ regionFilterExpanded ? '⌃' : '⌄' }}</span>
      </button>
      <div class="region-drawer-viewport"
        :aria-hidden="!regionFilterExpanded" :inert="!regionFilterExpanded">
        <article id="region-filter-content" class="section-card region-filters compact-region-filter">
          <div class="region-toolbar">
            <h2>区域筛选与指标</h2>
          </div>
      <div class="region-kpi-grid">
        <div class="region-kpi"><span>筛选条件</span><strong>{{ activeFilterCount ? activeFilterCount+' 项' : '全部' }}</strong></div>
        <div class="region-kpi"><span>匹配房源</span><strong>{{ filteredRows.length.toLocaleString('zh-CN') }}</strong><small>套</small></div>
        <div class="region-kpi"><span>平均总价</span><strong>{{ averagePrice }}</strong><small>万元 / 套</small></div>
        <div class="region-kpi"><span>覆盖区域</span><strong>{{ covered }}</strong><small>个区县</small></div>
      </div>
      <div class="region-filter-grid">
        <label class="field-stack"><span>地图着色</span>
          <select v-model="metric" @change="updateMap"><option value="count">房源数量（套）</option><option value="price">平均总价（万元）</option></select>
        </label>
        <div v-for="f in definitions" :key="f.key" class="field-stack">
          <span>{{f.title}}</span>
          <div v-if="isMultiKey(f.key)" class="region-multi">
            <button type="button" class="region-multi-toggle" :aria-expanded="openMulti===f.key?'true':'false'" @click="openMulti=openMulti===f.key?'':f.key">
              {{ filterLabel(draftFilters,f.key)||f.placeholder }} <svg class="filter-select-chevron" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">
                <path d="m3.5 6 4.5 4 4.5-4" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </button>
            <div v-if="openMulti===f.key" class="region-multi-menu" role="group" :aria-label="f.title">
              <label v-for="opt in choices(f.key)" :key="opt.value" class="region-multi-option">
                <input type="checkbox" :checked="selectedValues(draftFilters,f.key).includes(opt.value)"
                  :disabled="opt.disabled" @change="setDraftChoice(f.key,opt.value)">
                <span>{{f.key==='year'?opt.value+'年':opt.value}}（{{opt.count}} 套）</span>
              </label>
              <button type="button" class="region-multi-done" @click="openMulti=''">完成</button>
            </div>
          </div>
          <select v-else :aria-label="f.title" v-model="draftFilters[f.key]"
            :disabled="f.key==='date' && selectedValues(draftFilters,'time').length!==1" @change="onDraftChange(f.key)">
            <option value="">{{f.key==='date' && selectedValues(draftFilters,'time').length!==1?'先选一个月份':f.placeholder}}</option>
            <option v-for="opt in choices(f.key)" :key="opt.value" :value="opt.value" :disabled="opt.disabled">
              {{opt.value}}（{{opt.count}} 套）
            </option>
          </select>
        </div>
      </div>
      <div class="region-filter-actions">
        <button type="button" class="ui-btn" :disabled="loading" @click="load">{{loading?'正在更新…':'刷新区域数据'}}</button>
        <button type="button" class="ui-btn" @click="reset">重置</button>
        <button type="button" class="ui-btn primary" @click="applyFilters">应用筛选</button>
      </div>
      <p v-if="!complete && rows.length" class="region-sample">当前展示已读取 {{ rows.length }} / {{ sourceTotal }} 套房源的分析结果。</p>
        </article>
      </div>
    </div>

    <article class="section-card map-card">
      <div class="card-heading"><h2>北京行政区划 · {{ metricLabel }}</h2>
        <div class="map-heading-actions"><span class="map-hint">滚轮缩放 · 按住拖动 · 点击区县</span>
          <button type="button" class="ui-btn reset-map-btn" :disabled="!mapReady" @click="resetView">复位地图</button></div></div>
      <div v-if="error" class="status-note error" role="alert">统计接口请求失败：{{ error }}</div>
      <div class="map-layout">
        <div class="map-panel">
          <div v-show="mapReady" ref="map" class="district-map" role="img" aria-label="北京市区县房源数据着色地图"></div>
          <div v-if="!mapReady" class="map-loading">
            <strong>{{ mapError ? '地图边界暂不可用' : '正在加载北京区县边界…' }}</strong>
            <p v-if="mapError">{{ mapError }}</p>
            <p v-else>边界文件用于绘制真实区县轮廓，房源统计由本地 Flask 接口提供。</p>
            <button v-if="mapError" class="ui-btn primary" @click="loadBoundary">重试地图加载</button>
          </div>
          <div v-if="mapReady" class="map-footnote">灰色区县：当前筛选条件下没有房源 · 地图边界：{{ mapSource }}</div>
        </div>
        <aside class="region-side">
          <div class="selected-details">
            <span class="small-label">{{ selected ? '当前选中区域' : '区域概览' }}</span>
            <h3>{{ selected || '点击地图中的区县' }}</h3>
            <template v-if="selected">
              <p v-if="selectedDistrict !== selected" class="mini-note">{{selectedDistrict ? '所属行政区：' + selectedDistrict : '暂无已确认的行政区归属'}}</p>
              <div class="detail-line"><span>房源数量</span><strong>{{ selectedGroup ? selectedGroup.count : 0 }} 套</strong></div>
              <div class="detail-line"><span>平均总价</span><strong>{{ selectedGroup && selectedGroup.count ? selectedGroup.avgWeight.toFixed(1)+' 万元' : '—' }}</strong></div>
              <div class="detail-line"><span>平均建筑面积</span><strong>{{ selectedGroup && selectedGroup.count ? selectedGroup.avgHeight.toFixed(1)+' ㎡' : '—' }}</strong></div>
              <router-link class="detail-link" :to="housesRoute">查看该区房源明细 →</router-link>
              <button class="ui-btn clear-select" @click="clearSelected">取消选中</button>
            </template>
            <p v-else class="mini-note">地图与右侧排行来自同一聚合接口，点击任一行政区查看具体指标。</p>
          </div>
          <h3 class="rank-head">{{ metricLabel }}排行</h3>
          <div class="ranking-scroll">
            <button v-for="(r,i) in rankings" :key="r.name" type="button" class="rank-line" :class="{active:regionSelection.includes(r.name)}" @click="selectDistrict(r.name)">
              <span class="rank-name">{{ i+1 }}. {{ r.name }}</span>
              <span class="rank-track"><span :style="{width:(r.value/maxValue*100)+'%'}"></span></span>
              <strong>{{ readable(r.value) }}</strong>
            </button>
            <div v-if="!rankings.length" class="empty-rank">{{ loading ? '加载中…' : '没有符合条件的区域记录' }}</div>
          </div>
        </aside>
      </div>
    </article>
    <p class="region-note">统计说明：区域指标根据当前筛选房源计算；平均总价为房源总价均值。北京区县边界支持点击筛选。</p>
  </section>
</template>

<script>
import * as echarts from 'echarts';
import { getChartRows, houseNumber } from '../api/housing';
import { BLANK_FILTERS, filterDefinitions, normalizedQuery, serializeFilters, filtersEqual, cloneFilters, isMultiKey, selectedValues, hasSelection, toggleSelection, filterLabel,
  housingFacetOptions, rowsWithoutDimension } from '../utils/housingFilters';
import { BEIJING_MAP_NAME, loadBeijingMap, listingDistrict, normalizeDistrict, readMapView, resetMapView } from '../utils/beijingMap';

const MAP_NAME = BEIJING_MAP_NAME;
const normalize = normalizeDistrict;
export default {
  name: 'HousingRegions',
  data() {
    const filters=normalizedQuery(this.$route.query||{});
    return {
      rows:[], sourceTotal:0, complete:false, loading:false, error:'',
      mapError:'', mapReady:false, mapSource:'', mapPoints:0,
      metric:'count', regionFilterExpanded:true, openMulti:'', filters, draftFilters:cloneFilters(filters), definitions:filterDefinitions,
      selected:selectedValues(filters,'department')[0]||'', mapChart:null, mapGeo:null, themeListener:null,
      resizeObserver:null, resizeListener:null, sequence:0
    };
  },
  computed: {
    metricLabel(){return this.metric==='count'?'房源数量':'平均总价';},
    mapDistricts(){
      return new Set((this.mapGeo ? this.mapGeo.features : []).map(feature=>normalize(feature.properties.name)));
    },
    regionSelection(){return selectedValues(this.filters,'department').map(normalize);},
    filteredRows(){
      return rowsWithoutDimension(this.rows,this.filters,'department').filter(row =>
        !this.regionSelection.length || this.regionSelection.includes(normalize(row.department)) ||
        this.regionSelection.includes(listingDistrict(row.department)));
    },
    activeFilterCount(){return Object.keys(BLANK_FILTERS).filter(key=>hasSelection(this.filters,key)).length;},
    averagePrice(){
      const numbers=this.filteredRows.map(row=>houseNumber(row.weight)).filter(v=>v!==null);
      return numbers.length?(numbers.reduce((a,b)=>a+b,0)/numbers.length).toFixed(1):'—';
    },
    groups(){
      return this.groupRows(rowsWithoutDimension(this.rows,this.filters,'department'), row=>normalize(row.department));
    },
    districtGroups(){
      return this.groupRows(this.filteredRows,row=>listingDistrict(row.department))
        .filter(group=>this.mapDistricts.has(group.name));
    },
    selectedDistrict(){
      const district=listingDistrict(this.selected);
      return this.mapDistricts.has(district) ? district : '';
    },
    total(){return this.filteredRows.length;},
    covered(){return this.districtGroups.length;},
    rankings(){
      return this.groups.map(g=>({...g,value:this.metric==='count'?g.count:g.avgWeight}))
        .filter(g=>g.count>0)
        .sort((a,b)=>b.value-a.value||a.name.localeCompare(b.name,'zh-CN'));
    },
    maxValue(){return Math.max(1,...this.rankings.map(g=>g.value));},
    selectedGroup(){
      const groups=this.selectedDistrict===this.selected ? this.districtGroups : this.groups;
      return groups.find(g=>g.name===normalize(this.selected));
    },
    housesRoute(){
      const selection=normalize(this.selected);
      const departments=[...new Set(this.filteredRows
        .filter(row=>normalize(row.department)===selection || listingDistrict(row.department)===selection)
        .map(row=>row.department).filter(Boolean))];
      const query=serializeFilters({...this.filters,department:departments.length ? departments : [selection]});
      
      return {path:'/houses',query};
    }
  },
  watch: {
    '$route.query':{deep:true,handler(query){
      const next=normalizedQuery(query||{});
      if(filtersEqual(this.filters,next))return;
      this.filters=next;
      this.draftFilters=cloneFilters(next);
      this.selected=selectedValues(next,'department')[0]||'';
    }},
    filters:{deep:true,handler(value){
      const names=selectedValues(value,'department');
      if(!names.includes(this.selected))this.selected=names[0]||'';
      this.$nextTick(this.updateMap);
      this.syncRoute();
    }},
    districtGroups(){this.$nextTick(this.updateMap);},
    metric(){this.$nextTick(this.updateMap);}
  },
  mounted(){
    this.load();
    this.loadBoundary();
    this.themeListener=()=>this.updateMap();
    window.addEventListener('housing-theme-change',this.themeListener);
    this.resizeListener=()=>{if(this.mapChart)this.mapChart.resize();};
    window.addEventListener('resize',this.resizeListener);
    if(window.ResizeObserver){
      this.resizeObserver=new ResizeObserver(this.resizeListener);
      this.resizeObserver.observe(this.$el);
    }
  },
  beforeDestroy(){
    window.removeEventListener('housing-theme-change',this.themeListener);
    window.removeEventListener('resize',this.resizeListener);
    if(this.resizeObserver)this.resizeObserver.disconnect();
    if(this.mapChart){this.mapChart.dispose();this.mapChart=null;}
  },
  methods: {
    groupRows(rows,key){
      const map=new Map();
      rows.forEach(row=>{
        const name=key(row);
        if(!name)return;
        if(!map.has(name))map.set(name,{name,count:0,sumWeight:0,nWeight:0,sumHeight:0,nHeight:0});
        const group=map.get(name);
        group.count++;
        const price=houseNumber(row.weight),area=houseNumber(row.height);
        if(price!==null){group.sumWeight+=price;group.nWeight++;}
        if(area!==null){group.sumHeight+=area;group.nHeight++;}
      });
      return [...map.values()].map(g=>({
        name:g.name,count:g.count,
        avgWeight:g.nWeight?g.sumWeight/g.nWeight:0,
        avgHeight:g.nHeight?g.sumHeight/g.nHeight:0
      }));
    },

    readable(value){return this.metric==='count'?`${Math.round(value)} 套`:`${value.toFixed(1)} 万`;},
    activeQuery(){
      return serializeFilters(this.filters);
    },
    syncRoute(){
      const query=this.activeQuery(),previous=this.$route.query||{};
      if(JSON.stringify(query)===JSON.stringify(serializeFilters(normalizedQuery(previous))))return;
      this.$router.replace({path:'/regions',query}).catch(()=>{});
    },
    isMultiKey,selectedValues,filterLabel,
    setDraftChoice(key,value){this.draftFilters=toggleSelection(this.draftFilters,key,value);},
    choices(key){
      return housingFacetOptions(key,this.rows,this.draftFilters);
    },
    onDraftChange(key){if(key==='time')this.draftFilters.date='';},
    applyFilters(){
      this.filters=cloneFilters(this.draftFilters);
      this.selected=selectedValues(this.filters,'department')[0]||'';
      this.syncRoute();
      this.openMulti='';
    },
    reset(){
      this.draftFilters=cloneFilters(BLANK_FILTERS);
      this.applyFilters();
    },
    clearSelected(){
      this.filters={...this.filters,department:[]};
      this.draftFilters=cloneFilters(this.filters);
      this.selected='';
      this.updateMap();
    },
    selectDistrict(name){
      this.filters=toggleSelection(this.filters,'department',name);
      this.draftFilters=cloneFilters(this.filters);
      this.selected=selectedValues(this.filters,'department').includes(name)?name:(selectedValues(this.filters,'department')[0]||'');
      this.updateMap();
    },
    async load(){
      const sequence=++this.sequence;
      this.loading=true;this.error='';
      try{
        const result=await getChartRows();
        if(sequence!==this.sequence)return;
        this.rows=result.rows;
        this.sourceTotal=result.total;
        this.complete=result.complete;
      }catch(e){
        if(sequence!==this.sequence)return;
        this.rows=[];this.sourceTotal=0;this.error=e.message||'房源数据读取失败';
      }finally{if(sequence===this.sequence)this.loading=false;}
    },
    async loadBoundary() {
      this.mapError = '';
      try {
        const { geo, source, points } = await loadBeijingMap();
        this.mapGeo = geo;
        this.mapSource = source;
        this.mapPoints = points;
        this.mapReady = true;
        await this.$nextTick();
        this.updateMap();
      } catch (err) {
        this.mapError = err.message || '北京行政区边界不可用';
        this.mapReady = false;
      }
    },
    resetView() { resetMapView(this.mapChart); },
    updateMap() {
      if (!this.mapReady || !this.$refs.map || !this.mapGeo) return;
      if (!this.mapChart) {
        this.mapChart = echarts.init(this.$refs.map, null, { devicePixelRatio: Math.min((window.devicePixelRatio || 1) * 1.5, 3) });
        this.mapChart.on('click', params => { if (params.name) this.selectDistrict(normalize(params.name)); });
      }
      const dark = document.documentElement.getAttribute('data-theme') === 'dark';
      const text = dark ? '#dbe2f5' : '#46516b';
      const lookup = new Map(this.districtGroups.map(g => [g.name,g]))
      const selectedDistricts = new Set(this.regionSelection.map(listingDistrict));;
      const mapData = this.mapGeo.features.map(feature => {
        const name = feature.properties && feature.properties.name;
        const group = lookup.get(normalize(name));
        return {name, value: group && group.count ? (this.metric === 'count' ? group.count : group.avgWeight) : null,
          itemStyle: selectedDistricts.has(normalize(name)) ? {borderColor:'#f2b35e',borderWidth:2.8,shadowBlur:11,shadowColor:'#d3a0ff66'} : undefined};
      });
      const present = mapData.filter(d => d.value !== null).map(d => d.value);
      const min = present.length ? Math.min(...present) : 0;
      const max = present.length ? Math.max(...present) : 1;
      const view = readMapView(this.mapChart);
      this.mapChart.setOption({
        backgroundColor:'transparent',
        animationDurationUpdate:450,
        tooltip: {
          trigger:'item', confine:true,
          backgroundColor:dark?'#253149':'#ffffff', borderColor:dark?'#54617a':'#e4e8f1',
          textStyle:{color:text,fontSize:12},
          formatter:p => {
            const g=lookup.get(normalize(p.name));
            return `<b>${p.name}</b><br/>房源数量：${g?g.count:0} 套<br/>平均总价：${g&&g.count?g.avgWeight.toFixed(1)+' 万元':'暂无数据'}<br/>平均建筑面积：${g&&g.count?g.avgHeight.toFixed(1)+' ㎡':'暂无数据'}`;
          }
        },
        visualMap: {
          min, max:Math.max(max,min+0.01), left:10, bottom:20, orient:'vertical',
          calculable:true, text:['高','低'], textStyle:{color:text,fontSize:11},
          inRange:{color:dark?['#37355e','#6c63b6','#b6a4ff']:['#e7e2ff','#9c90ee','#5d4ccb']},
          itemWidth:13,itemHeight:112
        },
        series:[{
          type:'map', map:MAP_NAME, name:this.metricLabel, roam:true,
          scaleLimit:{min:1,max:10}, selectedMode:false,
          zoom:view ? view.zoom : 1, center:view ? view.center : null,
          layoutCenter:['51%','48%'],layoutSize:'95%',
          label:{show:true,color:text,fontSize:10,formatter:p=>p.name.replace(/区$/,'')},
          emphasis:{label:{show:true,color:dark?'#fff':'#40316f',fontWeight:'bold'},itemStyle:{areaColor:'#b6a5ff'}},
          itemStyle:{areaColor:dark?'#333f58':'#e9edf5',borderColor:dark?'#7783a2':'#ffffff',borderWidth:1.3},
          data:mapData
        }]
      },true);
      this.$nextTick(()=>{ if(this.mapChart) this.mapChart.resize(); });
    }
  }
};
</script>

<style scoped>
.filter-controls{display:flex;flex-wrap:wrap;align-items:end;gap:12px}.filter-controls .field-stack{min-width:140px;flex:1}.region-filters{margin-bottom:18px}
.summary-row{margin:0 0 18px}.summary-suffix{margin-left:10px;color:#8d98b0;font-size:12px}.region-top{display:inline-block;color:#6e61cf;font-size:23px;margin:7px 0}.map-card{padding-bottom:20px}
.map-hint,.small-label{font-size:12px;color:#929eb4}.map-layout{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(275px,.8fr);gap:20px;align-items:stretch}.map-panel{position:relative;min-width:0;background:linear-gradient(135deg,#f4f7ff 0%,#e9eefb 100%);border:1px solid #e7ebf4;border-radius:14px;overflow:hidden}.district-map{height:520px;width:100%}.map-loading{min-height:520px;padding:40px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;gap:14px;color:#737c96}.map-loading strong{color:#5b6481}.map-loading p{max-width:390px;font-size:13px;line-height:1.8}.map-footnote{position:absolute;right:12px;bottom:10px;color:#8c98af;font-size:10px;pointer-events:none}
.region-side{min-width:0}.selected-details{background:#f8f7ff;border:1px solid #e8e3fc;border-radius:13px;padding:18px;margin-bottom:20px}.selected-details h3{font-size:19px;margin:9px 0;color:#51459e}.detail-line{display:flex;justify-content:space-between;gap:12px;border-bottom:1px solid #e7e4f7;padding:11px 0;font-size:13px;color:#717c94}.detail-line strong{color:#37425d}.detail-link{display:inline-block;margin-top:16px;text-decoration:none;color:#695bd2;font-size:13px;font-weight:650}.clear-select{margin-top:10px;display:block}.selected-details .mini-note{line-height:1.7;margin:8px 0}.rank-head{margin:0 0 10px;color:#4b5570;font-size:15px}.ranking-scroll{max-height:350px;overflow-y:auto;padding-right:3px}.rank-line{width:100%;border:0;background:transparent;display:grid;grid-template-columns:85px minmax(40px,1fr) 83px;align-items:center;gap:8px;text-align:left;padding:11px 5px;border-radius:7px;font-size:12px;cursor:pointer}.rank-line:hover,.rank-line.active{background:#f0edff}.rank-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#66738f}.rank-track{height:9px;background:#edf0f8;border-radius:20px;overflow:hidden}.rank-track span{display:block;height:100%;background:linear-gradient(90deg,#b3a6ff,#7566dc);border-radius:20px}.rank-line strong{text-align:right;white-space:nowrap;font-size:12px;color:#48536e}.empty-rank{padding:20px;text-align:center;color:#98a3b8}.region-note{font-size:12px;color:#929db1;line-height:1.75;margin:12px 2px}
@media(max-width:1050px){.map-layout{grid-template-columns:1fr}.district-map,.map-loading{height:440px;min-height:440px}.ranking-scroll{max-height:250px}}
@media(max-width:620px){.district-map,.map-loading{height:360px;min-height:360px}.map-hint{display:none}.map-footnote{font-size:9px;left:12px}.selected-details{padding:14px}}
</style>

<style>

/* Compact action/status row after removing decorative page introductions. */
.page-actions {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
}
.page-actions:empty { display: none; }

</style>

<style scoped>
/* Summary metrics inhabit the original filter-card header, not an extra row. */
.region-page .compact-region-filter { padding:16px 20px 18px; margin-bottom:14px; }
.region-toolbar { display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:20px;margin-bottom:15px; }
.region-toolbar h2 { margin:0;font-size:18px;white-space:nowrap; }
.region-summary-inline { display:grid;grid-template-columns:repeat(3,minmax(0,1fr));min-width:0;align-items:center; }
.region-summary-item { display:flex;align-items:baseline;justify-content:center;gap:7px;min-width:0;padding:7px 12px;border-left:1px solid var(--shell-line,#e8e9ef);white-space:nowrap; }
.region-summary-item span { color:var(--shell-muted,#8d98ad);font-size:11px; }
.region-summary-item strong { color:var(--shell-text,#353a50);font-size:clamp(16px,1.4vw,23px);font-weight:750;overflow:hidden;text-overflow:ellipsis; }
.region-summary-item small { font-size:11px;color:var(--shell-muted,#8d98ad); }
.region-toolbar-actions { display:flex;align-items:center;gap:10px;white-space:nowrap; }
.region-page .filter-controls { gap:9px; }
.region-page .region-filters .field-stack { min-width:120px; }
@media(max-width:1280px){ .region-toolbar { grid-template-columns:1fr auto;row-gap:10px; }.region-summary-inline { grid-column:1 / -1;grid-row:2; }.region-summary-item:first-child{border-left:0} }
@media(max-width:670px){ .region-toolbar { display:flex;flex-direction:column;align-items:stretch;gap:12px; }.region-summary-inline{grid-template-columns:1fr;gap:7px}.region-summary-item{justify-content:flex-start;border-left:0;border-bottom:1px solid var(--shell-line,#eee)}.region-toolbar-actions{justify-content:space-between} }
</style>

<style scoped>
.region-toolbar {grid-template-columns:max-content minmax(0,1fr) auto!important;gap:22px!important;}
.region-toolbar h2 {font-size:20px!important;font-weight:800!important;color:var(--shell-text);padding-right:0;border-right:0;}
.region-summary-inline {gap:4px!important;}
.region-summary-item {justify-content:center!important;gap:7px!important;}
.region-summary-item span {font-size:11px!important;opacity:.8;}
.region-summary-item strong {font-size:clamp(18px,1.6vw,24px)!important;font-weight:800!important;}
@media(max-width:1250px){.region-toolbar{grid-template-columns:1fr auto!important}.region-summary-inline{grid-row:2;grid-column:1/-1;}}
@media(max-width:670px){.region-toolbar{display:flex!important;flex-direction:column!important;align-items:stretch!important}.region-toolbar h2{border-right:0;border-bottom:0;padding-bottom:0}}
</style>

<style scoped>
.map-heading-actions{display:flex;gap:12px;align-items:center;flex-wrap:wrap;justify-content:flex-end}
.reset-map-btn{min-height:30px;padding:5px 11px;font-size:12px;white-space:nowrap}
</style>

<style scoped>
/* Shared-filter workspace header: responsive four-KPI dashboard and ten filters. */
.region-page .compact-region-filter{padding:17px 19px 15px;margin-bottom:14px}
.region-page .region-toolbar{
  display:flex;align-items:center;justify-content:space-between;
  flex-wrap:wrap;gap:10px;margin-bottom:13px
}
.region-page .region-toolbar h2{font-size:17px;margin:0}
.region-kpi-grid{
  display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;
  margin-bottom:14px
}
.region-kpi{
  border:1px solid var(--shell-line,#e8e9ef);
  background:var(--shell-inset,#f5f6fb);border-radius:11px;
  padding:13px 15px;min-height:83px;min-width:0;
  display:flex;flex-direction:column;justify-content:center;align-items:center;gap:4px
}
.region-kpi span{font-size:12px;color:var(--shell-muted,#8d98ad)}
.region-kpi strong{font-size:clamp(19px,1.6vw,27px);font-weight:760;color:var(--shell-text,#323b57)}
.region-kpi small{font-size:10px;color:var(--shell-muted,#8d98ad)}
.region-filter-heading{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:10px}
.region-filter-heading strong{font-size:13px;color:var(--shell-text,#323b57)}
.region-filter-heading span{font-size:11px;color:var(--shell-muted,#8d98ad)}
.region-filter-grid{
  display:grid;grid-template-columns:repeat(5,minmax(0,1fr));
  gap:10px 9px;min-width:0
}
.region-page .region-filter-grid .field-stack{
  min-width:0;display:flex;flex-direction:column;gap:5px;font-size:11px;
  color:var(--shell-muted,#8d98ad)
}
.region-page .region-filter-grid select{
  box-sizing:border-box;width:100%;min-width:0;height:36px;
  padding:6px 9px;border:1px solid var(--shell-line,#e4e7ef);
  background:var(--shell-inset,#fff);
  color:var(--shell-text,#333b54);border-radius:8px;font-size:12px
}
.region-page .region-filter-grid select:disabled{opacity:.5}
.region-filter-actions{display:flex;justify-content:flex-end;gap:9px;margin-top:13px}
.region-filter-actions .ui-btn{min-width:90px;border-radius:8px}
.region-sample{color:var(--shell-muted,#8d98ad);font-size:11px;margin:8px 0 0}
@media(max-width:1150px){
  .region-filter-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media(max-width:700px){
  .region-kpi-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .region-filter-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:430px){
  .region-filter-grid{grid-template-columns:minmax(0,1fr)}
}
</style>

<style scoped>
/* Consistent drawer geometry: the header action stays in the same top-right
   coordinate; the content alone slides away, and the map follows normal flow. */
.region-page .region-drawer {
  position: relative;
  display: grid;
  grid-template-rows: minmax(0, 1fr);
  margin-bottom: 14px;
  z-index: 70;
  transition: grid-template-rows 320ms cubic-bezier(.22,.8,.25,1);
}
.region-page .region-drawer.is-collapsed {
  grid-template-rows: minmax(0, 0fr);
  min-height: 44px;
}
.region-page .region-drawer-viewport {
  min-height: 0;
  overflow: hidden !important;
  transition: opacity 160ms ease;
}
.region-page .region-drawer:not(.is-collapsed) .region-drawer-viewport,
.region-page .region-drawer:not(.is-collapsed) .compact-region-filter {
  overflow: visible !important;
}
.region-page .region-drawer.is-collapsed .region-drawer-viewport {
  visibility: hidden;
  opacity: 0;
  pointer-events: none;
  overflow: hidden !important;
}
.region-page .region-drawer .compact-region-filter {
  margin: 0 !important;
  min-height: 0 !important;
}
.region-page .region-drawer-handle {
  position: absolute;
  z-index: 75;
  right: 22px;
  top: 12px;
  height: 32px;
  min-height: 32px;
  padding: 5px 12px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border: 1px solid var(--shell-line,#e4e8f0);
  border-radius: 9px;
  background: var(--shell-inset,#f7f7fc);
  color: var(--shell-text,#33405c);
  font: inherit;
  font-size: 12px;
  font-weight: 650;
  white-space: nowrap;
  cursor: pointer;
  transform: translateY(-100%);
  transition: transform 320ms cubic-bezier(.22,.8,.25,1), background-color 160ms ease;
}
.region-page .region-drawer.is-collapsed .region-drawer-handle {
  transform: translateY(0);

  border-radius: 0 0 9px 9px;
}
.region-page .region-drawer-handle:hover,
.region-page .region-drawer-handle:focus-visible {
  background: var(--shell-accent-soft,#eae6fb);
}
.region-page .region-drawer-chevron {
  color: var(--shell-accent,#8672dd);
  font-size: 18px;
  line-height: 1;
}
.region-page .region-toolbar h2 {
  border: 0 !important;
  padding: 0 !important;
  margin: 0 !important;
}
@media (prefers-reduced-motion: reduce) {
  .region-page .region-drawer { transition: none; }
  .region-page .region-drawer-viewport,
  .region-page .region-drawer-handle { transition: none; }
}
</style>

<style scoped>

.region-page .region-multi {position:relative;min-width:0}
.region-page .region-multi-toggle {
  width:100%;height:36px;display:flex;align-items:center;justify-content:space-between;
  border:1px solid var(--shell-line,#e4e7ef);background:var(--shell-inset,#fff);
  color:var(--shell-text,#333b54);border-radius:8px;padding:6px 9px;
  text-align:left;font:inherit;font-size:12px;overflow:hidden;white-space:nowrap;cursor:pointer
}
.region-page .region-multi-menu {
  position:absolute;z-index:50;left:0;top:calc(100% + 5px);min-width:210px;max-height:240px;
  overflow-y:auto;padding:8px;border:1px solid var(--shell-line,#e4e7ef);
  background:var(--shell-panel,#fff);box-shadow:0 12px 28px #30304d28;border-radius:9px
}
.region-page .region-multi-option{display:flex;align-items:center;gap:7px;padding:6px 4px;white-space:nowrap;font-size:11px;cursor:pointer}
.region-page .region-multi-option input{accent-color:#9d90f2}
.region-page .region-multi-done{width:100%;border:0;border-radius:6px;background:#9d90f2;color:#fff;padding:6px;cursor:pointer}


</style>

<style scoped>


.region-page .region-filter-grid { overflow: visible !important; }
.region-page .region-multi:has(.region-multi-menu) { z-index: 95; }
.region-page .region-multi-menu { z-index: 100 !important; max-width:min(260px,calc(100vw - 36px));box-sizing:border-box; }
.region-page .region-multi-toggle { appearance:none;-webkit-appearance:none;padding-right:12px; }
.region-page .filter-select-chevron {
  display:inline-block;width:7px;height:7px;flex:0 0 7px;margin-right:2px;
  border-right:1.6px solid currentColor;border-bottom:1.6px solid currentColor;
  transform:translateY(-2px) rotate(45deg);opacity:.73;
}
.region-page .region-multi-toggle:has(+ .region-multi-menu) .filter-select-chevron {
  transform:translateY(2px) rotate(225deg);
}
</style>

<style scoped>
/* The same vector chevron as a native select, not a text glyph or border corner. */
.region-page .region-multi-toggle {
  display: flex !important;
  align-items: center !important;
  justify-content: space-between !important;
  gap: 10px !important;
  padding-right: 12px !important;
  background-image: none !important;
  font-family: inherit;
}
.region-page .region-multi-toggle > svg.filter-select-chevron {
  display: block !important;
  flex: 0 0 14px !important;
  width: 14px !important;
  height: 14px !important;
  min-width: 14px !important;
  min-height: 14px !important;
  margin: 0 !important;
  padding: 0 !important;
  border: 0 !important;
  opacity: .74;
  color: inherit;
  transform: none !important;
  transition: transform 160ms ease;
}
.region-page .region-multi-toggle[aria-expanded="true"] > svg.filter-select-chevron {
  transform: rotate(180deg) !important;
}
@media (prefers-reduced-motion: reduce) {
  .region-page .region-multi-toggle > svg.filter-select-chevron { transition: none; }
}
</style>
