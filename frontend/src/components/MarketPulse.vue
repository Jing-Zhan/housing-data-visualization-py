<template>
  <section id="market-monthly-trend" class="market-pulse bi-panel" aria-label="市场追踪">
    <header class="market-heading">
      <h2>市场追踪</h2>
      <div class="market-switch" role="group" aria-label="市场追踪数据">
        <button type="button" class="bi-button" :aria-pressed="view==='online'" @click="view='online'">月度趋势</button>
        <button type="button" class="bi-button" :aria-pressed="view==='history'" @click="view='history'">成交价格走势</button>
      </div>
    </header>

    <template v-if="view==='online'">
      <div v-if="activity" class="market-metrics">
        <span>今日首次发现 <strong>{{activity.today}} 套</strong></span>
        <span>样本挂牌单价中位数 <strong>{{money(activity.unitPrice)}} 元/㎡</strong></span>
        <span v-if="newSinceOpen" class="new-count" role="status">本次打开后新增 <strong>{{newSinceOpen}} 套</strong></span>
        <span v-if="activity.startedAt">追踪起点 <strong>{{activity.startedAt.slice(0,10)}}</strong></span>
      </div>
      <p class="market-note">灰紫为历史成交样本，蓝色为全市住宅网签（左轴），橙色为平台首次采集（右轴）。默认看今年，拖动下方滑块查看往年。</p>
      <p v-if="historyError" class="market-note" role="status">{{historyError}} <button type="button" class="bi-button" @click="loadHistory">重试</button></p>
    </template>
    <template v-else>
      <label v-if="history" class="market-select">成交区域
        <select v-model="district"><option v-for="option in districts" :key="option" :value="option">{{option}}</option></select>
      </label>
      <p class="market-note">成交单价中位数 · 两段公开样本分别绘制；仅有网签量的月份留空
        <a v-if="history" :href="history.sourcePage" target="_blank" rel="noopener noreferrer">早期样本</a>
        <a v-if="history" :href="history.recentSource" target="_blank" rel="noopener noreferrer">近年样本</a>
      </p>
    </template>

    <div v-if="series.length" :key="view" ref="chart" class="market-chart" role="img"
      :aria-label="view==='history'?'历史月度成交套数与单价中位数':'历史成交与平台首次采集月度对照'"></div>
    <p v-if="chartError" class="market-note" role="status">{{chartError}}</p>
    <details v-if="series.length" :open="!!chartError" class="history-values">
      <summary>查看月度数据</summary>
      <div class="history-table">
        <table>
          <thead><tr><th scope="col">月份</th><template v-if="view==='online'"><th scope="col">历史样本（套）</th><th scope="col">全市网签（套）</th></template><th v-else scope="col">成交样本（来源）</th><th scope="col">{{view==='history'?'单价中位数（元/㎡）':'平台首次采集（套）'}}</th></tr></thead>
          <tbody><tr v-for="item in series" :key="item.period">
            <th scope="row">{{item.period}}</th><td>{{view==='online'?money(item.count):(item.recentPrice!=null?'近年公开样本':item.unitPrice!=null?'早期链家样本':'—')}}</td><td v-if="view==='online'">{{money(item.registered)}}</td><td>{{money(view==='history'?(item.recentPrice ?? item.unitPrice):item.observed)}}</td>
          </tr></tbody>
        </table>
      </div>
    </details>
    <p v-if="!series.length" class="market-note" role="status">{{historyError || '正在加载月度记录…'}}</p>

    <section v-if="view==='online' && activity && activity.recent.length" class="recent-list">
      <h3>最近首次发现</h3>
      <ul class="market-list">
        <li v-for="item in activity.recent" :key="item.url">
          <div>
            <a v-if="item.url.startsWith('https://bj.lianjia.com/ershoufang/')" :href="item.url" target="_blank" rel="noopener noreferrer">{{item.title}}</a>
            <span v-else>{{item.title}}</span>
            <small>{{item.department || '板块未公开'}} · {{item.area || '—'}} ㎡</small>
          </div>
          <strong>{{money(item.price)}} 万元</strong>
          <time :datetime="item.firstSeen">{{item.firstSeen.replace('T',' ').slice(0,16)}}</time>
        </li>
      </ul>
    </section>
  </section>
</template>

<script>
import * as echarts from 'echarts';
import {alignMonthlyMarketTrend} from '../utils/monthlyMarketTrend';
import {getHistoricalTrend} from '../api/housing';

export default {
  props:{activity:{type:Object,default:null}},
  data(){return {view:'online', district:'全市样本', history:null, historyLoading:false, historyError:'', chartError:'', baselineCount:null};},
  computed:{
    newSinceOpen(){return this.activity && this.baselineCount!==null ? Math.max(0,(this.activity.discoveredCount || 0)-this.baselineCount) : 0;},
    districts(){
      return this.history ? ['全市样本',...Object.keys(this.history.series).filter(name=>name!=='全市样本')] : [];
    },
    series(){
      const legacy=this.history?.series || {};
      const recent=this.history?.recent || [];
      const registrations=this.history?.registrations || [];
      if(this.view==='online' && !this.history) return [];
      if(this.view==='online') return alignMonthlyMarketTrend(
        [...(legacy['全市样本'] || []),...recent],this.activity?.monthly || [],registrations);
      if(!this.history) return [];
      const byMonth=new Map((legacy[this.district] || []).map(item=>[item.period,item.unitPrice]));
      const recentByMonth=new Map(recent.map(item=>[item.period,item.unitPrice]));
      return alignMonthlyMarketTrend(legacy['全市样本'],[],registrations).map(({period})=>({
        period, unitPrice:byMonth.get(period) ?? null,
        recentPrice:this.district==='全市样本'?recentByMonth.get(period) ?? null:null
      }));
    }
  },
  watch:{
    activity:{immediate:true,handler(value){if(value && this.baselineCount===null)this.baselineCount=value.discoveredCount || 0;}},
    series:'queueChart',
    view(){
      this.queueChart();
      if(this.view==='history' && !this.history) this.loadHistory();
    }
  },
  mounted(){
    this.queueChart();
    this.loadHistory();
    window.addEventListener('housing-theme-change',this.queueChart);
  },
  beforeDestroy(){
    window.removeEventListener('housing-theme-change',this.queueChart);
    this.disposeChart();
  },
  methods:{
    money(value){
      return value===null || value===undefined || value==='' ? '—' : Number(value).toLocaleString('zh-CN');
    },
    async loadHistory(){
      if (this.historyLoading) return;
      this.historyLoading=true;
      this.historyError='';
      try { this.history=await getHistoricalTrend(); }
      catch(error){this.historyError=error.message;}
      finally{this.historyLoading=false;}
    },
    queueChart(){this.$nextTick(this.renderChart);},
    disposeChart(){
      this._observer?.disconnect();
      this._observer=null;
      this._chart?.dispose();
      this._chart=null;
      this._surface=null;
      this._zoomReady=false;
    },
    renderChart(){
      if(this._isDestroyed) return;
      const surface=this.$refs.chart;
      if(this._surface!==surface) {
        this.disposeChart();
        this._surface=surface;
        this.chartError='';
        if(surface && typeof ResizeObserver!=='undefined') {
          this._observer=new ResizeObserver(()=>{
            if(this._chart) this._chart.resize();
            else if(!this.chartError) this.renderChart();
          });
          this._observer.observe(surface);
        }
      }
      if(!surface || !surface.clientWidth || !surface.clientHeight) return;
      try {
        if(!this._chart) this._chart=echarts.init(surface,null,{renderer:'svg'});
        this.applyChartOptions();
        this.chartError='';
      } catch(error) {
        this.chartError='图表暂时无法绘制，可查看下方月度数据。';
        console.error('市场追踪图表绘制失败',error);
      }
    },
    applyChartOptions(){
      const historical=this.view==='history';
      const dark=document.documentElement.getAttribute('data-theme')==='dark';
      const ink=dark?'#d4cde8':'#514b67';
      const axisLabel={color:ink};
      const volume='历史成交样本（套）';
      const year = new Date().getFullYear();
      const range = !this._zoomReady && !historical ? {startValue:year+'-01',endValue:year+'-12'} : {};
      this._zoomReady=true;
      const firstCapture='平台首次采集（套）';
      const periods=this.series.map(item=>item.period);
      const zoom=periods.length>16;
      this._chart.setOption({
        animation:!window.matchMedia('(prefers-reduced-motion: reduce)').matches,
        animationDurationUpdate:220,
        legend:{top:4,textStyle:{color:ink}},
        grid:{top:48,bottom:zoom?54:20,left:14,right:14,containLabel:true},
        tooltip:{trigger:'axis',renderMode:'richText'},
        xAxis:{type:'category',data:periods,axisLabel:{...axisLabel,hideOverlap:true}},
        yAxis:[{type:'value',name:historical?'元/㎡':'成交（套）',minInterval:1,axisLabel,nameTextStyle:{color:ink}},
          ...(historical?[]:[{type:'value',name:'采集（套）',minInterval:1,axisLabel,nameTextStyle:{color:ink},splitLine:{show:false}}])],
        dataZoom:zoom?[{type:'slider',bottom:5,height:20,textStyle:{color:ink},...range},{type:'inside',zoomOnMouseWheel:false,...range}]:[],
        series:historical?[
          {type:'line',name:'早期链家样本单价中位数',data:this.series.map(item=>item.unitPrice),showSymbol:false,itemStyle:{color:'#9180db'}},
          {type:'line',name:'近年公开样本单价中位数',data:this.series.map(item=>item.recentPrice),showSymbol:false,itemStyle:{color:'#58b7cc'}}
        ]:[
          {type:'bar',name:volume,data:this.series.map(item=>item.count),barMaxWidth:32,itemStyle:{color:'#8d87a5'}},
          {type:'bar',name:'全市住宅网签（套）',data:this.series.map(item=>item.registered),barMaxWidth:32,itemStyle:{color:'#58b7cc'}},
          {type:'bar',yAxisIndex:1,name:firstCapture,data:this.series.map(item=>item.observed),barMaxWidth:30,itemStyle:{color:'#ffad52'}}
        ]
      },{replaceMerge:'dataZoom'});
    }
  }
};
</script>

<style scoped>
.market-pulse {margin:0 0 16px;padding:18px 20px;}
.market-heading,.market-switch,.market-metrics {display:flex;align-items:center;gap:10px;flex-wrap:wrap;}
.market-heading {justify-content:space-between;}
.market-heading h2 {margin:0;font-size:19px;}
.market-switch button[aria-pressed="true"] {background:#6656bd;color:#fff;border-color:#6656bd;}
.market-note {font-size:13px;color:var(--shell-muted);margin:10px 0;}
.market-note a,.market-list a {color:var(--shell-link,inherit);text-decoration:underline;}
.market-metrics {gap:14px 24px;margin-top:14px;color:var(--shell-muted);font-size:13px;}
.market-metrics strong {color:var(--shell-text);margin-left:4px;}
.market-select {display:inline-flex;gap:8px;align-items:center;margin-top:12px;font-size:13px;}
.market-select select {background:var(--shell-inset);color:var(--shell-text);border:1px solid var(--shell-line);border-radius:6px;padding:6px;}
.market-chart {width:100%;height:275px;min-width:0;}
.history-values {margin-top:8px;font-size:13px;}
.history-table {max-height:210px;overflow:auto;margin-top:8px;}
.history-table th,.history-table td {padding:5px 12px;text-align:left;}
.recent-list h3 {margin:6px 0;font-size:14px;}
.recent-list {min-width:0;}
.new-count {display:inline-block;color:var(--shell-text);font-weight:600;}
.market-list {max-height:238px;overflow:auto;list-style:none;padding:0;margin:8px 0 0;}
.market-list li {display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:12px;align-items:center;padding:9px 0;border-top:1px solid var(--shell-line);}
.market-list small {display:block;color:var(--shell-muted);margin-top:4px;}
.market-list time {font-size:12px;color:var(--shell-muted);}
.market-chart {height:clamp(275px,32vw,420px);}
.history-values summary {cursor:pointer;width:fit-content;color:var(--shell-text);}
.history-table,.market-list {border:1px solid var(--shell-line);border-radius:10px;}
.history-table table {width:100%;min-width:500px;border-collapse:separate;border-spacing:0;}
.history-table thead th {position:sticky;top:0;background:var(--shell-inset);color:var(--shell-text);}
.history-table th,.history-table td {padding:9px 14px;border-bottom:1px solid var(--shell-line);text-align:right;font-variant-numeric:tabular-nums;}
.history-table tr > :first-child {text-align:left;}
.recent-list {margin-top:20px;}
.market-list li {grid-template-columns:minmax(0,1fr) minmax(90px,auto) 140px;padding:10px 14px;}
.market-list {background:var(--shell-inset, #eff1fa);}
.market-list li:nth-child(even) {background:rgba(125,111,190,.08);}
.market-list li:first-child {border-top:0;}
.market-list li > div {overflow-wrap:anywhere;}
.market-list li > strong,.market-list time {text-align:right;white-space:nowrap;}
@media(max-width:620px){.market-list li{grid-template-columns:minmax(0,1fr) auto;}.market-list time{grid-column:1/-1;text-align:left;}}
</style>
