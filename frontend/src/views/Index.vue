<template>
  <section class="dashboard">
    <div class="source-line">
      <div class="source-copy">
      <span>{{ source ? sourceCaption : '数据来源' }}<span v-if="refreshError" role="status"> · {{refreshError}}</span></span>
      <small v-if="online" class="source-status">
        <span>上次检查 {{timeLabel(lastCheckedAt)}}</span>
        <span>最近成功采集 {{timeLabel(collectionStatus?.lastSuccess)}}</span>
        <span>快照生成 {{timeLabel(source.loadedAt)}}</span>
        <span v-if="collectionStatus?.lastMessage">{{collectionStatus.lastMessage}}</span>
      </small>
      </div>
      <div class="source-actions">
        <select aria-label="数据范围" v-model="dataset" @change="changeDataset" :disabled="loading">
          <option value="online">在线挂牌样本</option>
          <option value="historical">2017 历史成交</option>
        </select>
        <button class="bi-button" type="button" :disabled="loading" @click="load">{{loading?'读取中…':'重新读取'}}</button>
      </div>
    </div>
    <section class="dashboard-console bi-panel" aria-label="市场指标和操作">
      <div class="kpi-deck" :class="{'filters-open':filterOpen}">
        <button type="button" class="stat kpi-action filter-trigger" :class="{'is-active':filterOpen}"
          :aria-expanded="String(filterOpen)" aria-controls="home-filter-panel" @click="toggleFilters">
          <div class="stat-top"><span>筛选条件</span><span class="stat-glyph">☷</span></div>
          <div class="stat-inline filter-main" :class="{'has-selection':analysisFilterCount,'many-selection':analysisFilterCount>=6}">
            <strong v-if="!analysisFilterCount">全部</strong>
            <div v-else class="filter-selection-grid" aria-label="当前已选筛选条件">
              <span v-for="f in selectedFilters" :key="f.key" class="filter-selection-item" :title="selectedValues(filters,f.key).join('、')">{{ filterLabel(filters,f.key) }}</span>
            </div>
          </div>
        </button>
        <div v-for="(stat,i) in stats.slice(1,3)" :key="stat.name" class="stat" :class="'stat-'+(i+1)">
          <div class="stat-top"><span>{{ stat.name }}</span><span class="stat-glyph">{{ stat.icon }}</span></div>
          <div class="stat-inline metric-stack"><strong>{{ stat.value }}</strong><small>{{ stat.note }}</small></div>
        </div>
        <button type="button" class="stat kpi-action preview-trigger" :class="{'is-active':previewOpen}"
          :aria-expanded="String(previewOpen)" aria-controls="home-preview-panel" @click="togglePreview">
          <div class="stat-top"><span>匹配房源</span><span class="stat-glyph">▤</span></div>
          <div class="stat-inline metric-stack"><strong>{{ filtered.length.toLocaleString('zh-CN') }} / {{ total.toLocaleString('zh-CN') }}</strong><small>匹配 / 总量</small></div>
        </button>

        <transition name="filter-unfold">
          <div v-if="filterOpen" id="home-filter-panel" class="filter-expanded" role="region" aria-label="筛选条件">
            <div class="filter-expanded-title">
              <b>筛选房源</b>
              <span>已读取 {{ rows.length }} / {{ total }} 套<span v-if="!complete && rows.length"> · 样本</span></span>
              <button type="button" class="filter-close" @click="closeFilters" aria-label="收起筛选">收起 ×</button>
            </div>
            <div class="filter-expanded-controls">
              <div v-for="f in visibleFilterDefs" :key="f.key" class="inline-filter multi-field">
                <template v-if="isMultiKey(f.key)">
                  <button type="button" class="bi-field multi-trigger" :aria-expanded="openMulti===f.key?'true':'false'"
                    @click="openMulti=openMulti===f.key?'':f.key">{{ filterLabel(draftFilters,f.key) || f.placeholder }} <svg class="filter-select-chevron" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">
                <path d="m3.5 6 4.5 4 4.5-4" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
              </svg></button>
                  <div v-if="openMulti===f.key" class="multi-popover" role="group" :aria-label="f.title">
                    <label v-for="item in openOptions" :key="item.value" class="multi-option">
                      <input type="checkbox" :checked="selectedValues(draftFilters,f.key).includes(item.value)"
                        :disabled="item.disabled" @change="setDraftChoice(f.key,item.value)">
                      <span>{{f.key==='year'?item.value+'年':item.value}} <small>{{item.count}} 套</small></span>
                    </label>
                    <button type="button" class="multi-done" @click="openMulti=''">完成</button>
                  </div>
                </template>
                <select v-else v-model="draftFilters[f.key]" class="bi-field"
                  :disabled="f.key==='date' && selectedValues(draftFilters,'time').length!==1"
                  :aria-label="f.placeholder" @change="onFilterChange(f.key)">
                  <option value="">{{f.key==='date'&&selectedValues(draftFilters,'time').length!==1?'先选一个月份':f.placeholder}}</option>
                  <option v-for="item in selectOptions[f.key]" :key="item.value" :value="item.value" :disabled="item.disabled">{{item.value}}（{{item.count}} 套）</option>
                </select>
              </div>
            </div>
            <div class="filter-expanded-actions">
              <button type="button" class="bi-button" :disabled="loading" @click="load">↻ 刷新</button>
              <button type="button" class="bi-button" @click="resetDraftFilters">重置</button>
              <button type="button" class="bi-button primary" @click="applyFilters">应用筛选 ✓</button>
            </div>
          </div>
        </transition>
      </div>
      <div v-if="!complete && rows.length" class="sample-note">分析结果基于已读取的 {{ rows.length }} 条房源，尚未覆盖完整数据库。</div>
    </section>

    <div v-if="removedDepartments.length" class="filter-notice" role="status">
      <span>在线数据按板块分组，已移除当前数据中不存在的区域筛选：{{removedDepartments.join('、')}}。</span>
      <button type="button" class="bi-button" @click="removedDepartments=[]">知道了</button>
    </div>
    <div v-if="rows.length && !filtered.length && analysisFilterCount" class="filter-notice" role="status">
      <span>当前筛选没有匹配房源，已加载 {{total}} 条记录。</span>
      <button type="button" class="bi-button" @click="resetFilters">清除全部筛选</button>
    </div>
    <MarketPulse v-if="source && source.recordKind==='online_listings'" :activity="activity" />
    <div v-if="error" class="alert bi-panel" role="alert">{{ error }}。请检查 Flask 是否运行以及 /api 代理配置。</div>
    <div v-if="loading && !rows.length && !error" class="state-panel bi-panel" role="status">
      <div class="state-mark loading-mark">◌</div><h2>正在读取房源数据</h2>
    </div>
    <div v-else-if="source && source.recordKind === 'online_listings' && !rows.length" class="state-panel bi-panel" role="status">
      <h2>等待首批挂牌数据入库</h2>
    </div>
    <div v-else-if="!error" class="analysis-stage">
      <div class="analysis-behind" :class="{'is-covered':previewOpen}" :aria-hidden="previewOpen ? 'true' : 'false'">
        <HousingInsightBoard :historical="historical" :online="source && source.recordKind === 'online_listings'" :rows="rows" :filters="filters" :complete="complete" :price-bin-definitions="priceBinDefinitions" :brush-ranges="brushRanges"
          @toggle-filter="toggleFilter" @select-departments="selectDepartments" @clear-analysis-filters="clearAnalysisFilters" />
      </div>
      <transition name="preview-slide" @after-enter="refreshChartSizes" @after-leave="refreshChartSizes">
        <article v-if="previewOpen" id="home-preview-panel" class="preview-overlay bi-panel" role="region" aria-label="匹配房源预览">
          <div class="preview-head">
            <div><h2>匹配房源 <span>{{ filtered.length.toLocaleString('zh-CN') }} / {{ total.toLocaleString('zh-CN') }} 套</span></h2>
              <p>查看当前筛选下的房源</p></div>
            <div class="preview-actions">
              <button v-if="dataset!=='historical'" type="button" class="bi-button primary" @click="openHouses">查看全部房源 →</button>
              <button type="button" class="bi-button" @click="togglePreview">返回分析图表</button>
            </div>
          </div>
          <div class="table-scroll">
            <table><thead><tr><th>区域</th><th>小区</th><th>户型</th><th>装修</th><th>面积</th><th>{{historical?'成交总价':'房源总价'}}</th><th>{{historical?'成交日期':online?'首次采集':'记录日期'}}</th><th>详情</th></tr></thead>
              <tbody v-if="filtered.length">
                <tr v-for="(r,i) in filtered.slice(0,30)" :key="r.id || i">
                  <td>{{ r.department || '—' }}</td><td>{{ r.docHospital || '—' }}</td>
                  <td>{{ r.type || '—' }}</td><td>{{ r.gender || '—' }}</td>
                  <td>{{ number(r.height,'㎡') }}</td><td class="price">{{ number(r.weight,'万') }}</td>
                  <td>{{ r.firstSeen?.slice(0,10) || r.time || '—' }}</td>
                  <td><router-link :to="detailRoute(r,i)" class="detail-link" @click.native="rememberHouse(r,i)">查看详情</router-link></td>
                </tr>
              </tbody>
              <tbody v-else><tr><td colspan="8" class="empty">当前条件下暂无匹配房源。可以返回筛选条件重新选择。</td></tr></tbody>
            </table>
          </div>
          <p v-if="filtered.length>30" class="preview-tip">{{dataset==='historical'?'预览前 30 条历史成交。':'预览前 30 条；完整记录请进入房源明细页。'}}</p>
        </article>
      </transition>
    </div>
  </section>
</template>

<script>
import MarketPulse from '../components/MarketPulse.vue';
import HousingInsightBoard from '../components/HousingInsightBoard.vue';
import { getChartRows, getCollectionStatus, houseNumber } from '../api/housing';
import { BLANK_FILTERS, filterDefinitions, cloneFilters, serializeFilters, filtersEqual, isMultiKey, selectedValues, hasSelection, toggleSelection, filterLabel, housingFacetOptions, reconcileOnlineDepartments, listingYear, recordMonth, normalizedQuery, matchesHousing, rowsWithoutDimension, buildPriceBinsFD, numericExtent, priceRangeDrift, distributionSelectionRange } from '../utils/housingFilters';

export default {
  name: 'HousingDashboard',
  components: { HousingInsightBoard, MarketPulse },
  data() {
    return {
      rows: [],
      total: 0,
      complete: false,
      loading: false,
      error: '',
      refreshError: '',
      removedDepartments: [],
      filterOpen: false,
      previewOpen: false,
      source: null,
      activity: null,
      lastCheckedAt: null,
      collectionStatus: null,
      dataset: 'online',
      filters: cloneFilters(BLANK_FILTERS),
      brushRanges: {areaBucket:null,ageBucket:null,priceBucket:null},
      draftFilters: cloneFilters(BLANK_FILTERS),
      openMulti:'',
      filterDefs: filterDefinitions
    };
  },
  computed: {
    historical() { return !!this.source && this.source.recordKind === 'historical_transaction'; },
    online() {return this.source?.recordKind==='online_listings';},
    sourceCaption() {
      if (this.historical) return `北京 · ${this.source.year} 年成交样本 · ${this.source.label}（离线）`;
      if (this.source.recordKind === 'listing_snapshot') return `${this.source.label} · 采集于 ${this.source.collectedAt.slice(0,10)}（离线）`;
      if (this.source.kind === 'mock') return '模拟数据 · 课程演示';
      if (this.source.kind === 'db') {
        const checked = new Date(this.source.loadedAt).toLocaleTimeString('zh-CN');
        if (this.online) {
          const start=this.activity?.startedAt?.slice(0,10);
          const cadence=this.collectionStatus?.intervalSeconds;
          const schedule=this.collectionStatus?.scheduled && cadence ? ` · 每 ${cadence/60} 分钟采集` : '';
          return `链家北京公开挂牌第一页 · 已发现 ${this.total} 套${start ? ' · 追踪始于 '+start : ''}${schedule} · 每 30 秒检查`;
        }
        return `本地数据库 · 每 30 秒检查 · 快照生成于 ${checked}`;
      }
      return this.source.label;
    },
    visibleFilterDefs() {
      if (this.online) {
        const months=new Set(this.rows.map(row=>row.firstSeen && recordMonth(row)).filter(Boolean));
        return this.filterDefs.filter(f=>!['year','date'].includes(f.key) && (f.key!=='time'||months.size>1))
          .map(f=>f.key==='time'?{...f,title:'首次采集月份',placeholder:'全部采集月份'}:f);
      }
      return this.filterDefs.filter(f=>f.key!=='year'||this.rows.some(listingYear)||hasSelection(this.draftFilters,'year'));
    },
    selectOptions() {
      if (!this.filterOpen) return {};
      return Object.fromEntries(this.visibleFilterDefs.filter(f=>!isMultiKey(f.key))
        .map(f=>[f.key,housingFacetOptions(f.key,this.rows,this.draftFilters)]));
    },
    openOptions() {
      return this.openMulti ? housingFacetOptions(this.openMulti,this.rows,this.draftFilters) : [];
    },
    priceBinDefinitions() {
      const rows=rowsWithoutDimension(this.rows,this.filters,'priceBucket');
      // Freeze the price axis for as long as its own brush is active.
      if(this.filters.priceBucket && this._priceBinsMemo)return this._priceBinsMemo.bins;
      const extent=numericExtent(rows,'weight');
      if(!extent)return this._priceBinsMemo?this._priceBinsMemo.bins:[];
      if(this._priceBinsMemo && extent.min>=this._priceBinsMemo.bins[0].min && priceRangeDrift(this._priceBinsMemo.extent,extent)<.25)
        return this._priceBinsMemo.bins;
      const bins=buildPriceBinsFD(rows);
      this._priceBinsMemo={extent,bins};
      return bins;
    },
    filtered() {
      return this.rows.filter((row) => matchesHousing(row, this.filters));
    },
    analysisFilterCount() {
      return Object.keys(BLANK_FILTERS).filter(key=>hasSelection(this.filters,key)).length;
    },
    selectedFilters() {
      return this.filterDefs.filter(f=>hasSelection(this.filters,f.key));
    },
    filterSummary() {
      return this.selectedFilters.length ? this.selectedFilters.map(f=>filterLabel(this.filters,f.key)).join(' · ') : '全部';
    },
    stats() {
      const prices = this.filtered.map((x) => houseNumber(x.weight)).filter((x) => x !== null);
      const areas = this.filtered.map((x) => houseNumber(x.height)).filter((x) => x !== null);
      const average = (arr) => (arr.length ? (arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(1) : '—');
      return [
        { name: '匹配房源', value: this.filtered.length.toLocaleString('zh-CN'), note: '当前筛选结果', icon: '⌂' },
        { name: this.historical ? '成交均价' : '房源均价', value: average(prices), note: '万元 / 套', icon: '¥' },
        { name: '平均面积', value: average(areas), note: '平方米 / 套', icon: '▣' },
        { name: '房源总量', value: this.total.toLocaleString('zh-CN'), note: '后端返回的数据总量', icon: '▤' }
      ];
    }
  },
  watch: {
    '$route.query': {
      deep: true,
      handler(query) {
        const requested=normalizedQuery(query||{});
        const next=this.reconcileSourceFilters(requested);
        if(filtersEqual(next,this.filters)){
          if(next!==requested)this.$router.replace({path:'/',query:serializeFilters(next)}).catch(()=>{});
          return;
        }
        this.syncBrushRanges(next);
        this.filters=next;
        this.draftFilters=cloneFilters(next);
      }
    },
    filters: {
      deep: true,
      handler(value) {
        const query=serializeFilters(value);
        if(JSON.stringify(query)===JSON.stringify(serializeFilters(normalizedQuery(this.$route.query||{}))))return;
        this.$router.replace({path:'/',query}).catch(()=>{});
      }
    }
  },
  mounted() {
    this.filters=normalizedQuery(this.$route.query || {});
    this.syncBrushRanges(this.filters);
    this.draftFilters=cloneFilters(this.filters);
    this.load();
    this.snapshotTimer = window.setInterval(() => {
      if (!document.hidden && this.source?.autoRefresh && !this.loading) this.loadSnapshot(true);
    }, 30000);
  },
  beforeDestroy() {
    window.clearInterval(this.snapshotTimer);
    this.requestId++;
  },
  methods: {
    isMultiKey,selectedValues,filterLabel,
    setDraftChoice(key,value){
      this.draftFilters=toggleSelection(this.draftFilters,key,value);
    },
    syncBrushRanges(filters){
      // Numeric intervals are the authoritative brush selection state; labels
      // remain for compatible URLs, form values and cross-page filtering.
      this.brushRanges={
        areaBucket:distributionSelectionRange(filters.areaBucket),
        ageBucket:distributionSelectionRange(filters.ageBucket),
        priceBucket:distributionSelectionRange(filters.priceBucket)
      };
    },
    number(v, unit) {
      const n = houseNumber(v);
      return n === null ? '—' : `${n} ${unit}`;
    },
    toggleFilters() {
      if(!this.filterOpen)this.draftFilters=cloneFilters(this.filters);
      this.filterOpen=!this.filterOpen;
    },
    closeFilters(){this.draftFilters=cloneFilters(this.filters);this.filterOpen=false;this.openMulti='';},
    resetDraftFilters(){this.draftFilters=cloneFilters(BLANK_FILTERS);this.applyFilters();},
    applyFilters(){this.syncBrushRanges(this.draftFilters);this.filters=cloneFilters(this.draftFilters);this.filterOpen=false;this.openMulti='';},
    togglePreview() {
      this.previewOpen = !this.previewOpen;
      this.$nextTick(this.refreshChartSizes);
    },
    refreshChartSizes() {
      window.dispatchEvent(new Event('resize'));
    },
    timeLabel(value) {
      return value ? new Date(value).toLocaleString('zh-CN',{hour12:false}) : '—';
    },
    reconcileSourceFilters(filters) {
      if (this.source?.recordKind !== 'online_listings') return filters;
      const result = reconcileOnlineDepartments(filters,this.rows);
      if (result.removed.length) this.removedDepartments = result.removed;
      const next=result.filters;
      const valid=new Set(this.rows.filter(row=>row.firstSeen).map(recordMonth));
      const months=selectedValues(next,'time').filter(value=>valid.has(value));
      if (!next.date && !hasSelection(next,'year') && months.length===selectedValues(next,'time').length) return next;
      return {...next,time:months,date:'',year:[]};
    },
    resetFilters() {
      this.syncBrushRanges(BLANK_FILTERS);
      this.filters = cloneFilters(BLANK_FILTERS);
      this.draftFilters = cloneFilters(BLANK_FILTERS);
      this.removedDepartments = [];
    },
    clearAnalysisFilters() {
      const next={...this.filters,ageBucket:'',areaBucket:'',keyword:[]};
      this.syncBrushRanges(next);
      this.filters=next;
    },
    onFilterChange(key) {
      if (key==='time') this.draftFilters.date='';
    },
    selectDepartments(department) {
      const next = {...this.filters,department};
      this.syncBrushRanges(next);
      this.filters = next;
      if (this.filterOpen) this.draftFilters = cloneFilters(next);
    },
    toggleFilter({ key, value }) {
      if (!key) return;
      const next = toggleSelection(this.filters,key,value);
      this.syncBrushRanges(next);
      this.filters = next;
      if(this.filterOpen)this.draftFilters=cloneFilters(next);
    },
    detailKey(row, index) {
      return row.id !== null && row.id !== undefined && String(row.id) !== ''
        ? String(row.id) : 'overview-row-' + index;
    },
    detailRoute(row, index) {
      const query = {...serializeFilters(this.filters),from:'overview',record:JSON.stringify(row)};
      return { name: 'HouseDetail', params: { id: this.detailKey(row,index) }, query };
    },
    rememberHouse(row,index) {
      try { sessionStorage.setItem('housing-detail-' + this.detailKey(row,index), JSON.stringify(row)); }
      catch (e) { /* Session storage may be unavailable. */ }
    },
    openHouses() {
      this.$router.push({path:'/houses',query:serializeFilters(this.filters)});
    },
    changeDataset() {
      this.closeFilters();
      this.resetFilters();
      this.rows = [];
      this.total = 0;
      this.source = null;
      this._priceBinsMemo = null;
      return this.load();
    },
    load() { return this.loadSnapshot(false); },
    async loadSnapshot(background) {
      if (this.loading) return;
      this.loading = true;
      this.refreshError = '';
      if (!background) this.error = '';
      const id = this.requestId = (this.requestId || 0) + 1;
      try {
        const res = await getChartRows(this.source?.revision,this.dataset==='historical'?this.dataset:undefined);
        if (id === this.requestId) this.lastCheckedAt = new Date();
        if (id === this.requestId && res && res.source.revision !== this.source?.revision) {
          this.rows = res.rows;
          this.total = res.total;
          this.complete = res.complete;
          const previousKind = this.source?.recordKind;
          this.source = res.source;
          this.activity = res.activity;
          if (!background && previousKind !== res.source.recordKind) {
            const next = this.reconcileSourceFilters(this.filters);
            if (next !== this.filters) {
              this.syncBrushRanges(next);
              this.filters = next;
              this.draftFilters = cloneFilters(next);
            }
          }
        }
        if (id === this.requestId && this.online) {
          getCollectionStatus().then(status=>{
            if(id===this.requestId) this.collectionStatus=status;
          }).catch(()=>{
            if(id===this.requestId) this.collectionStatus=null;
          });
        }
      } catch (e) {
        if (id === this.requestId) {
          if (this.rows.length) this.refreshError = '更新检查失败，继续显示上一份快照';
          else this.error = e.message;
        }
      } finally {
        if (id === this.requestId) this.loading = false;
      }
    }
  }
};
</script>

<style scoped>
.source-status {display:flex;gap:5px 14px;flex-wrap:wrap;margin-top:4px;color:var(--shell-muted);}
.source-actions {display:flex;align-items:center;gap:8px;}
.source-actions select {background:var(--shell-inset);color:var(--shell-text);border:1px solid var(--shell-line);border-radius:8px;padding:8px;}
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
.dashboard {min-width:0;}
.dashboard .dashboard-console {margin:0 0 13px!important;padding:0!important;background:transparent!important;border:0!important;box-shadow:none!important;overflow:visible!important;}
.kpi-deck {position:relative;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;min-width:0;isolation:isolate;}
.dashboard .stat {display:flex;flex-direction:column;justify-content:center;min-width:0;min-height:102px!important;height:102px!important;padding:14px 18px!important;border:1px solid rgba(148,141,197,.14)!important;border-radius:14px!important;box-shadow:none!important;color:#fff!important;}
.dashboard .stat-top {display:flex;justify-content:space-between;align-items:center;gap:9px;color:#d4d1ec!important;font-size:13px!important;}
.dashboard .stat-glyph {width:28px;height:28px;display:grid;place-items:center;border-radius:8px;background:rgba(255,255,255,.16)!important;color:#fff!important;font-size:17px;}
.dashboard .stat strong {margin:3px 0 1px!important;font-size:clamp(22px,2.1vw,31px)!important;line-height:1.25;color:#fff!important;}
.dashboard .stat small {margin:0!important;display:block;color:#d2d0ed!important;font-size:11px!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.dashboard .kpi-action {font-family:inherit;cursor:pointer;text-align:left;transition:border-color .22s ease,background .22s ease;}
.dashboard .kpi-action:hover,.dashboard .kpi-action:focus-visible,.dashboard .kpi-action.is-active {border-color:#b5a8ff!important;outline:none;}
.dashboard .filter-trigger {background:#342d60!important;}
.dashboard .preview-trigger {background:#282443!important;}
.filter-summary {max-width:100%;}
.filter-expanded {position:absolute;z-index:10;inset:0;min-height:102px;padding:10px 14px;border-radius:14px;background:var(--shell-panel);color:var(--shell-text);border:1px solid #9d90f2;box-shadow:none;display:flex;align-items:center;gap:12px;min-width:0;overflow:hidden;}
.filter-expanded-title {display:flex;align-items:center;gap:8px;flex:0 0 auto;white-space:nowrap;font-size:12px;}
.filter-expanded-title b {font-size:14px;}
.filter-expanded-title span {font-size:10px;color:var(--shell-muted);}
.filter-close {border:0;background:transparent;color:var(--shell-muted);font-size:20px;cursor:pointer;}
.filter-expanded-controls {display:flex;gap:6px;overflow-x:auto;flex:1 1 auto;min-width:0;padding:3px 1px;scrollbar-width:thin;}
.filter-expanded-controls select {flex:0 0 112px;min-width:112px;width:112px;min-height:39px!important;padding:8px!important;font-size:11px;}
.filter-expanded-actions {display:flex;gap:6px;flex:0 0 auto;}
.filter-expanded-actions .bi-button {white-space:nowrap;padding:7px 10px!important;min-height:37px!important;font-size:11px!important;}
.filter-unfold-enter-active,.filter-unfold-leave-active {transition:transform .38s cubic-bezier(.2,.75,.2,1),opacity .24s ease;transform-origin:left center;}
.filter-unfold-enter,.filter-unfold-leave-to {transform:scaleX(.12);opacity:.2;}
.analysis-stage {position:relative;min-width:0;overflow:hidden;}
.analysis-behind {transition:opacity .28s ease;}
.analysis-behind.is-covered {opacity:.08;pointer-events:none;}
.preview-overlay {position:absolute;z-index:5;inset:0;min-width:0;padding:18px!important;border-radius:15px!important;background:var(--shell-panel)!important;box-shadow:none!important;border:1px solid var(--shell-line)!important;overflow-y:auto;overscroll-behavior:contain;}
.preview-slide-enter-active,.preview-slide-leave-active {transition:transform .48s cubic-bezier(.2,.8,.2,1),opacity .3s ease;}
.preview-slide-enter,.preview-slide-leave-to {transform:translateX(101%);opacity:.84;}
.preview-head {display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:16px;}
.preview-head h2 {font-size:19px;margin:0;color:var(--shell-text);}
.preview-head h2 span {font-size:13px;color:var(--shell-muted);}
.preview-head p,.preview-tip {margin:4px 0;font-size:11px;color:var(--shell-muted);}
.preview-actions {display:flex;gap:8px;}
.table-scroll {width:100%;overflow:auto;}
table {border-collapse:collapse;width:100%;font-size:13px;}
th,td {text-align:left;padding:12px 13px;border-bottom:1px solid var(--shell-line);white-space:nowrap;color:var(--shell-text);}
th {background:var(--shell-inset);color:var(--shell-muted);font-weight:600;}
.price,.detail-link {color:var(--shell-accent);font-weight:650;text-decoration:none;}
.empty {padding:32px;text-align:center;color:var(--shell-muted);}
.sample-note {margin:6px 0 0;font-size:10px;color:var(--shell-muted);}
.alert {padding:15px 20px;color:#c16069;margin-bottom:18px;}
.state-panel {text-align:center;padding:40px;color:var(--shell-text);}
.dashboard .insight-card,.dashboard .bi-panel,.dashboard .stat {box-shadow:none!important;}
@media(max-width:1100px){.filter-expanded{flex-wrap:wrap;overflow:visible;min-height:156px;top:0;bottom:auto}.filter-expanded-controls {order:3;flex:1 0 100%}.filter-expanded-actions{margin-left:auto}.filter-expanded-controls select {flex-basis:120px;}.kpi-deck {grid-template-columns:repeat(4,minmax(0,1fr));}}
@media(max-width:700px){.kpi-deck{grid-template-columns:repeat(2,minmax(0,1fr))}.filter-expanded{min-height:200px}.filter-expanded-actions{gap:4px}.preview-head{flex-direction:column;align-items:flex-start}.dashboard .stat{height:100px!important;min-height:100px!important;}}
@media(prefers-reduced-motion:reduce){.filter-unfold-enter-active,.filter-unfold-leave-active,.preview-slide-enter-active,.preview-slide-leave-active {transition:none!important;}}
/* Tight, one-line metric/value layout: content stays visible within cards. */
.dashboard .stat { height:108px!important;min-height:108px!important;padding:13px 16px!important;justify-content:space-between!important; }
.dashboard .stat-top { min-height:26px; }
.dashboard .stat-inline { display:flex;align-items:baseline;gap:9px;min-width:0;flex-wrap:nowrap; }
.dashboard .stat-inline strong { flex:0 0 auto;margin:0!important;font-size:clamp(22px,2.05vw,33px)!important;line-height:1.15!important; }
.dashboard .stat-inline small { flex:1 1 auto;min-width:0;margin:0!important;white-space:normal!important;overflow:visible!important;text-overflow:clip!important;line-height:1.25!important;font-size:11px!important; }
.dashboard .filter-summary { display:-webkit-box!important;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden!important; }
.dashboard .dashboard-console { margin-bottom:11px!important; }
.dashboard .analysis-stage { padding-bottom:0!important;margin-bottom:0!important; }
@media(max-width:900px){.dashboard .stat-inline{flex-wrap:wrap;gap:2px}.dashboard .stat{height:116px!important;min-height:116px!important}}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* Flat KPI deck with centered typography and a genuine slide-in filter sheet. */
.dashboard .kpi-deck {overflow:hidden;border-radius:15px;}
.dashboard .stat {height:112px!important;min-height:112px!important;padding:12px 10px!important;align-items:center;justify-content:center!important;text-align:center!important;gap:2px;}
.dashboard .stat-top {width:100%;justify-content:center!important;position:relative;min-height:25px!important;font-size:14px!important;font-weight:650;}
.dashboard .stat-glyph {position:absolute;right:2px;top:-3px;width:23px!important;height:23px!important;font-size:13px!important;opacity:.75;}
.dashboard .stat-inline {display:flex!important;align-items:baseline!important;justify-content:center!important;gap:8px!important;max-width:100%;min-width:0;flex-wrap:wrap!important;text-align:center;}
.dashboard .stat-inline strong {font-size:clamp(21px,2.1vw,33px)!important;line-height:1.2!important;white-space:normal;overflow-wrap:anywhere;max-width:100%;}
.dashboard .stat-inline small {flex:0 1 auto!important;min-width:0!important;text-align:center;font-size:11px!important;white-space:normal!important;}
.dashboard .filter-main strong {font-weight:700!important;font-size:clamp(24px,2.3vw,34px)!important;}
.dashboard .filter-main.has-selection strong {font-size:clamp(12px,1.1vw,16px)!important;line-height:1.3!important;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;word-break:break-word;}
.dashboard .filter-expanded {overflow:hidden!important;min-height:112px!important;height:112px!important;inset:0!important;}
.filter-unfold-enter-active,.filter-unfold-leave-active {transition:transform .42s cubic-bezier(.22,.8,.22,1)!important;}
.filter-unfold-enter,.filter-unfold-leave-to {transform:translateX(-101%)!important;opacity:1!important;}
@media(max-width:1100px){.dashboard .filter-expanded{height:auto!important;min-height:150px!important;}}
@media(max-width:700px){.dashboard .kpi-deck{overflow:visible}.dashboard .stat{min-height:104px!important;height:104px!important}.dashboard .filter-expanded{min-height:205px!important;}}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
.dashboard .filter-main.has-selection strong{-webkit-line-clamp:unset!important;display:block!important;max-height:73px!important;overflow:hidden!important;line-height:1.18!important;font-size:clamp(11px,.88vw,14px)!important;overflow-wrap:anywhere!important;}
.dashboard .filter-main.many-selection strong{font-size:clamp(10px,.76vw,12px)!important;line-height:1.15!important;}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* Fixed-height KPI deck in both states. No expansion-induced height changes. */
.dashboard .kpi-deck,
.dashboard .kpi-deck.filters-open {
  height: 148px !important;
  min-height: 148px !important;
  overflow: hidden !important;
  align-items: stretch !important;
}
.dashboard .stat,
.dashboard .kpi-deck.filters-open .stat {
  height: 148px !important;
  min-height: 148px !important;
}
/* Filter overlay slides over the four cards without changing the layout. */
.dashboard .filter-expanded {
  position: absolute !important;
  inset: 0 !important;
  width: 100% !important;
  height: 148px !important;
  min-height: 148px !important;
  box-sizing: border-box;
  overflow: hidden !important;
  padding: 14px 16px !important;
  display: grid !important;
  grid-template-columns: minmax(126px, 160px) minmax(0, 1fr) auto;
  grid-template-rows: 1fr;
  gap: 12px;
  align-items: center;
  border-radius: 15px !important;
}
.dashboard .filter-expanded-title {
  min-width: 0;
  display: flex !important;
  flex-direction: column !important;
  align-items: flex-start !important;
  justify-content: center !important;
  gap: 5px !important;
  white-space: normal !important;
}
.dashboard .filter-expanded-title b {
  font-size: 21px !important;
  line-height: 1.25 !important;
  color: var(--shell-text);
}
.dashboard .filter-expanded-title span {
  font-size: 11px !important;
  color: var(--shell-muted);
  white-space: normal !important;
}
.dashboard .filter-expanded-title .filter-close {
  align-self: flex-start;
  margin-top: 3px;
  padding: 0;
  border: 0;
  min-height: 20px;
  font-size: 12px !important;
  color: var(--shell-muted);
  background: transparent;
}
.dashboard .filter-expanded-controls {
  grid-column: 2;
  grid-row: 1;
  box-sizing: border-box;
  display: grid !important;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  grid-template-rows: 38px 38px;
  gap: 9px 7px !important;
  align-content: center;
  overflow: hidden !important;
  width: 100% !important;
  min-width: 0 !important;
  padding: 0 !important;
  scrollbar-width: none;
}
.dashboard .filter-expanded-controls select {
  box-sizing: border-box;
  width: 100% !important;
  min-width: 0 !important;
  min-height: 38px !important;
  height: 38px !important;
  max-width: none !important;
  flex: none !important;
  padding: 5px 7px !important;
  font-size: 11px !important;
  text-overflow: ellipsis;
}
/* Three actions retain their original location: at the right edge. */
.dashboard .filter-expanded-actions {
  grid-column: 3;
  grid-row: 1;
  align-self: center;
  display: flex !important;
  flex: none !important;
  flex-wrap: nowrap !important;
  justify-content: flex-end !important;
  align-items: center !important;
  gap: 5px !important;
  margin: 0 !important;
  white-space: nowrap;
}
.dashboard .filter-expanded-actions .bi-button {
  min-height: 36px !important;
  padding: 7px 8px !important;
  font-size: 11px !important;
  white-space: nowrap !important;
}
/* Tighter grid on narrow desktops, still exactly two filter rows. */
@media(max-width: 1250px) {
  .dashboard .filter-expanded {
    padding: 12px !important;
    grid-template-columns: 116px minmax(0, 1fr) auto;
    gap: 8px;
  }
  .dashboard .filter-expanded-controls { gap: 7px 5px !important; }
  .dashboard .filter-expanded-controls select { font-size: 10px !important; padding: 4px 5px !important; }
  .dashboard .filter-expanded-actions { gap: 3px !important; }
  .dashboard .filter-expanded-actions .bi-button { padding: 7px 6px !important; font-size: 10px !important; }
  .dashboard .filter-expanded-title b { font-size: 19px !important; }
}
/* A single extra row at tablet sizes prevents clipping without a scroll strip. */
@media(max-width: 900px) {
  .dashboard .kpi-deck, .dashboard .kpi-deck.filters-open,
  .dashboard .stat, .dashboard .kpi-deck.filters-open .stat {
    height: 190px !important; min-height: 190px !important;
  }
  .dashboard .filter-expanded {
    height: 190px !important; min-height: 190px !important;
    grid-template-columns: 125px minmax(0, 1fr);
    grid-template-rows: 1fr auto;
  }
  .dashboard .filter-expanded-controls {grid-column: 2;grid-row: 1;}
  .dashboard .filter-expanded-actions {grid-column: 2;grid-row: 2;justify-self: end;}
}
@media(max-width: 620px) {
  .dashboard .kpi-deck, .dashboard .kpi-deck.filters-open,
  .dashboard .stat, .dashboard .kpi-deck.filters-open .stat {
    height: 248px !important; min-height: 248px !important;
  }
  .dashboard .kpi-deck {grid-template-columns: repeat(2, minmax(0, 1fr));}
  .dashboard .filter-expanded {
    height: 248px !important; min-height: 248px !important;
    grid-template-columns: 1fr; grid-template-rows: auto 1fr auto;
    gap: 6px;
  }
  .dashboard .filter-expanded-title {grid-column: 1;grid-row: 1;flex-direction: row !important;align-items: center !important;justify-content: space-between !important;}
  .dashboard .filter-expanded-title b {font-size: 16px !important;}
  .dashboard .filter-expanded-title span {font-size: 10px !important;}
  .dashboard .filter-expanded-controls {grid-column: 1;grid-row: 2;grid-template-columns:repeat(3,minmax(0,1fr));grid-template-rows:repeat(3,34px);gap:5px!important;}
  .dashboard .filter-expanded-controls select {height:34px!important;min-height:34px!important;}
  .dashboard .filter-expanded-actions {grid-column:1;grid-row:3;justify-self:end;}
}
</style>


<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* KPI card typography: use the full height, with the pictogram at top-left. */
.dashboard .kpi-deck .stat {
  box-sizing: border-box;
  position: relative;
  display: flex !important;
  flex-direction: column !important;
  justify-content: center !important;
  align-items: stretch !important;
  gap: 6px !important;
  padding: 17px 16px 13px !important;
  text-align: center !important;
}
.dashboard .kpi-deck .stat-top {
  display: flex !important;
  position: relative !important;
  justify-content: center !important;
  align-items: center !important;
  width: 100% !important;
  min-height: 28px !important;
  flex: 0 0 auto;
  font-size: clamp(15px, 1.06vw, 18px) !important;
  font-weight: 700 !important;
  line-height: 1.2 !important;
  padding: 0 28px;
  box-sizing: border-box;
}
.dashboard .kpi-deck .stat-top > span:first-child {
  display: block;
  white-space: nowrap;
  text-align: center;
}
.dashboard .kpi-deck .stat-glyph {
  position: absolute !important;
  top: -11px !important;
  left: -7px !important;
  right: auto !important;
  display: grid !important;
  place-items: center !important;
  width: 32px !important;
  height: 32px !important;
  font-size: 19px !important;
  line-height: 1 !important;
  border-radius: 9px !important;
  opacity: .92 !important;
}
.dashboard .kpi-deck .stat-inline {
  flex: 0 1 auto;
  display: flex !important;
  flex-wrap: wrap !important;
  align-items: baseline !important;
  justify-content: center !important;
  align-content: center !important;
  gap: 4px 9px !important;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  text-align: center !important;
}
.dashboard .kpi-deck .stat-inline strong {
  flex: 0 1 auto !important;
  font-size: clamp(31px, 2.75vw, 47px) !important;
  font-weight: 750 !important;
  line-height: 1.05 !important;
  white-space: nowrap !important;
  overflow-wrap: normal !important;
  letter-spacing: -.045em;
  margin: 0 !important;
}
.dashboard .kpi-deck .stat-inline small {
  flex: 0 0 auto !important;
  font-size: 12px !important;
  line-height: 1.25 !important;
  white-space: nowrap !important;
  overflow: visible !important;
  margin: 0 !important;
}

/* The filter card is primarily text, not a big numeric KPI.
   Permit its complete selected summary to occupy the previously empty space. */
.dashboard .kpi-deck .filter-trigger {
  gap: 3px !important;
  padding-top: 11px !important;
  padding-bottom: 9px !important;
}
.dashboard .kpi-deck .filter-trigger .stat-top {
  min-height: 25px !important;
}
.dashboard .kpi-deck .filter-main {
  flex: 1 1 auto !important;
  min-height: 0 !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  padding: 1px 2px !important;
}
.dashboard .kpi-deck .filter-main strong {
  display: block !important;
  width: 100%;
  max-width: 100% !important;
  max-height: none !important;
  margin: 0 !important;
  text-align: center !important;
  font-size: clamp(29px, 2.25vw, 38px) !important;
  line-height: 1.16 !important;
  white-space: normal !important;
  overflow-wrap: anywhere !important;
}
.dashboard .kpi-deck .filter-main.has-selection strong,
.dashboard .kpi-deck .filter-main.many-selection strong {
  display: block !important;
  -webkit-line-clamp: unset !important;
  max-height: none !important;
  overflow: visible !important;
  font-size: clamp(13px, .99vw, 17px) !important;
  line-height: 1.3 !important;
  letter-spacing: 0 !important;
  font-weight: 650 !important;
  white-space: normal !important;
  overflow-wrap: anywhere !important;
}

/* Constrain only typography at smaller desktop sizes, not card layout or data. */
@media (max-width: 1350px) {
  .dashboard .kpi-deck .stat { padding-left: 11px !important; padding-right: 11px !important; }
  .dashboard .kpi-deck .stat-top { font-size: 15px !important; }
  .dashboard .kpi-deck .stat-inline strong { font-size: clamp(27px, 3vw, 38px) !important; }
  .dashboard .kpi-deck .filter-main.has-selection strong,
  .dashboard .kpi-deck .filter-main.many-selection strong {
    font-size: clamp(12px, 1.07vw, 14px) !important;
    line-height: 1.25 !important;
  }
}
@media (max-width: 700px) {
  .dashboard .kpi-deck .stat-top { font-size: 13px !important; padding: 0 20px; }
  .dashboard .kpi-deck .stat-glyph { width: 27px !important; height: 27px !important; font-size: 16px !important; left: -5px !important; }
  .dashboard .kpi-deck .stat-inline strong { font-size: clamp(22px, 5vw, 34px) !important; }
  .dashboard .kpi-deck .filter-main.has-selection strong,
  .dashboard .kpi-deck .filter-main.many-selection strong { font-size: 11px !important; line-height: 1.22 !important; }
}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* Stable, content-specific KPI composition. Do not let numeric formatting affect filter chips. */
.dashboard .kpi-deck .stat {
  overflow: hidden;
  justify-content: flex-start !important;
  gap: 6px !important;
}
.dashboard .kpi-deck .stat-top {
  flex-shrink: 0;
  margin-top: 9px;
}
.dashboard .kpi-deck .stat-inline.metric-stack {
  flex: 1 1 0 !important;
  min-height: 0;
  display: flex !important;
  flex-direction: column !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  justify-content: center !important;
  gap: 5px !important;
  text-align: center;
}
.dashboard .kpi-deck .stat-inline.metric-stack strong {
  width: 100%;
  font-size: clamp(29px, 2.7vw, 47px) !important;
  line-height: 1.04 !important;
  white-space: nowrap !important;
  margin: 0 !important;
  letter-spacing: -.035em;
}
.dashboard .kpi-deck .stat-inline.metric-stack small {
  flex: 0 0 auto !important;
  display: block;
  width: 100%;
  font-size: 12px !important;
  line-height: 1.3 !important;
  margin: 0 !important;
  text-align: center;
  white-space: nowrap !important;
  overflow: visible !important;
}
.dashboard .kpi-deck .filter-trigger {
  gap: 4px !important;
  padding: 10px 12px !important;
}
.dashboard .kpi-deck .filter-trigger .stat-top { margin-top: 6px; }
.dashboard .kpi-deck .filter-trigger .stat-inline.filter-main {
  display: flex !important;
  flex: 1 1 0 !important;
  min-height: 0;
  width: 100%;
  align-items: center !important;
  justify-content: center !important;
  overflow: hidden !important;
  padding: 0 !important;
}
.dashboard .kpi-deck .filter-main:not(.has-selection) strong {
  font-size: clamp(31px, 2.75vw, 46px) !important;
}
.dashboard .kpi-deck .filter-selection-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 5px 5px;
  width: 100%;
  max-width: 100%;
  align-items: center;
  justify-items: stretch;
  align-content: center;
  min-height: 0;
}
.dashboard .kpi-deck .filter-selection-item {
  display: block;
  min-width: 0;
  text-align: center;
  color: #fff;
  background: rgba(255,255,255,.12);
  border-radius: 5px;
  padding: 4px 2px;
  line-height: 1.2;
  font-size: clamp(10px, .83vw, 13px);
  font-weight: 600;
  overflow-wrap: anywhere;
  word-break: break-word;
}
@media(max-width: 1250px) {
  .dashboard .kpi-deck .filter-selection-grid {gap: 4px 3px;}
  .dashboard .kpi-deck .filter-selection-item {padding: 4px 1px; font-size: 10px;}
  .dashboard .kpi-deck .stat-inline.metric-stack strong {font-size: clamp(24px, 2.8vw, 39px) !important;}
}
@media(max-width: 700px) {
  .dashboard .kpi-deck .stat-inline.metric-stack strong {font-size: clamp(19px, 4.3vw, 30px) !important;}
  .dashboard .kpi-deck .stat-inline.metric-stack small {font-size: 10px !important;}
  .dashboard .kpi-deck .filter-selection-grid {grid-template-columns: repeat(2, minmax(0, 1fr));gap: 3px;}
  .dashboard .kpi-deck .filter-selection-item {font-size: 9px; padding: 3px 1px;}
}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* Align all four KPI cards to the filter card's original title and icon. */
.dashboard .kpi-deck .stat {
  padding: 10px 12px !important;
}
.dashboard .kpi-deck .stat .stat-top {
  margin-top: 6px;
  min-height: 25px !important;
}
.dashboard .kpi-deck .stat .stat-glyph {
  top: -11px !important;
  left: -7px !important;
  right: auto !important;
}
.dashboard .kpi-deck .stat-inline.metric-stack,
.dashboard .kpi-deck .filter-trigger .filter-main:not(.has-selection) {
  position: absolute;
  top: 50%;
  left: 12px;
  right: 12px;
  width: auto !important;
  transform: translateY(-50%);
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  overflow: visible !important;
  padding: 0 !important;
  gap: 0 !important;
}
.dashboard .kpi-deck .stat-inline.metric-stack small {
  position: absolute;
  top: calc(100% + 5px);
  left: 0;
  right: 0;
}
@media (max-width: 700px) {
  .dashboard .kpi-deck .stat .stat-glyph {
    left: -5px !important;
  }
}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* Filter panel action hierarchy; the close control remains in its title group. */
.dashboard .filter-expanded-actions {
  gap: 8px !important;
  align-items: stretch !important;
}
.dashboard .filter-expanded-actions .bi-button {
  display: inline-flex !important;
  align-items: center;
  justify-content: center;
  border-radius: 9px !important;
  min-height: 38px !important;
  padding: 8px 12px !important;
  font-weight: 650;
  font-size: 12px !important;
  line-height: 1.1;
  box-sizing: border-box;
  transition: background-color .15s ease, border-color .15s ease;
}
.dashboard .filter-expanded-actions .bi-button.primary {
  min-width: 94px;
  box-shadow: 0 3px 9px rgba(121,103,205,.15);
}
@media (min-width: 1101px) {
  .dashboard .filter-expanded-actions {
    display: grid !important;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    width: 202px;
    gap: 7px !important;
    align-content: center;
  }
  .dashboard .filter-expanded-actions .bi-button:first-child {
    grid-column: 1 / -1;
  }
}
@media (max-width: 1100px) {
  .dashboard .filter-expanded-actions {
    flex-wrap: wrap !important;
    justify-content: flex-end !important;
  }
}
@media (prefers-reduced-motion: reduce) {
  .dashboard .filter-expanded-actions .bi-button { transition: none; }
}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
.dashboard .multi-field{position:relative;flex:0 0 112px;min-width:112px;width:112px}
.dashboard .multi-field .bi-field{width:100%;min-width:0;height:36px!important;min-height:36px!important;text-align:left}
.dashboard .multi-trigger{display:flex;justify-content:space-between;align-items:center;gap:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px}
.dashboard .multi-popover{position:absolute;z-index:60;top:calc(100% + 5px);left:0;min-width:210px;max-height:225px;overflow-y:auto;padding:8px;background:var(--shell-panel,#fff);border:1px solid var(--shell-line,#e7e6ef);border-radius:9px;box-shadow:0 12px 30px rgba(29,29,66,.16)}
.dashboard .multi-option{display:flex;align-items:center;gap:7px;padding:6px;border-radius:5px;white-space:nowrap;font-size:11px;cursor:pointer}
.dashboard .multi-option:hover{background:var(--shell-inset,#f4f3fa)}
.dashboard .multi-option input{accent-color:#9d90f2}
.dashboard .multi-option small{opacity:.6}
.dashboard .multi-done{width:100%;border:0;border-radius:6px;background:#9d90f2;color:#fff;padding:6px;cursor:pointer}
.dashboard .filter-expanded,.dashboard .filter-expanded-controls{overflow:visible!important}
@media(max-width:1100px){.dashboard .multi-field{width:100%;min-width:0;flex:1 1 auto}}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* Multi-select lists must not be clipped by the KPI deck's legacy overflow mask. */
.dashboard .kpi-deck.filters-open{overflow:visible!important}
.dashboard .filter-expanded{z-index:90!important}
.dashboard .filter-expanded-controls{overflow:visible!important}
.dashboard .multi-field{z-index:1}
.dashboard .multi-field:has(.multi-popover){z-index:95}
.dashboard .filter-selection-item{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* Multi-select dropdowns are allowed to leave the 148px floating filter panel.
   Raise the whole parent layer above the analysis stage, not merely the menu. */
.dashboard .dashboard-console {
  position: relative !important;
  z-index: 120 !important;
  overflow: visible !important;
}
.dashboard .kpi-deck.filters-open {
  overflow: visible !important;
  isolation: isolate;
}
.dashboard .filter-expanded {
  overflow: visible !important;
  z-index: 130 !important;
}
.dashboard .filter-expanded-controls {
  overflow: visible !important;
}
.dashboard .analysis-stage {
  position: relative;
  z-index: 1;
}
.dashboard .multi-field {
  min-width: 0;
}
.dashboard .multi-field:has(.multi-popover) {
  z-index: 200 !important;
}
.dashboard .multi-popover {
  z-index: 210 !important;
  max-width: min(260px, calc(100vw - 36px));
  box-sizing: border-box;
}
/* Match the downward chevron used by single-select controls. */
.dashboard .multi-trigger {
  appearance: none;
  -webkit-appearance: none;
  padding-right: 12px !important;
}
.dashboard .multi-trigger .filter-select-chevron {
  position: relative;
  display: inline-block;
  width: 7px;
  height: 7px;
  flex: 0 0 7px;
  margin-right: 2px;
  border-right: 1.6px solid currentColor;
  border-bottom: 1.6px solid currentColor;
  transform: translateY(-2px) rotate(45deg);
  opacity: .73;
}
.dashboard .multi-trigger[aria-expanded="true"] .filter-select-chevron {
  transform: translateY(2px) rotate(225deg);
}
</style>

<style scoped>
.filter-notice {display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 12px;padding:10px 14px;border:1px solid var(--shell-line);border-radius:10px;color:var(--shell-text);background:var(--shell-inset);}
.source-line {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;color:var(--shell-text);font-size:13px;}
/* The same vector chevron as a native select, not a text glyph or border corner. */
.dashboard .multi-trigger {
  display: flex !important;
  align-items: center !important;
  justify-content: space-between !important;
  gap: 10px !important;
  padding-right: 12px !important;
  background-image: none !important;
  font-family: inherit;
}
.dashboard .multi-trigger > svg.filter-select-chevron {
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
.dashboard .multi-trigger[aria-expanded="true"] > svg.filter-select-chevron {
  transform: rotate(180deg) !important;
}
@media (prefers-reduced-motion: reduce) {
  .dashboard .multi-trigger > svg.filter-select-chevron { transition: none; }
}
</style>
