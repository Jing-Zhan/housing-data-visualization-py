<template>
  <section class="page-shell">
    <div class="bi-pagehead"><div><div class="eyebrow">SPATIAL ANALYTICS / 区域研究</div><h1>区域统计</h1><p class="page-subtitle">直接使用 Flask 聚合接口统计房源数量和区域均值，不依赖浏览器拉取全部房源。</p></div><button class="ui-btn" :disabled="loading" @click="load">{{loading?'加载中…':'刷新统计'}}</button></div>
    <article class="section-card"><div class="card-heading"><h2>统计维度与筛选</h2><span class="chip mint">/api/data/aggregate</span></div>
      <div class="filter-controls"><label class="field-stack"><span>聚合维度</span><select v-model="dimension" @change="load"><option value="department">区域</option><option value="type">户型</option><option value="time">挂牌月份</option></select></label>
        <label class="field-stack"><span>区域精确匹配</span><input v-model.trim="filters.department" placeholder="例如：朝阳区"></label>
        <label class="field-stack"><span>户型精确匹配</span><input v-model.trim="filters.type" placeholder="例如：2室1厅"></label>
        <label class="field-stack"><span>装修精确匹配</span><input v-model.trim="filters.gender" placeholder="例如：精装"></label>
        <label class="field-stack"><span>挂牌日期前缀</span><input v-model.trim="filters.time" placeholder="例如：03 或 03.15"></label>
        <button class="ui-btn primary" :disabled="loading" @click="load">应用筛选</button><button class="ui-btn" @click="reset">清空</button>
      </div>
    </article>
    <article class="section-card content-row"><div class="card-heading"><h2>{{dimensionName}}分组排行</h2><div class="action-row" style="margin:0"><button class="ui-btn" :class="{primary:metric==='count'}" @click="metric='count'">房源数量</button><button class="ui-btn" :class="{primary:metric==='price'}" @click="metric='price'">平均挂牌总价</button><button class="ui-btn" :class="{primary:metric==='area'}" @click="metric='area'">平均面积</button></div></div>
      <p v-if="error" class="status-note error">{{error}}</p><p class="mini-note">统计值来自后端分组接口；均价字段是挂牌总价均值（万元），不是每平方米单价。月份按 MM 分组，跨年数据不能直接解释为逐年趋势。</p>
      <div class="ranking-panel"><div v-for="(r,i) in rankings" :key="r.name" class="rank-line"><span class="rank-name">{{i+1}}. {{r.name}}</span><div class="rank-track"><div :style="{width:(r.value/maxValue*100)+'%',background:colors[i%colors.length]}"></div></div><strong>{{metric==='count'?r.value+' 套':r.value.toFixed(1)+(metric==='price'?' 万元':' ㎡')}}</strong></div>
        <div v-if="!rankings.length" class="empty-illustration"><strong>{{loading?'正在读取统计数据':'无符合条件的统计结果'}}</strong></div>
      </div>
    </article>
    <div class="three-col content-row"><div class="section-card"><p class="kicker">分组房源总数</p><strong class="metric-value">{{total}}</strong></div><div class="section-card"><p class="kicker">统计分组</p><strong class="metric-value">{{groups.length}}</strong></div><div class="section-card"><p class="kicker">地图边界文件</p><strong class="metric-value">未接入</strong></div></div>
    <div class="status-note warn">目前是准确的后端统计排行，而不是行政区着色地图。真实地图需要与实际城市一致的区县 GeoJSON，不使用虚假的区县形状。</div>
  </section>
</template>
<script>
import {getAggregate,apiError} from '../api/operations';
export default {
  name:'HousingRegions',
  data(){return {groups:[],loading:false,error:'',metric:'count',dimension:'department',filters:{department:'',type:'',gender:'',time:''},colors:['#7668df','#1dbda5','#f0a548','#518fda','#df799a','#8e7bca']};},
  computed:{dimensionName(){return {department:'区域',type:'户型',time:'月份'}[this.dimension];},rankings(){const field={count:'count',price:'avgWeight',area:'avgHeight'}[this.metric];return this.groups.map(r=>({...r,value:Number(r[field])||0})).sort((a,b)=>b.value-a.value);},maxValue(){return Math.max(1,...this.rankings.map(r=>r.value));},total(){return this.groups.reduce((n,r)=>n+(Number(r.count)||0),0);}},
  mounted(){this.load();},
  methods:{reset(){this.filters={department:'',type:'',gender:'',time:''};this.load();},async load(){this.loading=true;this.error='';try{const params={dimension:this.dimension,limit:100};Object.keys(this.filters).forEach(k=>{if(this.filters[k])params[k]=this.filters[k];});const d=await getAggregate(params);this.groups=Array.isArray(d.items)?d.items:[];}catch(e){this.groups=[];this.error=apiError(e);}finally{this.loading=false;}}}
};
</script>
<style scoped>
.content-row{margin-top:18px}.filter-controls{display:flex;flex-wrap:wrap;align-items:end;gap:12px}.filter-controls .field-stack{min-width:135px;flex:1}.ranking-panel{padding:10px 5px}.rank-line{display:grid;grid-template-columns:135px minmax(0,1fr) 115px;gap:12px;align-items:center;margin:18px 0;font-size:13px}.rank-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#6d7892}.rank-track{height:11px;background:#f0f1f7;border-radius:8px;overflow:hidden}.rank-track div{height:100%;border-radius:8px;transition:width .3s}.rank-line strong{text-align:right;color:#47526b}@media(max-width:620px){.rank-line{grid-template-columns:90px minmax(0,1fr) 90px;gap:6px}}
</style>
