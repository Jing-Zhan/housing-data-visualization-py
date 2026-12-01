<template>
  <section class="dashboard">
    <div class="bi-pagehead">
      <div><h1>二手房市场总览</h1><p>在售房源、区域分布与挂牌价格概况</p></div>
      <span class="bi-pill">{{ loading ? '正在同步房源…' : (complete ? '当前数据已加载' : '样本分析模式') }}</span>
    </div>

    <div class="stats">
      <div v-for="stat in stats" :key="stat.name" class="stat bi-panel">
        <div class="stat-top"><span>{{stat.name}}</span><span class="stat-glyph">{{stat.icon}}</span></div>
        <strong>{{stat.value}}</strong><small>{{stat.note}}</small>
      </div>
    </div>

    <div class="filters bi-panel">
      <div class="filter-heading"><strong>筛选条件</strong><small>选择后同步更新图表与房源预览</small></div>
      <div class="filter-body">
        <label v-for="f in filterDefs" :key="f.key"><span>{{fieldLabel(f)}}</span>
          <select v-model="filters[f.key]" class="bi-field">
            <option value="">全部{{fieldLabel(f)}}</option>
            <option v-for="item in optionsFor(f.key)" :key="item" :value="item">{{item}}</option>
          </select>
        </label>
        <button class="bi-button" @click="resetFilters">重置</button>
        <button class="bi-button primary" @click="openHouses">查看明细</button>
      </div>
      <div class="data-progress">
        <span>{{ error ? '数据加载失败：'+error : `已读取 ${rows.length.toLocaleString('zh-CN')} / ${total.toLocaleString('zh-CN')} 条房源${complete?'':'，图表为已加载样本统计'}` }}</span>
        <button @click="load" :disabled="loading" class="text-btn">刷新数据</button>
      </div>
    </div>

    <div v-if="error" class="alert bi-panel" role="alert">{{error}}。请检查 Flask 是否运行以及 /api 代理配置。</div>

    <div v-if="loading && !filtered.length && !error" class="state-panel bi-panel" role="status">
      <div class="state-mark loading-mark">◌</div>
      <h2>正在读取房源数据</h2>
      <p>正在与 Flask 接口同步，请稍候…</p>
    </div>

    <div v-else-if="!error && !filtered.length" class="state-panel bi-panel" role="status">
      <div class="state-mark">⌕</div>
      <h2>{{ rows.length ? (complete ? '没有符合条件的房源' : '当前已加载样本没有匹配房源') : '暂无房源数据' }}</h2>
      <p>{{ rows.length ? '当前已加载房源中没有匹配此筛选条件的记录。调整筛选条件后，九张图表会自动恢复。' : '接口暂时没有返回可展示的房源，可尝试刷新或检查数据源。' }}</p>
      <div class="state-actions">
        <button class="bi-button primary" type="button" @click="resetFilters">清除筛选条件</button>
        <button class="bi-button" type="button" :disabled="loading" @click="load">刷新数据</button>
      </div>
    </div>

    <template v-if="filtered.length && !error">
      <div class="section-heading">
        <div><h2>市场数据分析</h2><p>九组统计图表 · {{filtered.length.toLocaleString('zh-CN')}} 条当前匹配记录</p></div>
        <span class="section-hint">{{ focusedId ? '聚焦视图 · 点击大图标题可恢复' : '点击任意图表标题放大' }} · {{complete?'完整数据':'样本数据'}}</span>
      </div>
      <div class="chart-scroll" ref="chartScroll">
        <div class="chart-grid" :class="{ 'is-expanded': !!focusedId }" ref="chartGrid">
          <article v-for="(chart, index) in displayCharts" :key="chart.id"
            class="chart-card bi-panel" :class="{ 'is-focus': focusedId === chart.id }"
            :style="chartPlacement(index)" :data-card-id="chart.id">
            <div class="chart-head">
              <button class="chart-title" type="button" :aria-pressed="focusedId === chart.id"
                :aria-label="focusedId === chart.id ? '还原' + chartTitle(chart) : '放大' + chartTitle(chart)"
                :title="focusedId === chart.id ? '点击还原九宫格' : '点击聚焦此图表'"
                @click="toggleChart(chart.id)">
                <span>{{chartTitle(chart)}}</span>
                <span class="focus-icon" aria-hidden="true">{{ focusedId === chart.id ? '↙' : '↗' }}</span>
              </button>
              <span class="chart-unit">{{chart.note}}</span>
            </div>
            <div class="chart-body">
              <div class="chart-canvas" :data-chart-id="chart.id" ref="chartEls"></div>
            </div>
          </article>
        </div>
      </div>

      <article class="preview bi-panel">
        <div class="preview-head"><div><h2>房源预览</h2><p>与当前筛选条件联动，点击“查看全部”进入明细查询</p></div>
          <button class="bi-button" @click="openHouses">查看全部房源</button></div>
        <div class="table-scroll"><table><thead><tr><th>区域</th><th>小区</th><th>户型</th><th>装修</th><th>面积</th><th>挂牌总价</th><th>挂牌日期</th></tr></thead>
          <tbody><tr v-for="(r,i) in filtered.slice(0,6)" :key="i">
            <td>{{r.department||'—'}}</td><td>{{r.docHospital||'—'}}</td><td>{{r.type||'—'}}</td>
            <td>{{r.gender||'—'}}</td><td>{{number(r.height,'㎡')}}</td>
            <td class="price">{{number(r.weight,'万')}}</td><td>{{r.time||'—'}}</td>
          </tr></tbody>
        </table></div>
      </article>
    </template>
  </section>
</template>

<script>
import * as echarts from 'echarts';
import {getChartRows,getOverview,getProfile,houseNumber} from '../api/housing';

const PURPLE='#7668df',MINT='#19bea2';
const COLORS=['#7668df','#19bea2','#f0a548','#4f98df','#e57798','#9b79d6','#63b6bd','#d58f54','#70ad73'];
const numberGroups=(rows,key,fn)=>(rows.reduce((acc,r)=>{
  const k=fn ? fn(houseNumber(r[key]),r) : (r[key]||'未注明');
  if(k!==null){const v=String(k);acc[v]=(acc[v]||0)+1;}return acc;
},{}));
const items=o=>Object.keys(o).map(name=>({name,value:o[name]})).sort((a,b)=>b.value-a.value);
const bins=(n,edges,labels)=>{
  if(n===null)return null;
  for(let i=0;i<edges.length;i++)if(n<edges[i])return labels[i];
  return labels[labels.length-1];
};
function baseAxis(){
  return {
    grid:{left:52,right:15,top:20,bottom:48,containLabel:false},
    tooltip:{trigger:'axis',axisPointer:{type:'shadow'}},
    xAxis:{type:'category',axisLabel:{color:'#8993a8',fontSize:11,interval:0,rotate:18},axisLine:{lineStyle:{color:'#e5e9f2'}},axisTick:{show:false}},
    yAxis:{type:'value',axisLabel:{color:'#8993a8',fontSize:11},axisLine:{show:false},splitLine:{lineStyle:{color:'#eef0f6'}}},
    color:COLORS
  };
}
export default {
  name:'HousingDashboard',
  data(){return {
    rows:[],total:0,complete:false,loading:false,error:'',
    overview:null,profile:null,chartsInstances:{},focusedId:null,activeAnimations:[],
    filters:{department:'',type:'',gender:'',time:''},
    filterDefs:[{key:'department',name:'区域'},{key:'type',name:'户型'},
      {key:'gender',name:'装修'},{key:'time',name:'挂牌日期'}],
    charts:[
      {id:'region',title:'区域房源分布',note:'单位：套'},
      {id:'layout',title:'户型分布',note:'单位：套'},
      {id:'decoration',title:'装修类型占比',note:'单位：套'},
      {id:'age',title:'房龄分布',note:'单位：年'},
      {id:'area',title:'建筑面积分布',note:'单位：㎡'},
      {id:'price',title:'挂牌总价分布',note:'单位：万元'},
      {id:'time',title:'挂牌日期统计',note:'按月汇总'},
      {id:'unitprice',title:'区域平均挂牌总价',note:'单位：万元/套'},
      {id:'words',title:'房源描述高频词',note:'关键词统计'}
    ]
  };},
  computed:{
    displayCharts(){
      if(!this.focusedId)return this.charts;
      const focus=this.charts.find(c=>c.id===this.focusedId);
      return focus ? [focus,...this.charts.filter(c=>c.id!==this.focusedId)] : this.charts;
    },
    filtered(){
      return this.rows.filter(row=>Object.keys(this.filters).every(k=>
        !this.filters[k] || String(row[k]||'')===this.filters[k]));
    },
    stats(){
      const r=this.filtered;
      const prices=r.map(x=>houseNumber(x.weight)).filter(x=>x!==null);
      const areas=r.map(x=>houseNumber(x.height)).filter(x=>x!==null);
      const average=arr=>arr.length?(arr.reduce((a,b)=>a+b,0)/arr.length).toFixed(1):'—';
      const allSelected=Object.values(this.filters).every(v=>!v);
      const k=this.overview&&this.overview.kpi;
      // Use the same source for the displayed count as the charts, and clearly
      // label sample statistics while background loading is in progress.
      return [
        {name:'匹配房源',value:r.length.toLocaleString('zh-CN'),note:this.complete?'当前筛选结果':'已加载样本中的匹配数',icon:'⌂'},
        {name:'挂牌均价',value:average(prices),note:'万元 / 套'+(!this.complete?' · 样本':''),icon:'¥'},
        {name:'平均面积',value:average(areas),note:'平方米 / 套'+(!this.complete?' · 样本':''),icon:'▣'},
        {name:'房源总量',value:(allSelected&&k&&typeof k.total==='number'?k.total:this.total).toLocaleString('zh-CN'),note:'后端返回的数据总量',icon:'▤'}
      ];
    }
  },
  watch:{
    filtered(){
      this.$nextTick(()=>{
        if(!this.filtered.length || this.error) this.disposeCharts();
        else this.renderCharts();
      });
    },
    error(value){
      if(value)this.$nextTick(this.disposeCharts);
    }
  },
  mounted(){
    this.load();
    this.resizeHandler=()=>this.resizeCharts();
    window.addEventListener('resize',this.resizeHandler);
  },
  beforeDestroy(){
    window.removeEventListener('resize',this.resizeHandler);
    this.activeAnimations.forEach(a=>a.cancel());
    this.disposeCharts();
  },
  methods:{
    disposeCharts(){
      Object.keys(this.chartsInstances).forEach(id=>{
        const chart=this.chartsInstances[id];
        if(chart && !chart.isDisposed())chart.dispose();
      });
      this.chartsInstances={};
    },
    chartPlacement(index){
      if(!this.focusedId)return {};
      // 五列 x 四行：主图占左上 4x3，右侧 4 格、底部 5 格，右下角共用。
      if(index===0)return {gridColumn:'1 / span 4',gridRow:'1 / span 3'};
      if(index<=3)return {gridColumn:'5',gridRow:String(index)};
      if(index<=7)return {gridColumn:String(index-3),gridRow:'4'};
      return {gridColumn:'5',gridRow:'4'};
    },
    resizeCharts(){
      Object.keys(this.chartsInstances).forEach(id=>{
        const chart=this.chartsInstances[id];
        if(chart && !chart.isDisposed())chart.resize();
      });
    },
    toggleChart(id){
      const grid=this.$refs.chartGrid;
      if(!grid)return;
      // 记录切换前位置，切换后根据新位置进行 FLIP 动画。
      this.activeAnimations.forEach(a=>a.cancel());
      this.activeAnimations=[];
      const before={};
      grid.querySelectorAll('[data-card-id]').forEach(el=>{
        before[el.dataset.cardId]=el.getBoundingClientRect();
      });
      this.focusedId=this.focusedId===id ? null : id;
      this.$nextTick(()=>{
        const nextGrid=this.$refs.chartGrid;
        if(!nextGrid)return;
        this.resizeCharts();
        const reduce=window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if(reduce || !Element.prototype.animate){this.resizeCharts();return;}
        nextGrid.querySelectorAll('[data-card-id]').forEach(el=>{
          const prev=before[el.dataset.cardId];
          if(!prev)return;
          const now=el.getBoundingClientRect();
          if(!now.width || !now.height)return;
          const dx=prev.left-now.left, dy=prev.top-now.top;
          const sx=prev.width/now.width, sy=prev.height/now.height;
          if(Math.abs(dx)+Math.abs(dy)+Math.abs(sx-1)+Math.abs(sy-1)<.01)return;
          const animation=el.animate([
            {transform:`translate(${dx}px, ${dy}px) scale(${sx}, ${sy})`,opacity:.88},
            {transform:'translate(0, 0) scale(1, 1)',opacity:1}
          ],{duration:680,easing:'cubic-bezier(.22,1,.36,1)'});
          this.activeAnimations.push(animation);
          animation.onfinish=()=>{this.resizeCharts();};
        });
      });
    },
    fieldLabel(def){
      const meta=this.profile && this.profile.fields;
      if(Array.isArray(meta)){
        const f=meta.find(item=>item.key===def.key);
        if(f&&f.label)return f.label;
      }
      return def.name;
    },
    chartTitle(chart){
      const map={region:'ring',layout:'type',decoration:'split',age:'age',words:'word'};
      const names=this.profile && this.profile.charts;
      return (names && map[chart.id] && names[map[chart.id]]) || chart.title;
    },
    optionsFor(k){return [...new Set(this.rows.map(r=>String(r[k]||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'zh-CN'));},
    number(v,unit){const n=houseNumber(v);return n===null?'—':`${n} ${unit}`;},
    resetFilters(){this.filters={department:'',type:'',gender:'',time:''};},
    openHouses(){const query={};Object.keys(this.filters).forEach(k=>{if(this.filters[k])query[k]=this.filters[k];});this.$router.push({path:'/houses',query});},
    async load(){
      this.loading=true;this.error='';this.rows=[];this.total=0;this.complete=false;
      const id=this.requestId=(this.requestId||0)+1;
      getOverview().then(d=>{if(this.requestId===id)this.overview=d;}).catch(()=>{});
      getProfile().then(d=>{if(this.requestId===id)this.profile=d;}).catch(()=>{});
      try{
        const res=await getChartRows((rows,total)=>{
          if(id!==this.requestId)return;
          this.rows=rows;this.total=total;
          this.$nextTick(this.renderCharts);
        },5000);
        if(id===this.requestId){this.rows=res.rows;this.total=res.total;this.complete=res.complete;}
      }catch(e){if(id===this.requestId)this.error=e.message;}
      finally{if(id===this.requestId){this.loading=false;this.$nextTick(this.renderCharts);}}
    },
    getOption(id){
      const r=this.filtered;
      const dist=k=>items(numberGroups(r,k));
      const age=items(numberGroups(r,'age',n=>bins(n,[5,10,20],['0–4年','5–9年','10–19年','20年以上'])));
      const area=items(numberGroups(r,'height',n=>bins(n,[60,90,120,160],['60㎡以下','60–89㎡','90–119㎡','120–159㎡','160㎡以上'])));
      const price=items(numberGroups(r,'weight',n=>bins(n,[200,350,500,800],['200万以下','200–349万','350–499万','500–799万','800万以上'])));
      const time=items(numberGroups(r,'time',(v,row)=>String(row.time||'').slice(0,2)+'月')).sort((a,b)=>a.name.localeCompare(b.name));
      const reg=dist('department');
      const layout=dist('type');
      const dec=dist('gender');
      let data=[];
      if(id==='region')data=reg;
      if(id==='layout')data=layout;
      if(id==='decoration')data=dec;
      if(id==='age')data=age;
      if(id==='area')data=area;
      if(id==='price')data=price;
      if(id==='time')data=time;
      const axis=baseAxis();
      if(id==='decoration'){
        return {color:COLORS,tooltip:{trigger:'item',formatter:'{b}: {c} 套 ({d}%)'},
          legend:{type:'scroll',orient:'horizontal',bottom:0,left:'center',
            itemWidth:10,itemHeight:10,itemGap:12,
            textStyle:{fontSize:11,color:'#43506b'},
            formatter:name=>{const row=dec.find(x=>x.name===name);return name+(row?'  '+row.value+'套':'');}},
          series:[{type:'pie',radius:['40%','65%'],center:['50%','42%'],
            itemStyle:{borderWidth:2,borderColor:'#fff'},
            label:{show:true,position:'inside',formatter:'{d}%',fontSize:11,fontWeight:600,color:'#20283b'},
            labelLine:{show:false},data:dec}]};
      }
      if(id==='unitprice'){
        const obj={};r.forEach(row=>{
          const name=row.department||'未注明',n=houseNumber(row.weight);
          if(n===null)return;
          if(!obj[name])obj[name]={sum:0,count:0};
          obj[name].sum+=n;obj[name].count++;
        });
        data=Object.keys(obj).map(name=>({name,value:Math.round(obj[name].sum/obj[name].count)}))
          .sort((a,b)=>b.value-a.value).slice(0,8);
      }
      if(id==='words'){
        const words=['近地铁','满五唯一','南北通透','精装修','电梯','采光好','学区','低楼层','高楼层','交通便利','近公园','随时看房'];
        data=words.map(name=>({name,value:r.filter(row=>String(row.content||'').includes(name)).length}))
          .filter(item=>item.value>0).sort((a,b)=>b.value-a.value).slice(0,8);
      }
      const horizontal=['region','unitprice','words'].includes(id);
      const kind=id==='time'?'line':'bar';
      const names=data.map(d=>d.name),values=data.map(d=>d.value);
      if(horizontal){
        axis.grid={left:93,right:26,top:14,bottom:24};
        axis.xAxis={type:'value',axisLabel:{color:'#8b94aa',fontSize:11},splitLine:{lineStyle:{color:'#eff0f6'}},axisLine:{show:false}};
        axis.yAxis={type:'category',data:names.slice().reverse(),axisLabel:{color:'#7a859a',fontSize:11},axisLine:{show:false},axisTick:{show:false}};
      }else{
        axis.xAxis.data=names;
      }
      axis.series=[{type:kind,data:horizontal?values.slice().reverse():values,
        smooth:id==='time',symbolSize:7,
        lineStyle:{width:3,color:PURPLE},
        itemStyle:{
          color:params=>COLORS[params.dataIndex % COLORS.length],
          borderRadius:kind==='bar'?[4,4,0,0]:0
        },
        label:{
          show:true,
          position:kind==='line'?'top':(horizontal?'right':'top'),
          color:'#65708b',fontSize:10,
          formatter:params=>id==='unitprice'?`${params.value}万`:String(params.value)
        },
        barMaxWidth:23}];
      return axis;
    },
    renderCharts(){
      const els=this.$refs.chartEls||[];
      (Array.isArray(els)?els:[els]).forEach(el=>{
        if(!el)return;
        const id=el.dataset.chartId;
        if(!id)return;
        let instance=this.chartsInstances[id];
        if(instance && instance.getDom()!==el){instance.dispose();instance=null;}
        if(!instance || instance.isDisposed()){
          instance=echarts.init(el);this.chartsInstances[id]=instance;
        }
        instance.setOption(this.getOption(id),true);
        instance.resize();
      });
    }
  }
};
</script>
<style scoped>
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-bottom:20px}
.stat{padding:21px 23px;min-height:128px}
.stat-top{display:flex;justify-content:space-between;align-items:center;color:#7d879c;font-size:13px}
.stat-glyph{display:grid;place-items:center;background:#f0edff;color:#786cdb;font-size:19px;width:33px;height:33px;border-radius:8px;font-weight:700}
.stat strong{display:block;font-size:29px;color:#30334e;font-variant-numeric:tabular-nums;letter-spacing:-.7px;margin-top:9px}
.stat small{display:block;color:#a1a8b8;font-size:12px;margin-top:5px}
.filters{padding:18px 20px;margin-bottom:24px}
.filter-heading{display:flex;align-items:baseline;gap:16px;margin-bottom:15px}
.filter-heading strong{font-size:15px}.filter-heading small{font-size:12px;color:#a1a9bb}
.filter-body{display:grid;grid-template-columns:repeat(4,minmax(125px,1fr)) auto auto;align-items:end;gap:11px}
.filter-body label{display:flex;flex-direction:column;gap:7px;min-width:0;color:#69738c;font-size:12px}
.filter-body select{width:100%}
.data-progress{display:flex;justify-content:space-between;gap:12px;font-size:12px;color:#8d97aa;margin-top:14px;border-top:1px solid #f0f1f5;padding-top:12px}
.text-btn{border:0;background:none;color:#7367d9;padding:0;white-space:nowrap}
.alert{padding:15px 20px;color:#c16069;margin-bottom:18px}
.section-heading,.preview-head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin:15px 0}
.section-heading h2,.preview-head h2{font-size:20px;margin:0}
.section-heading p,.preview-head p{font-size:12px;color:#9aa4b5;margin:5px 0 0}
.section-hint{font-size:12px;color:#8d96ae}
.chart-scroll{max-width:100%;overflow-x:auto;overflow-y:visible;padding:4px;margin:-4px}
.chart-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;align-items:stretch}
.chart-grid.is-expanded{grid-template-columns:repeat(5,minmax(0,1fr));grid-template-rows:repeat(4,176px);gap:12px}
.chart-card{height:268px;padding:16px 17px 12px;min-width:0;min-height:0;display:flex;flex-direction:column;overflow:hidden;transform-origin:top left;will-change:transform}
.chart-grid.is-expanded .chart-card{height:auto;padding:12px 12px 8px}
.chart-grid.is-expanded .chart-card.is-focus{padding:20px 22px 14px}
.chart-head{display:flex;justify-content:space-between;align-items:center;gap:6px;min-height:30px;flex:0 0 auto}
.chart-title{border:0;background:transparent;padding:4px 2px;min-width:0;text-align:left;display:flex;align-items:center;gap:7px;font-size:14px;font-weight:700;color:#3b4261;cursor:pointer}
.chart-title:hover,.chart-title:focus-visible{color:#7165dc}
.chart-title:focus-visible{outline:2px solid #7165dc;outline-offset:2px;border-radius:4px}
.chart-title>span:first-child{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.focus-icon{color:#998ee4;opacity:0;transition:opacity .2s;flex:0 0 auto}
.chart-title:hover .focus-icon,.chart-title:focus-visible .focus-icon,.is-focus .focus-icon{opacity:1}
.chart-unit{font-size:11px;color:#9ba3b5;white-space:nowrap;flex:0 0 auto}
.chart-grid.is-expanded .chart-unit{display:none}
.chart-grid.is-expanded .is-focus .chart-unit{display:block}
.chart-grid.is-expanded .chart-title{font-size:12px}
.chart-grid.is-expanded .is-focus .chart-title{font-size:18px}
.chart-canvas{height:100%;width:100%;min-height:0;flex:1 1 auto}
@media(min-width:1160px){.chart-grid.is-expanded{grid-template-rows:repeat(4,192px)}}
@media(max-width:1150px){.chart-grid.is-expanded{min-width:980px}}
.preview{padding:21px;margin-top:20px}
.preview-head{margin:0 0 17px}
.table-scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px}
th{background:#f8f9fc;text-align:left;color:#8790a5;font-weight:600}
th,td{padding:12px 13px;border-bottom:1px solid #edf0f6;white-space:nowrap}
tr:nth-child(even) td{background:#fbfcfe}
td{color:#535e78}.price{font-weight:700;color:#6f62d3}.empty{text-align:center;color:#a5acb8;padding:25px}
@media(max-width:1150px){.filter-body{grid-template-columns:repeat(4,minmax(110px,1fr))}.stats{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:690px){.stats{grid-template-columns:1fr}.chart-grid:not(.is-expanded){grid-template-columns:repeat(3,minmax(240px,1fr));min-width:750px}.filter-body{grid-template-columns:repeat(2,minmax(0,1fr))}.section-heading{flex-wrap:wrap}}

.chart-body{display:flex;min-height:0;flex:1 1 auto;width:100%}
.chart-canvas{height:100%;width:100%;min-width:0;min-height:0;flex:1 1 auto}

.state-panel{padding:58px 20px 62px;text-align:center;margin:14px 0 24px;display:flex;flex-direction:column;align-items:center}
.state-mark{width:70px;height:70px;border-radius:20px;background:#f0edff;color:#7668df;font-size:43px;display:grid;place-items:center;margin-bottom:16px}
.loading-mark{font-size:36px;animation:state-spin 1.8s linear infinite}
.state-panel h2{font-size:20px;color:#343d57;margin:0 0 11px}
.state-panel p{font-size:13px;line-height:1.8;color:#8792a8;max-width:520px;margin:0}
.state-actions{display:flex;gap:12px;margin-top:24px}
@keyframes state-spin{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:reduce){.loading-mark{animation:none}}

</style>

