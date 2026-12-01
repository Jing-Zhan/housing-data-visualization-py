<template>
  <section class="page-shell">
    <div class="bi-pagehead"><div><div class="eyebrow">SPATIAL ANALYTICS / 区域研究</div><h1>区域地图</h1><p class="page-subtitle">按区县比较房源数量与挂牌均价；地理边界文件接入后可切换为真实着色地图。</p></div><span class="bi-pill">可选加分 · 初版</span></div>
    <div class="section-card"><div class="card-heading"><h2>区域分布与热度</h2><div class="action-row" style="margin:0"><button class="ui-btn" :class="{primary:metric==='count'}" @click="metric='count'">房源数量</button><button class="ui-btn" :class="{primary:metric==='price'}" @click="metric='price'">区域均价</button></div></div>
      <div v-if="error" class="status-note error">{{error}}</div>
      <div class="two-col">
        <div class="map-placeholder"><div class="map-shape"><span>区县 GeoJSON<br>边界待接入</span></div><strong>真实地理地图区域</strong><p>当前仓库快照没有提供对应城市的行政区边界数据。为避免画错区县位置，暂不伪造地理轮廓。</p></div>
        <div class="ranking-panel"><h3>区域指标排行</h3><p class="mini-note">基于接口真实返回的房源记录统计；{{complete?'当前记录已加载完整':'当前为样本统计'}}</p>
          <div v-for="(r,i) in rankings" :key="r.name" class="rank-line"><span class="rank-name">{{i+1}}. {{r.name}}</span><div class="rank-track"><div :style="{width:(r.value/maxValue*100)+'%',background:colors[i%colors.length]}"></div></div><strong>{{metric==='count'?r.value+' 套':r.value.toFixed(1)+' 万'}}</strong></div>
          <div v-if="!rankings.length" class="empty-illustration"><strong>{{loading?'正在读取数据':'暂无数据'}}</strong></div>
        </div>
      </div>
    </div>
    <div class="three-col" style="margin-top:18px"><div class="section-card"><p class="kicker">已统计房源</p><strong class="metric-value">{{rows.length}}</strong></div><div class="section-card"><p class="kicker">覆盖区域</p><strong class="metric-value">{{groups.length}}</strong></div><div class="section-card"><p class="kicker">边界数据状态</p><strong class="metric-value">待接入</strong></div></div>
    <div class="status-note warn">正式区县着色地图需要包含真实行政边界的 GeoJSON，并与后端区域名称匹配；这一版可以演示区域统计，但地图加分项尚未完成。</div>
  </section>
</template>
<script>
import {getChartRows,houseNumber} from '../api/housing';
export default {
  name:'HousingRegions',
  data(){return {rows:[],loading:false,error:'',complete:false,metric:'count',colors:['#7668df','#1dbda5','#f0a548','#518fda','#df799a','#8e7bca']};},
  computed:{
    groups(){const map={};this.rows.forEach(row=>{const name=String(row.department||'未注明');if(!map[name])map[name]={name,count:0,sum:0,valid:0};map[name].count++;const p=houseNumber(row.weight);if(p!==null){map[name].sum+=p;map[name].valid++;}});return Object.values(map).map(r=>({...r,price:r.valid?r.sum/r.valid:null}));},
    rankings(){return this.groups.map(r=>({...r,value:this.metric==='count'?r.count:(r.price||0)})).sort((a,b)=>b.value-a.value);},
    maxValue(){return Math.max(1,...this.rankings.map(r=>r.value));}
  },
  mounted(){this.load();},
  methods:{async load(){this.loading=true;try{const d=await getChartRows(null,5000);this.rows=d.rows;this.complete=d.complete;}catch(e){this.error=e.message||'数据读取失败';}finally{this.loading=false;}}}
};
</script>
<style scoped>
.map-placeholder{min-height:410px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;background:radial-gradient(circle at 50% 45%,#e4fcf6,#f5f5ff 70%);border:1px dashed #ccd4e5;border-radius:13px;padding:25px}.map-shape{height:205px;width:230px;display:grid;place-items:center;background:#dedafd;color:#8276dd;clip-path:polygon(20% 1%,75% 5%,98% 36%,79% 78%,49% 100%,8% 79%,1% 38%);font-weight:bold;font-size:14px;line-height:1.7}.map-placeholder strong{margin-top:20px;color:#525e79}.map-placeholder p{color:#9aa5bb;font-size:12px;max-width:360px;line-height:1.8}.ranking-panel{padding:12px 4px}.ranking-panel h3{font-size:16px;color:#45506a}.rank-line{display:grid;grid-template-columns:115px minmax(0,1fr) 90px;gap:12px;align-items:center;margin:22px 0;font-size:12px}.rank-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#6d7892}.rank-track{height:10px;background:#f0f1f7;border-radius:8px;overflow:hidden}.rank-track div{height:100%;border-radius:8px;transition:width .3s}.rank-line strong{text-align:right;color:#47526b}@media(max-width:620px){.rank-line{grid-template-columns:82px minmax(0,1fr) 70px;gap:6px}}
</style>
