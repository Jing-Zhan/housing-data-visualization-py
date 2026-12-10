<template>
  <section class="houses">
    <div class="filter-panel bi-panel">
      <div class="panel-top">
        <div class="filter-heading">
          <h2>筛选房源</h2>
          <span class="bi-pill">数据来自 Flask 房源接口</span>
        </div>
        <div class="filter-actions">
          <button type="button" @click="goFirst" class="bi-button primary">查询房源</button>
          <button type="button" @click="clear" class="bi-button">清空筛选</button>
        </div>
      </div>
      <div class="search-grid">
        <div v-for="f in definitions" :key="f.key" class="house-filter-field">
          <span>{{f.title}}</span>
          <div v-if="isMultiKey(f.key)" class="house-multi">
            <button type="button" class="bi-field house-multi-toggle" :aria-expanded="openMulti===f.key?'true':'false'" @click="openMulti=openMulti===f.key?'':f.key">
              {{ filterLabel(filters,f.key)||f.placeholder }} <svg class="filter-select-chevron" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">
                <path d="m3.5 6 4.5 4 4.5-4" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </button>
            <div v-if="openMulti===f.key" class="house-multi-menu" role="group" :aria-label="f.title">
              <label v-for="v in choices(f.key)" :key="v" class="house-multi-option">
                <input type="checkbox" :checked="selectedValues(filters,f.key).includes(v)"
                  @change="setChoice(f.key,v)"> {{f.key==='year'?v+'年':v}}
              </label>
              <button type="button" @click="openMulti=''" class="house-multi-done">完成</button>
            </div>
          </div>
          <select v-else class="bi-field" :aria-label="f.title" v-model="filters[f.key]"
            :disabled="f.key==='date' && selectedValues(filters,'time').length!==1" @change="onFilterChange(f.key)">
            <option value="">{{ f.key==='date' && selectedValues(filters,'time').length!==1 ? '先选择一个月份' : f.placeholder }}</option>
            <option v-for="v in choices(f.key)" :key="v" :value="v">{{v}}</option>
          </select>
        </div>
      </div>
      <p v-if="hasAdvanced" class="hint">高级条件基于已加载的最多 5000 条房源筛选，数据量较大时不代表全库。<span v-if="sourceTotal>loadedCount">已加载 {{loadedCount}} / {{sourceTotal}} 条。</span></p>
    </div>

    <div class="list-panel bi-panel">
      <div class="list-top">
        <div><h2>在售房源列表</h2><p>共 <strong>{{total.toLocaleString('zh-CN')}}</strong> 条匹配记录</p></div>
        <div class="list-actions"><span>每页</span>
          <select class="bi-field small" v-model.number="pageSize"><option :value="10">10</option><option :value="20">20</option><option :value="50">50</option></select>
          <button class="bi-button" :disabled="loading" @click="load">刷新</button>
        </div>
      </div>
      <div v-if="error" class="message error" role="alert">{{error}}</div>
      <div v-if="loading" class="message">正在查询房源…</div>
      <div class="table-scroll" v-if="!loading && !error">
        <table><thead><tr>
          <th>区域 / 小区</th><th>户型</th><th>装修</th><th>面积</th><th>房龄</th><th>总价</th><th>挂牌日期</th><th>详情</th><th>操作</th>
        </tr></thead>
        <tbody>
          <tr v-for="(r,i) in rows" :key="(r.detailUrl||'row')+i">
            <td><strong>{{r.department||'—'}}</strong><small>{{r.docHospital||'小区未填写'}}</small></td>
            <td>{{r.type||'—'}}</td><td>{{r.gender||'—'}}</td>
            <td>{{num(r.height,'㎡')}}</td><td>{{num(r.age,'年')}}</td>
            <td class="price">{{num(r.weight,'万')}}</td><td>{{r.time||'—'}}</td>
            <td><router-link :to="detailRoute(r,i)" @click.native="remember(r,i)">查看详情</router-link></td>
            <td><button type="button" class="house-compare-action" :class="{chosen:compareAdded(r)}"
              @click="addCompare(r)">{{compareAdded(r)?'已加入':'对比'}}</button></td>
          </tr>
          <tr v-if="!rows.length"><td colspan="9" class="empty">没有符合筛选条件的房源</td></tr>
        </tbody></table>
      </div>
      <div class="pager">
        <span>第 {{page}} / {{pageCount}} 页</span>
        <div class="pager-buttons">
          <button class="bi-button" :disabled="page===1||loading" @click="page--">上一页</button>
          <template v-for="(n,i) in pageNumbers">
            <span v-if="n==='…'" :key="'dots'+i" class="page-dots">…</span>
            <button v-else :key="'page'+n" type="button" class="bi-button page-number"
              :class="{'is-current':page===n}" :aria-current="page===n?'page':null"
              :disabled="loading" @click="page=n">{{n}}</button>
          </template>
          <button class="bi-button" :disabled="page>=pageCount||loading" @click="page++">下一页</button>
        </div>
      </div>
    </div>
    <HouseCompareFloat ref="compareFloat" />
    <div class="footnote">当前使用后端 offset/limit 分页和筛选；模拟数据只用于课程功能演示，不代表真实挂牌市场行情。</div>
  </section>
</template>

<script>
import { getCases, houseNumber } from '../api/housing';
import HouseCompareFloat from '../components/HouseCompareFloat.vue';
import { BLANK_FILTERS, filterDefinitions, cloneFilters, serializeFilters, isMultiKey, selectedValues, toggleSelection, filterLabel, optionsForHousing, normalizedQuery, matchesHousing, serverParams, hasClientFilters } from '../utils/housingFilters';
const MAX_SCAN=5000;
export default {
  name:'HouseCases',
  components:{HouseCompareFloat},
  data(){return {
    rows:[],total:0,page:1,pageSize:10,loading:false,error:'',filterOptions:[],
    filters:cloneFilters(BLANK_FILTERS),openMulti:'',definitions:filterDefinitions,sequence:0,
    sourceTotal:0,loadedCount:0
  };},
  computed:{
    hasAdvanced(){return hasClientFilters(this.filters);},
    pageCount(){return Math.max(1,Math.ceil(this.total/this.pageSize));},
    pageNumbers(){
      const total=this.pageCount,current=this.page;
      if(total<=7)return Array.from({length:total},(_,i)=>i+1);
      const keep=new Set([1,total,current-1,current,current+1].filter(n=>n>=1&&n<=total));
      const values=[...keep].sort((a,b)=>a-b),out=[];
      values.forEach((n,i)=>{if(i&&n-values[i-1]>1){if(n-values[i-1]===2)out.push(n-1);else out.push('…');}out.push(n);});
      return out;
    }
  },
  watch:{
    page(){this.load();},
    pageSize(){this.goFirst();},
    '$route.query':{handler(){this.readQuery();},deep:true}
  },
  created(){this.readQuery();this.getOptions();},
  methods:{
    compareAdded(row){
      const widget=this.$refs.compareFloat;
      return widget?widget.isCompared(row):false;
    },
    addCompare(row){
      if(this.$refs.compareFloat)this.$refs.compareFloat.add(row);
    },
    readQuery(){
      this.filters=normalizedQuery(this.$route.query||{});
      if(this.page!==1)this.page=1;
      else this.load();
    },
    async getOptions(){
      try{const res=await getCases({offset:0,limit:200});this.filterOptions=res.items;}
      catch(e){this.filterOptions=[];}
    },
    isMultiKey,selectedValues,filterLabel,
    setChoice(key,value){this.filters=toggleSelection(this.filters,key,value);},
    choices(key){return optionsForHousing(key,this.filterOptions,this.filters);},
    onFilterChange(key){if(key==='time')this.filters.date='';},
    goFirst(){
      const query=serializeFilters(this.filters);
      const previous=this.$route.query||{};
      const equal=JSON.stringify(query)===JSON.stringify(serializeFilters(normalizedQuery(previous)));
      if(!equal){this.$router.replace({path:'/houses',query}).catch(()=>{});return;}
      if(this.page!==1)this.page=1;else this.load();
    },
    clear(){this.filters=cloneFilters(BLANK_FILTERS);this.goFirst();},
    async load(){
      const id=++this.sequence;this.error='';this.loading=true;
      this.sourceTotal=0;this.loadedCount=0;
      try{
        const params=serverParams(this.filters);
        if(!this.hasAdvanced){
          const res=await getCases({...params,offset:(this.page-1)*this.pageSize,limit:this.pageSize});
          if(id!==this.sequence)return;
          this.rows=res.items;this.total=res.total;this.sourceTotal=res.total;
          this.loadedCount=res.items.length;
          if(this.page>this.pageCount){this.page=this.pageCount;return;}
        }else{
          // The API has no advanced filter parameters. Scan only the server-filtered
          // candidate set, up to MAX_SCAN, and paginate the client-filtered result.
          const candidates=[];let offset=0,totalCandidates=0;
          while(offset<MAX_SCAN){
            const part=await getCases({...params,offset,limit:Math.min(500,MAX_SCAN-offset)});
            if(id!==this.sequence)return;
            totalCandidates=part.total;
            if(!part.items.length)break;
            candidates.push(...part.items);
            offset+=part.items.length;
            if(offset>=totalCandidates)break;
          }
          const filtered=candidates.filter(row=>matchesHousing(row,this.filters));
          this.sourceTotal=totalCandidates;this.loadedCount=candidates.length;
          this.total=filtered.length;
          const pageMax=Math.max(1,Math.ceil(filtered.length/this.pageSize));
          if(this.page>pageMax){this.page=pageMax;return;}
          this.rows=filtered.slice((this.page-1)*this.pageSize,this.page*this.pageSize);
        }
      }catch(e){
        if(id!==this.sequence)return;
        this.rows=[];this.total=0;this.error=e.message||'查询失败';
      }finally{if(id===this.sequence)this.loading=false;}
    },
    num(v,unit){const n=houseNumber(v);return n===null?'—':`${n} ${unit}`;},
    detailKey(r,index){
      return r.id !== null && r.id !== undefined && String(r.id) !== ''
        ? String(r.id) : 'list-row-' + ((this.page-1)*this.pageSize+index);
    },
    detailRoute(r,index){
      const query={from:'houses',record:JSON.stringify(r)};
      Object.assign(query,serializeFilters(this.filters));
      return {name:'HouseDetail',params:{id:this.detailKey(r,index)},query};
    },
    remember(r,index){try{sessionStorage.setItem('housing-detail-'+this.detailKey(r,index),JSON.stringify(r));}catch(e){/* storage unavailable */}}
  }
};
</script>
<style scoped>
.filter-panel,.list-panel{padding:22px 24px;margin-bottom:20px}
.panel-top,.list-top{display:flex;justify-content:space-between;align-items:center;gap:15px;margin-bottom:20px}
h2{font-size:19px;font-weight:700;margin:0}
.link-btn{border:0;color:#7364da;background:none;font-size:13px}
.search-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) auto;gap:12px;align-items:end}
.search-grid .house-filter-field{display:flex;flex-direction:column;gap:8px;color:#7d87a0;font-size:12px;min-width:0}
.search-grid select{width:100%;min-width:0}
.hint{color:#a1a9bb;font-size:12px;margin:14px 0 0}
.list-top{margin-bottom:16px}
.list-top p{color:#9ba4b7;font-size:12px;margin:5px 0 0}.list-top p strong{color:#7165dc}
.list-actions{display:flex;align-items:center;gap:9px;color:#8790a4;font-size:13px}
.small{width:70px}.table-scroll{width:100%;overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px;min-width:835px}
th{text-align:left;color:#929cb0;background:#f8f9fc;font-size:12px;font-weight:600}
td,th{padding:12px 13px;border-bottom:1px solid #edf0f5;height:46px;white-space:nowrap}
td{color:#59637d}td strong{display:block;color:#38415b;font-weight:650}td small{display:block;color:#9ca5b7;font-size:11px;margin-top:4px}
tbody tr:nth-child(even) td{background:#fbfcfe}
td.price{color:#7165dc;font-weight:750;font-variant-numeric:tabular-nums}
td a{color:#7165dc;text-decoration:none}
.pager{padding-top:18px;display:flex;justify-content:space-between;align-items:center;color:#8790a4;font-size:13px}
.pager-buttons{display:flex;align-items:center;gap:7px;flex-wrap:wrap;justify-content:flex-end}
.page-number{min-width:36px;padding:9px 11px}
.page-number.is-current{background:#7165dc;border-color:#7165dc;color:#fff;pointer-events:none}
.page-dots{padding:0 3px;color:#8790a4}
.empty,.message{text-align:center;padding:36px 12px;color:#9ca5b5}
.message.error{color:#c36b78;background:#fff7f8;border-radius:8px}
.footnote{color:#a0a9ba;font-size:12px}
@media(max-width:1100px){.search-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.search-grid button{grid-column:span 2}}
@media(max-width:600px){.list-top{align-items:flex-start;flex-direction:column}.filter-panel,.list-panel{padding:18px}.search-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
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
.search-grid{grid-template-columns:repeat(4,minmax(0,1fr))!important;gap:12px!important;align-items:end!important;}
.search-grid .house-filter-field{min-width:0}.search-grid .bi-button.primary{min-height:39px}
@media(max-width:940px){.search-grid{grid-template-columns:repeat(3,minmax(0,1fr))!important}}
@media(max-width:650px){.search-grid{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
</style>

<style scoped>
/* Housing list filter: concise heading and actions, no oversized grid button. */
.filter-panel .panel-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 20px;
}
.filter-panel .filter-heading {
  display: flex;
  align-items: center;
  gap: 13px;
  min-width: 0;
  flex-wrap: wrap;
}
.filter-panel .filter-heading h2 {
  font-size: 24px;
  line-height: 1.3;
  font-weight: 750;
  white-space: nowrap;
}
.filter-panel .filter-heading .bi-pill {
  margin: 0;
  white-space: nowrap;
  font-size: 12px;
  font-weight: 500;
}
.filter-panel .filter-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex: 0 0 auto;
  gap: 9px;
}
.filter-panel .filter-actions .bi-button {
  width: auto !important;
  min-width: 0 !important;
  min-height: 36px !important;
  padding: 8px 15px !important;
  line-height: 1.25 !important;
  font-size: 13px !important;
  white-space: nowrap;
}
.filter-panel .search-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
}
@media (max-width: 800px) {
  .filter-panel .panel-top { flex-wrap: wrap; }
  .filter-panel .filter-heading h2 { font-size: 21px; }
  .filter-panel .filter-actions { margin-left: 0; }
}
@media (max-width: 650px) {
  .filter-panel .search-grid { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; }
}
</style>

<style scoped>
/* 房源明细：九个筛选项固定为前五后四，两行紧凑排列。 */
.filter-panel .search-grid {
  display: grid !important;
  grid-template-columns: repeat(5, minmax(0, 180px)) !important;
  gap: 12px 14px !important;
  max-width: 956px;
  align-items: start !important;
  justify-content: start !important;
}
.filter-panel .search-grid .house-filter-field {
  min-width: 0;
  gap: 5px !important;
}
.filter-panel .search-grid select {
  width: 100%;
  min-height: 38px;
  padding: 7px 10px;
}
@media (max-width: 1250px) {
  .filter-panel .search-grid {
    grid-template-columns: repeat(5, minmax(0, 1fr)) !important;
    max-width: 100%;
    gap: 10px !important;
  }
}
@media (max-width: 820px) {
  .filter-panel .search-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
  }
}
@media (max-width: 540px) {
  .filter-panel .search-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
  }
}
</style>

<style scoped>
.houses .house-multi{position:relative;min-width:0}
.houses .house-multi-toggle{display:flex;align-items:center;justify-content:space-between;gap:6px;width:100%;white-space:nowrap;text-overflow:ellipsis;overflow:hidden;text-align:left;cursor:pointer}
.houses .house-multi-menu{position:absolute;z-index:40;top:calc(100% + 4px);left:0;min-width:210px;max-height:250px;overflow-y:auto;padding:9px;border:1px solid var(--shell-line,#e4e7f0);background:var(--shell-panel,#fff);border-radius:9px;box-shadow:0 12px 24px #20204725}
.houses .house-multi-option{display:flex;align-items:center;gap:8px;padding:7px 5px;cursor:pointer;white-space:nowrap;font-size:12px}
.houses .house-multi-option input{accent-color:#9d90f2}
.houses .house-multi-done{width:100%;background:#9d90f2;color:#fff;border:0;border-radius:6px;padding:6px;cursor:pointer}
</style>

<style scoped>.houses .house-filter-field{display:flex;flex-direction:column;min-width:0;gap:7px}.houses .house-filter-field>span{font-size:12px;color:var(--shell-muted,#7b8495)}</style>

<style scoped>
.houses .filter-panel {
  position: relative;
  z-index: 80;
  overflow: visible !important;
}
.houses .house-multi { position: relative; }
.houses .house-multi:has(.house-multi-menu) { z-index: 95; }
.houses .house-multi-menu { z-index: 100 !important; max-width: min(260px, calc(100vw - 36px)); box-sizing: border-box; }
.houses .house-multi-toggle { appearance:none; -webkit-appearance:none; padding-right:12px; }
.houses .filter-select-chevron {
  display:inline-block;width:7px;height:7px;flex:0 0 7px;margin-right:2px;
  border-right:1.6px solid currentColor;border-bottom:1.6px solid currentColor;
  transform:translateY(-2px) rotate(45deg);opacity:.73;
}
.houses .house-multi-toggle:has(+ .house-multi-menu) .filter-select-chevron {
  transform:translateY(2px) rotate(225deg);
}
</style>

<style scoped>
/* The same vector chevron as a native select, not a text glyph or border corner. */
.houses .house-multi-toggle {
  display: flex !important;
  align-items: center !important;
  justify-content: space-between !important;
  gap: 10px !important;
  padding-right: 12px !important;
  background-image: none !important;
  font-family: inherit;
}
.houses .house-multi-toggle > svg.filter-select-chevron {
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
.houses .house-multi-toggle[aria-expanded="true"] > svg.filter-select-chevron {
  transform: rotate(180deg) !important;
}
@media (prefers-reduced-motion: reduce) {
  .houses .house-multi-toggle > svg.filter-select-chevron { transition: none; }
}
</style>

<style scoped>
.houses .house-compare-action{
  border:1px solid #b7b0ef;background:#f6f4ff;color:#6b61c9;
  padding:6px 14px;border-radius:8px;cursor:pointer;white-space:nowrap;
  font-weight:650;font-size:12px;transition:background-color .16s ease;
}
.houses .house-compare-action:hover{background:#e9e5ff}
.houses .house-compare-action.chosen{background:#eeedff;color:#5653a6}
.houses .table-scroll th:last-child,.houses .table-scroll td:last-child{text-align:center}
</style>
