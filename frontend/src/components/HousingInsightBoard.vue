<template>
  <section class="insights-board" aria-label="市场核心分析">
    <div class="insight-main">
      <article class="insight-card map-insight">
        <div class="insight-head">
          <strong>{{online ? '北京挂牌板块分布' : '北京区域房源分布'}}</strong>
          <div class="metric-switch" role="group" aria-label="地图指标">
            <button :class="{active:mapMetric==='count'}" @click="mapMetric='count'">数量</button>
            <button :class="{active:mapMetric==='price'}" @click="mapMetric='price'">均价</button>
          </div>
          <button type="button" class="mini-link map-reset" :disabled="!mapReady" @click="resetView">复位</button>
        </div>
        <div class="map-content compact-map">
          <div class="geo-pane">
            <div v-show="mapReady" ref="map" class="geo-chart" aria-label="北京区县地图，可滚轮缩放并拖动平移"></div>
            <div v-if="!mapReady" class="geo-fallback">
              <strong>{{ mapError ? '地图边界暂不可用' : '正在载入北京行政边界' }}</strong>
              <span>{{ mapError ? '仍可点击右侧区域排行筛选；地图首次加载需要可访问公开 GeoJSON。' : '房源统计来自当前数据，边界仅用于地图绘制。' }}</span>
              <button v-if="mapError" class="retry-link" @click="loadBoundary">重新加载地图</button>
            </div>
          </div>
          <div class="region-list">
            <div class="rank-top">
              <strong>{{online?'板块排行':'区域排行'}}</strong>
              <button type="button" class="mini-link" @click="toggleFocus('department')">{{focusMode.department?'全部':'只看选中'}}</button><button v-if="hasSelection(filters,'department')" class="mini-link" @click="clearCategory('department')">清除</button>
            </div>
            <button
              v-for="(r,i) in rankedRegions.slice(0,6)"
              :key="r.name"
              class="region-rank" :title="r.count===0 ? '当前筛选条件下暂无房源（0 套）' : r.name+'：'+r.count+' 套'"
              :class="{selected:isActiveCategory('department',r.name),dimmed:isDimmed('department',r.name),zero:r.count===0}"
              @click="!r.other && toggleFilter('department', r.name)"
            >
              <span class="rank-title">{{ i + 1 }}. {{ r.name }}</span>
              <span class="rank-bar"><i :style="{width:Math.max(5, r.value / maxRank * 100) + '%'}"></i></span>
              <b>{{ mapMetric === 'count' ? r.count + '套' : r.avgPrice.toFixed(1) + '万' }}</b>
            </button>
            <p v-if="!rankedRegions.length" class="empty-mini">暂无区域记录</p>
          </div>
        </div>
        <p v-if="online" class="map-coverage">当前筛选中，{{mappedCount}} / {{selectedSampleCount}} 套可匹配行政区。已匹配的板块与行政区联动；无法确认归属的板块仅在排行显示。</p>
      </article>
      <article class="insight-card area-insight">
        <div class="insight-head compact-head">
          <strong>建筑面积分布</strong>
          <button v-if="filters.areaBucket" class="mini-link" @click="toggleFilter('areaBucket', filters.areaBucket)">清除</button>
        </div>
        <div class="area-histogram" v-if="areaRanks.length">
          <button v-for="r in areaRanks" :key="r.name" class="area-col" :title="r.value===0 ? '当前筛选条件下暂无房源（0 套）' : r.name+'：'+r.value+' 套'"
            :class="{active:isSelectedBin('areaBucket',r),dimmed:isDimmed('areaBucket',r.name),zero:r.value===0}" @click="toggleFilter('areaBucket',r.name)">
            <b>{{r.value}}</b>
            <div class="area-bar-wrap"><i :style="{height: (r.value/maxArea*100)+'%'}"></i></div>
            <span>{{r.name}}</span>
          </button>
        </div>
        <p v-else class="empty-mini">当前条件下暂无面积数据</p>
      </article>
    </div>

    <div class="insight-secondary">
      <article class="insight-card small-insight age-insight">
        <div class="insight-head compact-head">
          <strong>房龄分布</strong>
          <button v-if="filters.ageBucket" class="mini-link" @click="toggleFilter('ageBucket', filters.ageBucket)">清除</button>
        </div>
        <div v-if="ageRanks.length" class="age-bars">
          <button
            v-for="r in ageRanks"
            :key="r.name"
            class="age-col" :title="r.value===0 ? '当前筛选条件下暂无房源（0 套）' : r.name+'：'+r.value+' 套'"
            :class="{active:isSelectedBin('ageBucket',r),dimmed:isDimmed('ageBucket',r.name),zero:r.value===0}"
            @click="!r.other && toggleFilter('ageBucket', r.name)"
          >
            <b>{{ r.value }}</b>
            <div class="age-bar-wrap"><i :style="{height:(r.value / maxAge * 100) + '%'}"></i></div>
            <span>{{ r.name }}</span>
          </button>
        </div>
        <p v-else class="empty-mini">{{online && selectedSampleCount ? `这 ${selectedSampleCount} 套房源未公开建成年份` : '当前条件下暂无房龄数据'}}</p>
        <small v-if="online && ageRanks.length && ageUnknownCount" class="map-coverage">另有 {{ageUnknownCount}} 套未公开建成年份。</small>
      </article>

      <div class="bottom-split-group">
        <article v-if="online" class="insight-card small-insight month-insight">
          <div class="insight-head compact-head"><strong>样本字段覆盖</strong></div>
          <p class="empty-mini">房龄已披露 {{knownAgeCount}} / {{selectedSampleCount}} 套</p>
          <p class="empty-mini">装修已披露 {{knownRenovationCount}} / {{selectedSampleCount}} 套</p>
          <p class="map-coverage">按首次采集年月的数量见上方市场追踪。</p>
        </article>
        <article v-else class="insight-card small-insight month-insight">
          <div class="insight-head compact-head">
            <strong>{{historical?'成交月份统计':'记录月份统计'}}</strong>
          <button v-if="hasSelection(filters,'time')" class="mini-link" @click="clearCategory('time')">清除</button>
          </div>
          <div v-if="monthRanks.length" ref="monthChart" class="month-chart"></div>
          <p v-else class="empty-mini">当前条件下暂无月份数据</p>
        </article>

        <article class="insight-card small-insight decor-insight">
          <div class="insight-head compact-head">
            <strong>装修结构</strong>
            <button v-if="hasSelection(filters,'gender')" class="mini-link" @click="clearCategory('gender')">清除</button>
          </div>
          <div v-if="decoration.length" class="decor-content compact-decor">
            <div class="percent-track">
              <span
                v-for="(r,i) in decoration"
                :key="r.name"
                :style="{width:(r.value / decorationTotal * 100) + '%', background:r.other?'#8f95a8':palette[i % palette.length], opacity:isActiveCategory('gender',r.name) ? 1 : (hasSelection(filters,'gender') ? .13 : .78)}"
              ></span>
            </div>
            <div class="decor-percent-labels" aria-label="装修结构占比">
              <span v-for="r in decoration" :key="r.name"
                :title="r.name + '：' + (r.value / decorationTotal * 100).toFixed(1) + '%'"
                :style="{width:(r.value / decorationTotal * 100) + '%'}">{{ (r.value / decorationTotal * 100).toFixed(1) }}%</span>
            </div>
            <div class="decor-list interactive-list">
              <button
                v-for="(r,i) in decoration"
                :key="r.name"
                class="decor-button" :title="r.value===0 ? '当前筛选条件下暂无房源（0 套）' : r.name+'：'+r.value+' 套'"
                :class="{active:isActiveCategory('gender',r.name),dimmed:isDimmed('gender',r.name),zero:r.value===0}"
                @click="!r.other && toggleFilter('gender', r.name)"
              >
                <i :style="{background:r.other?'#8f95a8':palette[i % palette.length]}"></i>
                <span>{{ r.name }}</span>
                <b>{{ r.value }}</b>
              </button>
            </div>
          </div>
          <p v-else class="empty-mini">当前条件下暂无装修数据</p>
        </article>
      </div>

      <article class="insight-card small-insight price-insight">
        <div class="insight-head compact-head">
          <strong>{{historical?'成交总价分布':'房源总价分布'}}</strong>
          <button v-if="filters.priceBucket" class="mini-link" @click="toggleFilter('priceBucket', filters.priceBucket)">清除</button>
        </div>
        <div v-if="priceRanks.length" class="price-bars" :class="{dense:priceRanks.length>10}" :style="{'--bin-count':priceRanks.length}">
          <button v-for="r in priceRanks" :key="r.name" class="price-col" :title="r.value===0 ? '当前筛选条件下暂无房源（0 套）' : r.name+'：'+r.value+' 套'"
            :class="{active:isSelectedBin('priceBucket',r),dimmed:isDimmed('priceBucket',r.name),zero:r.value===0}" @click="!r.other && toggleFilter('priceBucket', r.name)">
            <b>{{ r.value }}</b>
            <div class="price-bar-wrap"><i :style="{height:(r.value/maxPrice*100)+'%'}"></i></div>
            <span>{{ r.name }}</span>
          </button>
        </div>
        <p v-else class="empty-mini">当前条件下暂无总价数据</p>
      </article>

      <article class="insight-card small-insight extra-insight">
        <div class="insight-head extra-head">
          <strong>补充分析</strong>
          <div class="extra-actions">
            <select v-model="selectedChart" class="extra-select">
              <option v-for="option in extraChartOptions" :key="option.id" :value="option.id">{{ option.title }}</option>
            </select>
            <button v-if="showClearExtra" class="mini-link" @click="clearActiveExtraFilter">清除</button>
          </div>
        </div>

        <div v-if="!extraData.length" class="extra-empty" role="status">{{ extraEmptyMessage }}</div>
        <div v-else ref="extraChart" class="extra-chart"></div>
      </article>
    </div>
  </section>
</template>

<script>
import * as echarts from 'echarts';
import { houseNumber } from '../api/housing';
import { buildDistributionBins, buildPriceBinsFD, matchesDistributionBin, rowsWithoutDimension, numericExtent, priceRangeDrift, distributionSelectionRange, distributionRangesOverlap, DISTRIBUTION_BUCKET_COUNT, listingYear, listingMonth, listingDay, renovationLabel, UNDISCLOSED, matchesHousing, selectedValues, hasSelection, isMultiKey } from '../utils/housingFilters';
import { BEIJING_MAP_NAME, loadBeijingMap, listingDistrict, normalizeDistrict, readMapView, resetMapView } from '../utils/beijingMap';

const MAP_NAME = BEIJING_MAP_NAME;
const norm = normalizeDistrict;

export default {
  name: 'HousingInsightBoard',
  props: {
    historical: Boolean,
    online: Boolean,
    rows: { type: Array, default: () => [] },
    filters: { type: Object, default: () => ({}) },
    complete: { type: Boolean, default: false },
    priceBinDefinitions: { type: Array, default: () => [] },
    brushRanges: { type: Object, default: () => ({}) }
  },
  data() {
    return {
      mapMetric: 'count',
      mapReady: false,
      mapError: '',
      mapSource: '',
      mapGeo: null,
      selectedChart: 'layout',
      focusMode: {department:false,type:false,gender:false,time:false,ageBucket:false,areaBucket:false,priceBucket:false,keyword:false},
      extraChartOptions: [
        { id: 'layout', title: '户型分布' },
        { id: 'words', title: '卖点关键词' },
        { id: 'average', title: '月度均价走势' },
        { id: 'scatter', title: '面积与总价散点' }
      ],
      themeListener: null,
      palette: ['#9D90F2', '#E6B5D0', '#C9C6D0', '#8079D6']
    };
  },
  computed: {
    mapRows() { return this.rowsFor('department'); },
    selectedSampleCount(){ return this.rowsFor().length; },
    globalNames(){
      const names=key=>[...new Set(this.rows.map(r=>String(r[key]||'').trim()).filter(Boolean))];
      return {department:names('department').map(norm).filter(Boolean),type:names('type'),gender:[...new Set(this.rows.map(row=>renovationLabel(row.gender)))],
        time:[...new Set(this.rows.map(r=>this.monthBucket(r.time)).filter(Boolean))],
        keyword:['近地铁','满五唯一','南北通透','精装修','电梯','采光好','学区','低楼层','高楼层','交通便利','近公园','随时看房']
          .filter(k=>this.rows.some(r=>this.rowHasKeyword(r,k)))};
    },
    regionGroups() {
      const m = {};
      this.mapRows.forEach((r) => {
        const name = norm(r.department);
        if (!name) return;
        if (!m[name]) m[name] = { name, count: 0, sum: 0, n: 0, avgPrice: 0 };
        const v = houseNumber(r.weight);
        m[name].count += 1;
        if (v !== null) { m[name].sum += v; m[name].n += 1; }
      });
      return [...new Set(this.globalNames.department)].map(name => {
        const r=m[name]||{name,count:0,sum:0,n:0,avgPrice:0};
        return {...r,avgPrice:r.n?r.sum/r.n:0};
      });
    },
    districtNames() {
      return new Set((this.mapGeo?.features || []).map(feature=>norm(feature.properties.name || feature.properties.fullname)));
    },
    districtMembers() {
      const members=new Map();
      this.mapRows.forEach(row=>{
        const district=this.districtFor(row.department);
        if (!this.districtNames.has(district)) return;
        if (!members.has(district)) members.set(district,new Set());
        members.get(district).add(row.department);
      });
      return members;
    },
    mapGroups() {
      const groups=new Map();
      const rows=this.online && this.selectedRegions.size ? this.rowsFor() : this.mapRows;
      rows.forEach(row=>{
        const district=this.districtFor(row.department);
        if (!this.districtNames.has(district)) return;
        const record=groups.get(district) || {count:0,sum:0,n:0};
        record.count++;
        const price=houseNumber(row.weight);
        if (price!==null) {record.sum+=price;record.n++;}
        groups.set(district,record);
      });
      return groups;
    },
    mappedCount() {
      return this.rowsFor().filter(row=>this.districtNames.has(this.districtFor(row.department))).length;
    },
    ageUnknownCount() { return this.rowsFor('ageBucket').filter(row=>houseNumber(row.age)===null).length; },
    selectedRegions() { return new Set(selectedValues(this.filters,'department').map(norm)); },
    rankedRegions() {
      const regions=this.regionGroups.map(r=>({...r,value:this.mapMetric==='count'?r.count:r.avgPrice}));
      if(this.focusMode.department && hasSelection(this.filters,'department'))
        return this.focusValues(regions,'department');
      return regions.sort((a,b)=>Number(this.selectedRegions.has(b.name))-Number(this.selectedRegions.has(a.name))
        || b.value-a.value || a.name.localeCompare(b.name,'zh-CN'));
    },
    maxRank() { return Math.max(1, ...this.rankedRegions.map((r) => r.value)); },
    layoutRanks() { return this.categoryCounts('type', row=>row.type); },
    maxLayout() { return Math.max(1, ...this.layoutRanks.map((r) => r.value)); },
    monthRanks() { return this.monthlyStats(this.rowsFor('time')); },
    ageBins() { return this.stableDistributionBins('ageBucket','age','年'); },
    areaBins() { return this.stableDistributionBins('areaBucket','height','㎡'); },
    priceBins(){ return this.priceBinDefinitions.length ? this.priceBinDefinitions : buildPriceBinsFD(this.rowsFor('priceBucket').length?this.rowsFor('priceBucket'):this.rows); },
    knownAgeCount(){return this.rowsFor().filter(row=>houseNumber(row.age)!==null).length;},
    knownRenovationCount(){return this.rowsFor().filter(row=>renovationLabel(row.gender)!==UNDISCLOSED).length;},
    ageRanks() {
      const rows = this.rowsFor('ageBucket');
      return this.focusValues(this.ageBins.map(bin => ({
        ...bin, value: rows.filter(row => matchesDistributionBin(row.age, bin.name)).length
      })).filter(bin=>bin.value || this.isSelectedBin('ageBucket',bin)),'ageBucket');
    },
    maxAge() { return Math.max(1, ...this.ageRanks.map(r => r.value)); },
    areaRanks() {
      const rows = this.rowsFor('areaBucket');
      return this.focusValues(this.areaBins.map(bin => ({
        ...bin, value: rows.filter(row => matchesDistributionBin(row.height, bin.name)).length
      })),'areaBucket');
    },
    maxArea(){return Math.max(1,...this.areaRanks.map(r=>r.value));},
    priceRanks() {
      const rows = this.rowsFor('priceBucket');
      return this.focusValues(this.priceBins.map(bin => ({
        ...bin, value: rows.filter(row => matchesDistributionBin(row.weight, bin.name)).length
      })),'priceBucket');
    },
    maxPrice() { return Math.max(1, ...this.priceRanks.map(r => r.value)); },
    decoration() { return this.focusValues(this.categoryCounts('gender', row=>renovationLabel(row.gender)),'gender'); },
    decorationTotal() { return Math.max(1, this.decoration.reduce((sum, item) => sum + item.value, 0)); },
    extraData() { return this.getExtraData(this.selectedChart); },
    extraEmptyMessage() {
      if (this.selectedChart === 'words' && this.historical) return '历史成交样本未提供房源描述，无法统计卖点关键词。';
      if (this.selectedChart === 'words') return '当前条件下没有可统计的卖点关键词。';
      return '当前条件下暂无图表数据。';
    },
    keywordRanks() { return this.getExtraData('words'); },
    showClearExtra() {
      if (this.selectedChart === 'words') return hasSelection(this.filters,'keyword');
      if (this.selectedChart === 'layout') return hasSelection(this.filters,'type');
      return false;
    }
  },
  watch: {
    rows: 'scheduleChartUpdate',
    filters: 'scheduleChartUpdate',
    mapMetric() { this.$nextTick(this.refreshMap); },
    selectedChart() { this.$nextTick(this.refreshExtra); }
  },
  mounted() {
    this.loadBoundary();
    this.$nextTick(() => { this.refreshMonthChart(); this.refreshExtra(); });
    this.themeListener = () => { this.refreshMap(); this.refreshMonthChart(); this.refreshExtra(); };
    window.addEventListener('housing-theme-change', this.themeListener);
    this.resizeListener = () => {
      if (this.resizeFrame) return;
      this.resizeFrame = requestAnimationFrame(() => {
        this.resizeFrame = null;
        [this._mapChart,this._monthChart,this._extraChart].forEach(chart=>{if(chart)chart.resize();});
      });
    };
    window.addEventListener('resize', this.resizeListener);
    if (window.ResizeObserver) {
      this._resizeObserver = new ResizeObserver(this.resizeListener);
      [this.$refs.map, this.$refs.monthChart, this.$refs.extraChart]
        .forEach(element => this.observeChartSurface(element));
    }
  },
  beforeDestroy() {
    cancelAnimationFrame(this.chartFrame);
    cancelAnimationFrame(this.resizeFrame);
    window.removeEventListener('housing-theme-change', this.themeListener);
    window.removeEventListener('resize', this.resizeListener);
    if (this._resizeObserver) this._resizeObserver.disconnect();
    if (this._mapChart) this._mapChart.dispose();
    if (this._monthChart) this._monthChart.dispose();
    if (this._extraChart) this._extraChart.dispose();
  },
  methods: {
    scheduleChartUpdate() {
      if (this.chartFrame) return;
      this.chartFrame = requestAnimationFrame(() => {
        this.chartFrame = null;
        this.refreshMap();
        this.refreshMonthChart();
        this.refreshExtra();
      });
    },
    motion() {
      return {animation:!window.matchMedia('(prefers-reduced-motion: reduce)').matches,
        animationDuration:220, animationDurationUpdate:300, animationEasingUpdate:'cubicOut'};
    },
    monthlyStats(rows) {
      const buckets = new Map();
      rows.forEach(row=>{
        const month = this.monthBucket(row.time);
        if (!month) return;
        const year = listingYear(row);
        const name = year ? year+'-'+String(parseInt(month,10)).padStart(2,'0') : month;
        const item = buckets.get(name) || {name,year,month,value:0,priceSum:0,priced:0};
        const price = houseNumber(row.weight);
        item.value++;
        if(price !== null){item.priceSum+=price;item.priced++;}
        buckets.set(name,item);
      });
      return [...buckets.values()].sort((a,b)=>a.year.localeCompare(b.year)||parseInt(a.month,10)-parseInt(b.month,10));
    },
    observeChartSurface(element) {
      // Chart surfaces can resize while the dashboard root remains unchanged.
      if (element && this._resizeObserver) this._resizeObserver.observe(element);
    },
    monthBucket(value) { return listingMonth(value); },
    dateBucket(value) { return listingDay(value); },
    priceBucket(value) {
      const n = houseNumber(value);
      if (n === null) return '';
      if (n < 200) return '200万以下';
      if (n < 350) return '200–349万';
      if (n < 500) return '350–499万';
      if (n < 800) return '500–799万';
      if (n < 1000) return '800–999万';
      if (n < 1500) return '1000–1499万';
      return '1500万以上';
    },
    areaBucket(value) {
      const n=houseNumber(value);
      if(n===null)return '';
      return n<60?'60㎡以下':n<90?'60–89㎡':n<120?'90–119㎡':n<160?'120–159㎡':'160㎡以上';
    },
    ageBucket(value) {
      const n = houseNumber(value);
      if (n === null) return '';
      if (n < 5) return '0–4年';
      if (n < 10) return '5–9年';
      if (n < 20) return '10–19年';
      if (n < 30) return '20–29年';
      if (n < 40) return '30–39年';
      return '40年以上';
    },
    rowHasKeyword(row, keyword) {
      return String(row.content || '').includes(keyword);
    },
    matchesFilters(row,filters){return matchesHousing(row,filters);},
    // Own dimension is brushed (highlighted), every other dimension really filters.
    rowsFor(ownKey) { return rowsWithoutDimension(this.rows,this.filters,ownKey); },
    categoryCounts(key, getter) {
      const counts=this.countBy(this.rowsFor(key),getter);
      const byName=new Map(counts.map(r=>[r.name,r.value]));
      return (this.globalNames[key]||[]).map(name=>({name,value:byName.get(name)||0}))
        .sort((a,b)=>b.value-a.value || a.name.localeCompare(b.name,'zh-CN'));
    },
    selectedRange(key){
      return this.brushRanges[key] || distributionSelectionRange(this.filters[key]);
    },
    isSelectedBin(key,bin){
      const chosen=this.selectedRange(key);
      if(!chosen)return this.filters[key]===bin.name;
      const bounds=bin.min!==undefined ? [bin.min,bin.max] : distributionSelectionRange(bin.name);
      return distributionRangesOverlap(chosen,bounds);
    },
    isActiveCategory(key,name){return key==='department'?this.selectedRegions.has(norm(name)):selectedValues(this.filters,key).includes(name);},
    isDimmed(key,name){
      if(!hasSelection(this.filters,key))return false;
      if(name==='其他' && this.focusMode[key])return false;
      const active=this.selectedRange(key), bounds=distributionSelectionRange(name);
      return active && bounds ? !distributionRangesOverlap(active,bounds) : isMultiKey(key)?!this.isActiveCategory(key,name):this.filters[key]!==name;
    },
    stableDistributionBins(key,field,unit){
      const eligible=this.rowsFor(key);
      const cache=this._distributionMemos || (this._distributionMemos=Object.create(null));
      const memo=cache[key];
      // Critical: the active brush fixes both intervals and their chart axis,
      // regardless of changes to other dimensions or their filtered rows.
      if(this.filters[key] && memo)return memo.bins;
      const extent=numericExtent(eligible,field);
      if(!extent)return memo ? memo.bins : [];
      if(memo && priceRangeDrift(memo.extent,extent)<.25)return memo.bins;
      const bins=buildDistributionBins(eligible,field,unit,DISTRIBUTION_BUCKET_COUNT);
      cache[key]={extent,bins};
      return bins;
    },
    focusValues(items,key){
      if(!this.focusMode[key]||!hasSelection(this.filters,key))return items;
      const numeric=['areaBucket','ageBucket','priceBucket'].includes(key);
      const selected=x=>numeric ? this.isSelectedBin(key,x) : this.isActiveCategory(key,x.name);
      const match=items.filter(selected);
      const others=items.filter(x=>!selected(x));
      if(items.length<5)return match;
      return [...match,{
        name:'其他',
        value:key==='department' && this.mapMetric==='price'
          ? (others.reduce((sum,r)=>sum+(r.avgPrice||0)*(r.count||0),0)/Math.max(1,others.reduce((sum,r)=>sum+(r.count||0),0)))
          : others.reduce((sum,x)=>sum+x.value,0),
        count:others.reduce((sum,r)=>sum+(r.count||0),0),
        other:true
      }];
    },
    toggleFocus(key){ this.$set(this.focusMode,key,!this.focusMode[key]); },
    countBy(rows, getter) {
      const bucket = {};
      rows.forEach((row) => {
        const name = String(getter(row) || '').trim();
        if (!name) return;
        bucket[name] = (bucket[name] || 0) + 1;
      });
      return Object.keys(bucket).map((name) => ({ name, value: bucket[name] })).sort((a, b) => b.value - a.value);
    },
    hasSelection,
    clearCategory(key){selectedValues(this.filters,key).forEach(value=>this.toggleFilter(key,value));},
    districtFor(name) { return this.online ? listingDistrict(name) : norm(name); },
    toggleDistrict(name) {
      if (!this.online) {this.toggleFilter('department',norm(name));return;}
      const members=[...(this.districtMembers.get(norm(name)) || [])];
      if (!members.length) return;
      const active=selectedValues(this.filters,'department');
      const next=members.every(value=>active.includes(value))
        ? active.filter(value=>!members.includes(value))
        : [...new Set([...active,...members])];
      this.$emit('select-departments',next);
    },
    toggleFilter(key, value) {
      if (key==='department') {
        const active=selectedValues(this.filters,key).find(name=>norm(name)===norm(value));
        const available=this.rows.find(row=>norm(row.department)===norm(value));
        value=active || available?.department || value;
      }
      this.$emit('toggle-filter', { key, value });
    },
    clearActiveExtraFilter() {
      const key = this.selectedChart === 'words' ? 'keyword' : 'type';
      selectedValues(this.filters,key).forEach(value=>this.toggleFilter(key,value));
    },
    wordStyle(word) {
      const max = Math.max(1, ...this.keywordRanks.map((x) => x.value));
      const ratio = word.value / max;
      return {
        fontSize: `${12 + ratio * 12}px`,
        opacity: 0.72 + ratio * 0.28
      };
    },
    getExtraData(id) {
      if (id === 'average') {
        return this.monthlyStats(this.rowsFor()).filter(item=>item.priced);
      }
      if (id === 'scatter') {
        const points = this.rowsFor().map(row=>[houseNumber(row.height),houseNumber(row.weight)])
          .filter(point=>point.every(value=>value!==null));
        const stride = Math.max(1, Math.ceil(points.length/600));
        return points.filter((_,index)=>index%stride===0);
      }
      if (id === 'layout') {
        return this.focusValues(this.layoutRanks,'type');
      }
      if (id === 'words') {
        const defaults = ['近地铁', '满五唯一', '南北通透', '精装修', '电梯', '采光好', '学区', '低楼层', '高楼层', '交通便利', '近公园', '随时看房'];
        const base = this.rowsFor('keyword');
        return this.focusValues(this.globalNames.keyword.map(name=>({name,value:base.filter(r=>this.rowHasKeyword(r,name)).length}))
          .sort((a,b)=>b.value-a.value || a.name.localeCompare(b.name,'zh-CN')),'keyword');
      }
      return [];
    },
    refreshMonthChart() {
      if(this.online) return;
      if (!this.monthRanks.length) {
        if (this._monthChart) { this._resizeObserver?.unobserve(this._monthChart.getDom()); this._monthChart.dispose(); this._monthChart=null; }
        return;
      }
      if (!this.$refs.monthChart) return;
      if (!this._monthChart) {
        this._monthChart = echarts.init(this.$refs.monthChart);
        this.observeChartSurface(this.$refs.monthChart);
        this._monthChart.on('click', (params) => {
          if (params && params.data && params.data.month) this.toggleFilter('time', params.data.month);
        });
      }
      const dark = document.documentElement.getAttribute('data-theme') === 'dark';
      const axisColor = dark ? '#b8c3dc' : '#72809b';
      const data = this.monthRanks;
      const activeName = selectedValues(this.filters,'time');
      this._monthChart.setOption({
        ...this.motion(),
        backgroundColor: 'transparent',
        grid: { left: 12, right: 18, top: 34, bottom: 25, containLabel: true },
        tooltip: {
          trigger: 'axis',
          formatter: (items) => {
            const p=Array.isArray(items)?items[0]:items;
            if(!p)return '';
            const v=typeof p.value==='object'?p.value.value:p.value;
            return (p.data && p.data.year ? p.data.year+'年 ' : '')+(p.data && p.data.month || p.name)+': '+v+' 套'+(Number(v)===0?'<br/>当前筛选条件下暂无房源':'');
          },
          backgroundColor: dark ? '#302d47' : '#fff',
          borderColor: dark ? '#585273' : '#e4e2eb',
          textStyle: { color: axisColor }
        },
        xAxis: {
          type: 'category',
          boundaryGap: false,
          data: data.map((item) => item.name),
          axisLabel: {
            color: axisColor, fontSize: 10,
            interval: (i) => {
              const item=data[i];
              return item && ((i===0 || data[i-1].year!==item.year) ||
                (data.length <= 12 || (parseInt(item.month,10)%3===0)));
            }, hideOverlap: true,
            formatter: (value, i) => {
              const item=data[i];
              if(!item)return value;
              if(item.year && (i===0 || data[i-1].year!==item.year))return item.month+'\n'+item.year+'年';
              return item.month;
            }
          },
          axisLine: { lineStyle: { color: dark ? '#433f5e' : '#e6e8ef' } },
          axisTick: { show: false }
        },
        yAxis: {
          type: 'value',
          axisLabel: { color: axisColor, fontSize: 10 },
          splitLine: { lineStyle: { color: dark ? '#423e5b' : '#eef0f6' } },
          axisLine: { show: false }
        },
        series: [{
          type: 'line',
          smooth: false,
          symbol: 'circle',
          symbolSize: 8,
          lineStyle: { width: 3, color: '#9D90F2' },
          itemStyle: { color:'#9D90F2', borderColor:'#fff', borderWidth:1.5 },
          areaStyle: {
            color: dark ? 'rgba(157,144,242,.18)' : 'rgba(157,144,242,.14)'
          },
          data: data.map(item=>({value:item.value,year:item.year,month:item.month,name:item.name,itemStyle:{
            color:activeName.includes(item.month)?'#E6B5D0':'#9D90F2',
            opacity:activeName.length&&!activeName.includes(item.month)?.13:1
          }})),
          label: {
            show: true,
            position: 'top',
            fontSize: 10,
            color: axisColor
          }
        }]
      }, {lazyUpdate:true});
    },
    refreshExtra() {
      if (this._isDestroyed) return;
      if (!this.$refs.extraChart) {
        if(this._extraChart){this._resizeObserver?.unobserve(this._extraChart.getDom());this._extraChart.dispose();this._extraChart=null;}
        return;
      }
      if(this._extraChart && this._extraChart.getDom()!==this.$refs.extraChart){
        this._resizeObserver?.unobserve(this._extraChart.getDom());this._extraChart.dispose();this._extraChart=null;
      }
      if (!this._extraChart) {
        this._extraChart = echarts.init(this.$refs.extraChart);
        this.observeChartSurface(this.$refs.extraChart);
        this._extraChart.on('click', (params) => {
          if (!params || !params.name || params.name==='其他') return;
          if (this.selectedChart === 'layout') this.toggleFilter('type', params.name);
          if (this.selectedChart === 'words') this.toggleFilter('keyword', params.name);
        });
      }
      const dark = document.documentElement.getAttribute('data-theme') === 'dark';
      const axisColor = dark ? '#b8c3dc' : '#72809b';
      const data = this.extraData;
      const modeChanged = this.lastExtraMode !== this.selectedChart;
      this.lastExtraMode = this.selectedChart;
      if (this.selectedChart === 'average' || this.selectedChart === 'scatter') {
        const scatter = this.selectedChart === 'scatter';
        this._extraChart.setOption({
          ...this.motion(),
          grid:{left:12,right:20,top:28,bottom:16,containLabel:true},
          tooltip:{trigger:scatter?'item':'axis',renderMode:'richText'},
          xAxis:scatter ? {type:'value',name:'㎡',axisLabel:{color:axisColor}}
            : {type:'category',data:data.map(item=>item.name),axisLabel:{color:axisColor}},
          yAxis:{type:'value',name:'万元',axisLabel:{color:axisColor}},
          series:[{type:scatter?'scatter':'line',name:scatter?'面积 / 总价':'月度均价',
            symbolSize:scatter?6:9,smooth:!scatter,
            data:scatter?data:data.map(item=>Number((item.priceSum/item.priced).toFixed(1))),
            itemStyle:{color:'#9D90F2'}}]
        }, {notMerge:modeChanged,lazyUpdate:true});
        return;
      }
      const activeName = selectedValues(this.filters,this.selectedChart==='layout'?'type':'keyword');
      this._extraChart.setOption({
        ...this.motion(),
        backgroundColor: 'transparent',
        grid: { left: 12, right: 15, top: 18, bottom: 16, containLabel: true },
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'shadow' },
          formatter: (items) => {
            const p=Array.isArray(items)?items[0]:items;
            if(!p)return '';
            return p.name+': '+p.value+' 套'+(Number(p.value)===0?'<br/>当前筛选条件下暂无房源':'');
          },
          backgroundColor: dark ? '#302d47' : '#fff',
          borderColor: dark ? '#585273' : '#e4e2eb',
          textStyle: { color: axisColor }
        },
        xAxis: {
          type: 'value',
          axisLabel: { color: axisColor, fontSize: 10 },
          splitLine: { lineStyle: { color: dark ? '#423e5b' : '#eef0f6' } },
          axisLine: { show: false }
        },
        yAxis: [{
          type: 'category', inverse: true,
          data: data.map(item => item.name),
          axisLabel: { color: axisColor, fontSize: 10, interval: 0 },
          axisLine: { lineStyle: { color: dark ? '#433f5e' : '#e6e8ef' } },
          axisTick: { show: false }
        }, {
          // Counts live in a separate right-hand column, independent of bar lengths.
          type: 'category', position: 'right', inverse: true,
          data: data.map(item => item.name),
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: {
            color: axisColor, fontSize: 10, interval: 0, align: 'left', margin: 9,
            formatter: (value, i) => String(data[i] ? data[i].value : 0)
          },
          splitLine: { show: false }
        }],
        series: [{
          type: 'bar',
          barMaxWidth: 18,
          showBackground:true,backgroundStyle:{color:'transparent',borderColor:'#847e9e',borderType:'dashed',borderWidth:1},
          data: data.map((item) => ({
            name: item.name,
            value: item.value,
            itemStyle: {
              color: item.name==='其他'?'#8f95a8':(activeName.includes(item.name) ? '#E6B5D0' : '#9D90F2'),
              opacity: activeName.length && !activeName.includes(item.name) ? .12 : 1,
              borderRadius: [0, 6, 6, 0]
            }
          })),
          label: { show: false }
        }]
      }, {notMerge:modeChanged,lazyUpdate:true});
    },
    async loadBoundary() {
      this.mapError = '';
      try {
        const { geo, source } = await loadBeijingMap();
        this.mapGeo = geo;
        this.mapSource = source;
        this.mapReady = true;
        await this.$nextTick();
        this.refreshMap();
      } catch (err) {
        this.mapReady = false;
        this.mapError = err.message || '地图边界加载失败';
      }
    },
    resetView() { resetMapView(this._mapChart); },
    refreshMap() {
      if (!this.mapReady || !this.$refs.map || !this.mapGeo) return;
      if (!this._mapChart) {
        this._mapChart = echarts.init(this.$refs.map, null, { devicePixelRatio: Math.min((window.devicePixelRatio || 1) * 1.5, 3) });
        this.observeChartSurface(this.$refs.map);
        this._mapChart.on('click', p=>{if(p.name)this.toggleDistrict(p.name);});
      }
      const dark = document.documentElement.getAttribute('data-theme') === 'dark';
      const ink = dark ? '#cfc9e8' : '#4d4b67';
      const regionMap = this.mapGroups;
      const data = this.mapGeo.features.map(feature=>{
        const name = feature.properties.name || feature.properties.fullname;
        const record = regionMap.get(norm(name));
        const value = this.mapMetric==='count' ? record?.count : (record?.n ? record.sum/record.n : null);
        return {name, value:value || null};
      });
      const max = Math.max(1,...data.map(item=>item.value || 0));
      const neutral = dark ? '#38364c' : '#e8e7ec';
      const low = dark ? '#464363' : '#ece9f9';
      const high = dark ? '#c3b6ff' : '#6656bd';
      const hasSelection = this.selectedRegions.size > 0;
      data.forEach(item=>{
        const active=this.online
          ? [...this.selectedRegions].some(value=>this.districtFor(value)===norm(item.name))
          : this.selectedRegions.has(norm(item.name));
        item.itemStyle={
          areaColor: active ? (dark ? '#b7a9ff' : '#8271dc')
            : item.value ? (item.value/max>.66 ? high : item.value/max>.33 ? '#8b80db' : low) : neutral,
          borderColor: active ? '#e6b5d0' : (dark ? '#6b647b' : '#fff'),
          borderWidth: active ? 3 : 1,
          opacity: active || !hasSelection ? 1 : .55
        };
        item.label={color:active ? '#1b1531' : ink};
      });
      const view = readMapView(this._mapChart);
      this._mapChart.setOption({
        ...this.motion(),
        backgroundColor: 'transparent',
        tooltip: {
          trigger: 'item',
          confine: true,
          backgroundColor: dark ? '#302d47' : '#fff',
          borderColor: dark ? '#585273' : '#e4e2eb',
          textStyle: { color: ink },
          formatter: (p) => {
            const r = regionMap.get(norm(p.name));
            if (this.online && !r?.count) return `${p.name}<br/>当前样本暂无可归入该区的记录`;
            return `${p.name}<br/>房源数量：${r ? r.count : 0} 套<br/>平均挂牌总价：${r && r.n ? (r.sum/r.n).toFixed(1) + ' 万元' : '—'}`;
          }
        },
        series: [{
          type: 'map',
          map: MAP_NAME,
          roam: true,
          scaleLimit: { min: 1, max: 10 },
          zoom: view ? view.zoom : 1,
          center: view ? view.center : null,
          layoutCenter: ['51%', '47%'],
          layoutSize: '94%',
          selectedMode: false,
          label: { show: true, fontSize: 9, color: ink, formatter: (p) => p.name.replace(/区$/, '') },
          itemStyle: { areaColor: dark ? '#38364c' : '#e8e7ec', borderColor: dark ? '#6b647b' : '#fff', borderWidth: 1 },
          emphasis: { label: { show: true }, itemStyle: { areaColor: '#D8B4E3' } },
          data
        }]
      }, {lazyUpdate:true});
    }
  }
};
</script>

<style scoped>
.map-coverage {display:block;margin:6px 0 0;font-size:12px;color:var(--shell-muted);}
.insights-board{display:grid;gap:12px;margin-top:0;margin-bottom:10px}
.insight-main{display:grid;grid-template-columns:1fr;gap:12px}
.insight-secondary{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}
.insight-card{background:var(--shell-panel);border:1px solid var(--shell-line);border-radius:15px;padding:14px;min-width:0;color:var(--shell-text);box-shadow:0 5px 16px #11112e09}
.insight-head{display:flex;justify-content:space-between;align-items:center;gap:10px;min-height:24px}.insight-head strong{font-size:14px;font-weight:760}
.compact-head{margin-bottom:6px}
.map-content{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(170px,.88fr);gap:10px;margin-top:6px}
.geo-pane{min-width:0;height:214px}.geo-chart{height:100%;width:100%}
.geo-fallback{height:100%;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:10px;text-align:center;padding:14px;color:var(--shell-muted);background:var(--shell-inset);border-radius:10px}
.geo-fallback strong{font-size:13px;color:var(--shell-text)}.geo-fallback span{font-size:11px;line-height:1.65}
.retry-link,.mini-link{border:0;background:none;color:var(--shell-accent);font-size:11px;cursor:pointer;padding:0}
.rank-top{display:flex;justify-content:space-between;gap:6px;margin:4px 0 10px;font-size:12px}.region-rank{width:100%;display:grid;grid-template-columns:72px 1fr 46px;align-items:center;gap:8px;text-align:left;padding:8px 4px;border:0;border-bottom:1px solid var(--shell-line);background:transparent;color:var(--shell-text);cursor:pointer;font-size:11px;border-radius:6px}.region-rank:hover,.region-rank.selected{background:var(--shell-inset)}.rank-title{overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.rank-bar,.micro-track{display:block;height:8px;border-radius:3px;background:var(--shell-inset);overflow:hidden}.rank-bar i,.micro-track i{display:block;height:100%;border-radius:3px;background:#9688e5}.region-rank b{font-size:10px;font-weight:700;text-align:right;white-space:nowrap}
.metric-switch{display:flex;gap:3px;padding:3px;border-radius:25px;background:var(--shell-inset)}.metric-switch button{padding:5px 9px;border:0;border-radius:18px;background:none;color:var(--shell-muted);font-size:11px;cursor:pointer}.metric-switch button.active{background:#8e80e3;color:#fff}
.small-insight{min-height:184px}
.micro-list{margin-top:6px}.interactive-list{display:grid;gap:8px}.micro-line{display:grid;grid-template-columns:72px minmax(0,1fr) 30px;gap:7px;align-items:center;font-size:11px;padding:0;border:0;background:none;color:var(--shell-text);text-align:left}.micro-line>span{overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.micro-line b{text-align:right;font-size:11px}.clickable{cursor:pointer;padding:6px 4px;border-radius:8px}.clickable.active,.decor-button.active,.age-col.active{background:var(--shell-inset)}
.age-bars{height:132px;display:flex;gap:7px;align-items:end;margin-top:10px}.age-col{flex:1;min-width:0;display:flex;align-items:center;flex-direction:column;justify-content:flex-end;gap:5px;border:0;background:none;color:var(--shell-text);padding:4px;border-radius:8px;cursor:pointer}.age-bar-wrap{height:86px;width:100%;display:flex;align-items:end;background:var(--shell-inset);border-radius:4px;overflow:hidden}.age-bar-wrap i{display:block;width:100%;background:#9D90F2;border-radius:4px 4px 0 0}.age-col span{font-size:9px;color:var(--shell-muted);white-space:nowrap}.age-col b{font-size:10px}
.decor-content{padding-top:10px}.percent-track{height:18px;border-radius:6px;display:flex;overflow:hidden;background:var(--shell-inset)}.decor-list{display:grid;gap:7px;margin-top:12px}.decor-button{display:grid;grid-template-columns:10px 1fr auto;gap:9px;align-items:center;font-size:11px;border:0;background:none;color:var(--shell-text);text-align:left;padding:6px;border-radius:8px;cursor:pointer}.decor-button i{width:10px;height:10px;border-radius:3px}.decor-button b{font-size:11px}
.extra-head{gap:8px;align-items:center;flex-wrap:wrap}.extra-actions{display:flex;align-items:center;gap:8px}.extra-select{max-width:100%;min-width:0;width:136px;border:1px solid var(--shell-line);border-radius:8px;background:var(--shell-inset);color:var(--shell-text);padding:6px 8px;font-size:11px;cursor:pointer}.extra-chart{height:148px;width:100%;margin-top:8px;min-width:0}.extra-empty{height:148px;display:grid;place-items:center;color:var(--shell-muted);font-size:12px}
.word-cloud-box{display:flex;flex-wrap:wrap;align-content:flex-start;gap:10px;min-height:148px;padding-top:10px}.word-chip{border:0;border-radius:999px;background:rgba(157,144,242,.12);color:var(--shell-text);padding:7px 12px;line-height:1;cursor:pointer;transition:.18s ease}.word-chip.active{background:#9D90F2;color:#fff;box-shadow:0 10px 20px rgba(157,144,242,.25)}
.empty-mini{color:var(--shell-muted);font-size:11px;margin-top:22px;text-align:center}
@media(max-width:1050px){.insight-secondary{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:620px){.insight-secondary{grid-template-columns:1fr}.map-content{grid-template-columns:1fr}.geo-pane{height:220px}.extra-select{width:144px}}
</style>

<style scoped>
/* Map shares its row with a real, interactive area histogram. */
.insight-main{grid-template-columns:minmax(0,1.5fr) minmax(320px,.9fr)!important;align-items:stretch}
.map-insight,.area-insight{min-height:260px}
.area-insight{display:flex;flex-direction:column}
.area-histogram{height:204px;display:flex;align-items:end;gap:6px;min-width:0;padding-top:14px}
.area-col{flex:1 1 0;min-width:0;display:flex;flex-direction:column;align-items:center;gap:5px;justify-content:flex-end;border:0;background:none;color:var(--shell-text);padding:6px 2px;border-radius:8px;cursor:pointer}
.area-bar-wrap{height:135px;width:100%;max-width:55px;display:flex;align-items:end;justify-content:center;background:var(--shell-inset);border-radius:5px;overflow:hidden}
.area-bar-wrap i{display:block;width:100%;background:#9D90F2;border-radius:5px 5px 0 0;min-height:0}
.area-col span{font-size:10px;color:var(--shell-muted);white-space:nowrap}.area-col b{font-size:11px}
.area-col.active,.area-col:hover{background:var(--shell-inset)}
.area-col.active .area-bar-wrap i,.age-col.active .age-bar-wrap i{background:#E6B5D0}
.age-bars{display:grid!important;grid-template-columns:repeat(5,minmax(0,1fr));grid-template-rows:minmax(0,1fr);align-items:stretch;gap:4px}
.age-col{width:100%;min-width:0}
.age-bar-wrap{width:100%;max-width:55px}
.micro-line.active,.decor-button.active{outline:1px solid #9D90F2}
.region-rank.selected{outline:1px solid #9D90F2}
@media(max-width:1180px){.insight-main{grid-template-columns:1fr!important}}
@media(max-width:640px){.area-histogram{height:190px}.area-bar-wrap{height:110px}.area-col span{font-size:9px}}
</style>

<style scoped>
.price-bars{height:132px;display:flex;gap:6px;align-items:end;margin-top:10px}
.price-col{flex:1;min-width:0;display:flex;align-items:center;flex-direction:column;justify-content:flex-end;gap:5px;border:0;background:none;color:var(--shell-text);padding:4px;border-radius:8px;cursor:pointer}
.price-bar-wrap{height:85px;width:100%;display:flex;align-items:end;background:var(--shell-inset);border-radius:4px;overflow:hidden}
.price-bar-wrap i{display:block;width:100%;background:#9D90F2;border-radius:4px 4px 0 0}
.price-col:nth-child(even) .price-bar-wrap i{background:#E6B5D0}
.price-col span{font-size:9px;color:var(--shell-muted);white-space:nowrap}
.price-col b{font-size:10px}
.price-col.active{background:var(--shell-inset);outline:1px solid #9D90F2}
@media(max-width:1450px){.insight-secondary{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:1050px){.insight-secondary{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:620px){.insight-secondary{grid-template-columns:1fr}}
</style>

<style scoped>
/* True 2-row x 4-column Bento: map spans two cells, six charts occupy one each. */
.insights-board {
  display:grid !important;
  grid-template-columns:repeat(4,minmax(0,1fr)) !important;
  grid-auto-flow:row;
  gap:12px;
  align-items:stretch;
}
.insight-main,.insight-secondary {
  display:contents !important;
}
.insights-board .map-insight {
  grid-column:span 2;
  min-width:0;
  min-height:260px;
}
.insights-board .area-insight,
.insights-board .small-insight {
  grid-column:span 1;
  min-width:0;
  min-height:260px;
}
.insights-board .geo-pane { height:210px; }
.insights-board .map-content {
  grid-template-columns:minmax(0,1.35fr) minmax(155px,.85fr);
  gap:8px;
}
.insights-board .region-rank { padding:6px 3px; }
.insights-board .age-bars,
.insights-board .price-bars { margin-top:14px; }
.insights-board .extra-chart { height:196px; }
.insights-board .word-cloud-box { min-height:196px; }
@media(max-width:1150px) {
  .insights-board { grid-template-columns:repeat(2,minmax(0,1fr)) !important; }
  .insights-board .map-insight { grid-column:span 2; }
}
@media(max-width:650px) {
  .insights-board { grid-template-columns:minmax(0,1fr) !important; }
  .insights-board .map-insight,
  .insights-board .area-insight,
  .insights-board .small-insight { grid-column:span 1; }
  .insights-board .map-content { grid-template-columns:1fr; }
}
</style>

<style>
.dashboard .insights-board .insight-card {box-shadow:none!important;}
</style>

<style scoped>
/* Balanced, densely filled two-row chart grid. No card shadows. */
.insights-board { grid-template-rows:minmax(258px,auto) minmax(242px,auto);gap:11px!important;margin-bottom:0!important; }
.insights-board .insight-card { min-height:0!important;height:100%;padding:13px 14px!important;display:flex;flex-direction:column;box-shadow:none!important; }
.insights-board .map-insight { grid-column:span 2; }
.insights-board .map-content { flex:1 1 auto;min-height:0;align-items:stretch; }
.insights-board .geo-pane { height:206px!important; }
.insights-board .region-list { display:flex;flex-direction:column;justify-content:space-between;min-height:0; }
.insights-board .region-rank { flex:1 1 auto;min-height:27px;padding:4px 3px; }
.insights-board .area-histogram { flex:1; height:auto!important;min-height:160px; padding-top:8px; }
.insights-board .area-col { height:100%; }
.insights-board .area-bar-wrap { height:auto!important;flex:1 1 auto;min-height:105px;max-height:166px; }
.insights-board .micro-list { flex:1 1 auto;align-content:space-evenly;gap:5px;margin-top:5px; }
.insights-board .micro-line { min-height:29px; }
.insights-board .age-bars,.insights-board .price-bars { flex:1; height:auto!important;min-height:154px;margin-top:8px;align-items:stretch; }
.insights-board .age-col,.insights-board .price-col { height:100%;justify-content:flex-end; }
.insights-board .age-bar-wrap,.insights-board .price-bar-wrap { height:auto!important;max-height:156px;flex:1 1 auto;min-height:100px; }
.insights-board .decor-content { flex:1 1 auto;padding-top:17px;display:flex;flex-direction:column;justify-content:center; }
.insights-board .decor-list { margin-top:12px;gap:4px; }
.insights-board .decor-button { min-height:27px; }
.insights-board .extra-chart { flex:1 1 auto;height:175px!important;min-height:155px;margin-top:5px; }
.insights-board .word-cloud-box { flex:1 1 auto;min-height:170px;align-content:center; }
.insights-board .extra-empty { flex:1; }
@media(max-width:1150px){.insights-board{grid-template-rows:auto}.insights-board .insight-card{min-height:230px!important}}
@media(max-width:650px){.insights-board .insight-card{height:auto;min-height:220px!important}}
</style>

<style scoped>
/* Top and bottom Bento rows share the same card height. */
.insights-board {grid-template-rows:repeat(2,minmax(260px,auto))!important;}
.insights-board .insight-card {height:100%;min-height:260px!important;box-shadow:none!important;}
@media(max-width:1150px){.insights-board{grid-template-rows:none!important;grid-auto-rows:minmax(260px,auto);}}
</style>

<style scoped>
.map-reset{white-space:nowrap;padding:4px 8px;border-radius:6px;border:1px solid var(--shell-line)}
.map-reset:disabled{opacity:.5;cursor:not-allowed}
.geo-chart{cursor:grab;touch-action:none}
.geo-chart:active{cursor:grabbing}
</style>

<style scoped>
/* Staggered Bento: a 260px baseline, map = 1.30 rows, unchanged 11px gap.
   The two short cards share the map's columns; the right columns stay level. */
@media (min-width: 1151px) {
  .insights-board {
    --insight-row: clamp(260px, 33dvh, 360px);
    --insight-gap: 11px;
    --map-extra: calc(var(--insight-row) * 0.30);
    grid-template-rows: var(--insight-row)
      calc(var(--map-extra) - var(--insight-gap))
      calc(var(--insight-row) - var(--map-extra)) !important;
    gap: var(--insight-gap) !important;
  }
  .insights-board .insight-card {
    box-sizing: border-box;
    min-height: 0 !important;
    height: 100%;
  }
  .insights-board .map-insight { grid-column: 1 / 3; grid-row: 1 / 3; }
  .insights-board .area-insight { grid-column: 3; grid-row: 1; }
  .insights-board .age-insight { grid-column: 4; grid-row: 1; }
  .insights-board .layout-insight { grid-column: 1; grid-row: 3; }
  .insights-board .decor-insight { grid-column: 2; grid-row: 3; }
  .insights-board .price-insight { grid-column: 3; grid-row: 2 / 4; }
  .insights-board .extra-insight { grid-column: 4; grid-row: 2 / 4; }
  .insights-board .geo-pane { height: auto !important; min-height: 0; }
  .insights-board .layout-insight .micro-list {
    gap: 2px; margin-top: 0; min-height: 0; overflow-y: auto;
    align-content: start;
  }
  .insights-board .layout-insight .micro-line {
    min-height: 20px; padding: 2px 4px;
  }
  .insights-board .decor-insight .decor-content {
    padding-top: 0; min-height: 0; justify-content: flex-start;
  }
  .insights-board .decor-insight .percent-track { flex-shrink: 0; height: 14px; }
  .insights-board .decor-insight .decor-list {
    margin-top: 5px; gap: 2px; min-height: 0; overflow-y: auto;
  }
  .insights-board .decor-insight .decor-button {
    min-height: 20px; padding: 2px 6px;
  }
}
@media (max-width: 650px) {
  .insights-board .map-insight { grid-column: span 1; }
}
</style>


<style scoped>
/* Preserve the 1.30-row map and the 11px gutters; the two bottom-left
   cards share one short grid track instead of creating implicit rows. */
@media (min-width: 1151px) {
  .insights-board > .insight-secondary > .bottom-split-group {
    grid-column: 1 / 3;
    grid-row: 3;
    display: grid;
    grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr);
    gap: 11px;
    min-width: 0;
    min-height: 0;
    height: 100%;
    align-self: stretch;
  }
  .insights-board .bottom-split-group > .month-insight,
  .insights-board .bottom-split-group > .decor-insight {
    grid-row: 1 !important;
    grid-column: auto !important;
    box-sizing: border-box;
    min-width: 0;
    min-height: 0 !important;
    height: 100%;
    overflow: hidden;
  }
  .insights-board .bottom-split-group .month-chart {
    flex: 1 1 0%;
    display: block;
    width: 100%;
    height: 100% !important;
    min-height: 0 !important;
    margin-top: 4px;
  }
  .insights-board .bottom-split-group .decor-content {
    flex: 1 1 0%;
    padding-top: 5px;
    min-height: 0 !important;
    justify-content: flex-start;
  }
  .insights-board .bottom-split-group .percent-track {
    flex: none;
    height: 13px;
  }
  .insights-board .bottom-split-group .decor-list {
    margin-top: 5px;
    gap: 1px;
    min-height: 0;
    overflow-y: auto;
  }
  .insights-board .bottom-split-group .decor-button {
    padding: 2px 5px;
    min-height: 19px;
  }
  .insights-board .age-bars,
  .insights-board .price-bars { gap: 4px; }
  .insights-board .age-col span,
  .insights-board .price-col span {
    white-space: normal;
    text-align: center;
    line-height: 1.15;
    overflow-wrap: anywhere;
  }
}
@media (max-width: 1150px) {
  .insights-board .bottom-split-group {
    display: grid;
    grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
    align-items: stretch;
    gap: 11px;
    min-width: 0;
  }
  .insights-board .bottom-split-group > .insight-card {
    min-width: 0;
    min-height: 230px !important;
    height: 100%;
  }
  .insights-board .bottom-split-group .month-chart {
    width: 100%;
    height: 168px;
    min-height: 148px;
  }
}
@media (max-width: 650px) {
  .insights-board .bottom-split-group {grid-template-columns: minmax(0, 1fr);}
}
</style>


<style scoped>
/* Six age buckets fit on one row, without increasing the dashboard card height. */
.insights-board .age-insight .age-bars {
  display: grid !important;
  grid-template-columns: repeat(5, minmax(0, 1fr)) !important;
  grid-template-rows: minmax(0, 1fr);
  gap: 3px !important;
  width: 100%;
  min-width: 0;
  min-height: 0 !important;
  align-items: stretch;
}
.insights-board .age-insight .age-col {
  display: flex;
  width: 100%;
  min-width: 0;
  height: 100%;
  min-height: 0;
  padding: 2px 0;
  gap: 4px;
  justify-content: flex-end;
  overflow: hidden;
}
.insights-board .age-insight .age-bar-wrap {
  flex: 1 1 0%;
  min-width: 0;
  width: 100%;
  height: auto !important;
  min-height: 28px;
  max-height: 156px;
}
.insights-board .age-insight .age-col span {
  display: block;
  width: 100%;
  font-size: 9px;
  line-height: 1.2;
  text-align: center;
  white-space: normal;
  overflow-wrap: anywhere;
  flex: none;
}
.insights-board .age-insight .age-col b {
  font-size: 10px;
  line-height: 1.1;
  flex: none;
}
</style>

<style scoped>
/* Exactly five dynamically computed bins across all three distributions. */
.insights-board .age-insight .age-bars {
  grid-template-columns:repeat(5,minmax(0,1fr))!important;
}
.insights-board .area-insight .area-histogram,
.insights-board .price-insight .price-bars {gap:4px}
.insights-board .age-insight .age-col span,
.insights-board .area-insight .area-col span,
.insights-board .price-insight .price-col span {
  font-size:9px;
  line-height:1.18;
  text-align:center;
  white-space:normal;
  overflow-wrap:anywhere;
}
</style>

<style scoped>
.insights-board .dimmed {opacity:.13!important}
.insights-board .zero .age-bar-wrap,.insights-board .zero .area-bar-wrap,
.insights-board .zero .price-bar-wrap,.insights-board .zero .micro-track,
.insights-board .zero .rank-bar{outline:1px dashed var(--shell-muted);background:repeating-linear-gradient(135deg,transparent 0 5px,rgba(150,136,229,.12) 5px 8px)}
.insights-board .zero i{height:0!important;width:0!important}
.insights-board .sample-count{font-size:10px;font-weight:400;color:var(--shell-muted);margin-left:4px}
</style>

<style scoped>
.insights-board .price-bars.dense{overflow-x:auto;overflow-y:hidden;gap:3px;padding-bottom:3px;scrollbar-width:thin}
.insights-board .price-bars.dense .price-col{flex:0 0 36px;min-width:36px}
.insights-board .insight-head{flex-wrap:wrap}
</style>

<style scoped>
.insights-board .price-col.other .price-bar-wrap i,.insights-board .age-col.other .age-bar-wrap i,
.insights-board .area-col.other .area-bar-wrap i{background:#8f95a8!important}
.insights-board .region-rank.other .rank-bar i{background:#8f95a8!important}
</style>


<style scoped>
/* A single stable plot anatomy for all numerical distributions:
   value / expandable bar plot / readable category label. */
.insights-board .area-insight .area-histogram,
.insights-board .age-insight .age-bars,
.insights-board .price-insight .price-bars {
  flex: 1 1 0% !important;
  width: 100%;
  min-width: 0;
  min-height: 0 !important;
  height: auto !important;
  margin: 7px 0 0 !important;
  align-items: stretch !important;
  box-sizing: border-box;
}
.insights-board .area-insight .area-col,
.insights-board .age-insight .age-col,
.insights-board .price-insight .price-col {
  display: grid !important;
  grid-template-columns: minmax(0,1fr);
  /* Compact fallback; shared content-sized track used where subgrid is supported. */
  grid-template-rows: 19px minmax(0,1fr) var(--histogram-label-height, 28px) !important;
  justify-items: center;
  align-items: stretch !important;
  gap: 3px !important;
  min-width: 0 !important;
  min-height: 0 !important;
  height: 100% !important;
  box-sizing: border-box;
  overflow: visible;
  padding: 2px 1px 0 !important;
}
.insights-board .area-insight .area-col > b,
.insights-board .age-insight .age-col > b,
.insights-board .price-insight .price-col > b {
  grid-row: 1;
  width: 100%;
  text-align: center;
  font-size: 10px;
  line-height: 17px;
}
.insights-board .area-insight .area-col > .area-bar-wrap,
.insights-board .age-insight .age-col > .age-bar-wrap,
.insights-board .price-insight .price-col > .price-bar-wrap {
  grid-row: 2;
  display: flex;
  align-items: flex-end;
  width: 100%;
  height: 100% !important;
  min-height: 0 !important;
  max-height: none !important;
  flex: none !important;
  margin: 0;
}
.insights-board .area-insight .area-col > .area-bar-wrap i,
.insights-board .age-insight .age-col > .age-bar-wrap i,
.insights-board .price-insight .price-col > .price-bar-wrap i {
  display: block;
  align-self: flex-end;
  width: 100%;
  flex: none;
  min-height: 0 !important;
  background: #9D90F2 !important;
}
.insights-board .area-insight .area-col.active > .area-bar-wrap i,
.insights-board .age-insight .age-col.active > .age-bar-wrap i,
.insights-board .price-insight .price-col.active > .price-bar-wrap i {
  background: #E6B5D0 !important;
}
.insights-board .price-insight .price-col.other .price-bar-wrap i,
.insights-board .age-insight .age-col.other .age-bar-wrap i,
.insights-board .area-insight .area-col.other .area-bar-wrap i {
  background: #8f95a8 !important;
}
.insights-board .area-insight .area-col > span,
.insights-board .age-insight .age-col > span,
.insights-board .price-insight .price-col > span {
  grid-row: 3;
  width: 100%;
  min-width: 0;
  box-sizing: border-box;
  margin: 0;
  padding: 4px 0 0;
  font-size: 9px;
  line-height: 1.2;
  text-align: center;
  white-space: normal !important;
  overflow-wrap: anywhere;
  overflow: visible !important;
  max-height: none !important;
}
.insights-board .area-insight .area-col.zero .area-bar-wrap i,
.insights-board .age-insight .age-col.zero .age-bar-wrap i,
.insights-board .price-insight .price-col.zero .price-bar-wrap i {
  height: 0 !important;
}
/* Price columns fill available width until their labels would become unreadable.
   Scroll is enabled only when the calculated column width is genuinely insufficient. */
.insights-board .price-insight .price-bars {
  display: grid !important;
  grid-template-columns: repeat(var(--bin-count),minmax(0,1fr));
  gap: 3px !important;
  overflow: hidden;
  padding: 0 !important;
}
.insights-board .price-insight .price-bars.dense {
  grid-template-columns: repeat(var(--bin-count),minmax(40px,1fr));
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: thin;
  padding-bottom: 7px !important;
}
.insights-board .price-insight .price-bars .price-col {
  flex: none !important;
  width: 100%;
  min-width: 0 !important;
}
.insights-board .extra-insight .extra-chart,
.insights-board .bottom-split-group .month-chart {
  flex: 1 1 0% !important;
  display: block;
  width: 100% !important;
  height: 100% !important;
  min-height: 0 !important;
  box-sizing: border-box;
}
.insights-board .extra-insight .extra-chart {
  margin-top: 4px !important;
}
@media (max-width: 650px) {
  .insights-board .area-insight .area-col,
  .insights-board .age-insight .age-col,
  .insights-board .price-insight .price-col {
    grid-template-rows: 19px minmax(0,1fr) var(--histogram-label-height, 28px) !important;
  }
}
</style>


<style scoped>
/* Label space follows the text, not a blanket 54px reservation.
   Modern grid subgrid shares the tallest category label row across all
   bars, so their plot baselines remain perfectly aligned. */
.insights-board .area-insight .area-histogram,
.insights-board .age-insight .age-bars,
.insights-board .price-insight .price-bars {
  --histogram-label-height: 27px;
}
.insights-board .price-insight .price-bars {
  --histogram-label-height: 44px;
}
@supports (grid-template-rows: subgrid) {
  .insights-board .area-insight .area-histogram,
  .insights-board .age-insight .age-bars,
  .insights-board .price-insight .price-bars {
    display: grid !important;
    grid-template-rows: 19px minmax(0, 1fr) max-content !important;
    align-items: stretch;
    min-height: 0 !important;
  }
  .insights-board .area-insight .area-histogram {
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 4px !important;
  }
  .insights-board .age-insight .age-bars {
    grid-template-columns: repeat(5, minmax(0, 1fr)) !important;
    gap: 3px !important;
  }
  .insights-board .area-insight .area-col,
  .insights-board .age-insight .age-col,
  .insights-board .price-insight .price-col {
    grid-row: 1 / 4;
    grid-template-rows: subgrid !important;
    height: auto !important;
    min-height: 0 !important;
    align-self: stretch;
  }
  .insights-board .area-insight .area-col > span,
  .insights-board .age-insight .age-col > span,
  .insights-board .price-insight .price-col > span {
    align-self: start;
    padding-top: 4px;
    padding-bottom: 1px;
    min-height: 0 !important;
    max-height: none !important;
  }
}
</style>

<style scoped>
/* Decor percentages sit directly below their own colored segment. */
.insights-board .decor-percent-labels {
  display: flex;
  width: 100%;
  min-width: 0;
  margin-top: 5px;
  align-items: start;
  flex: 0 0 auto;
}
.insights-board .decor-percent-labels span {
  display: block;
  min-width: 0;
  overflow: hidden;
  text-align: center;
  color: var(--shell-muted);
  font-size: 10px;
  line-height: 1.3;
  white-space: nowrap;
}
.insights-board .decor-insight .decor-list { margin-top: 7px !important; }
</style>

<style scoped>
@media (prefers-reduced-motion: no-preference) {
  .price-bar-wrap i {transition:height 300ms ease-out;}
  .percent-track span {transition:width 300ms ease-out,opacity 160ms ease-out;}
}
</style>
