<template>
  <section class="market-pulse bi-panel" :class="{'market-online':view==='online'}" aria-label="市场追踪">
    <header class="market-heading">
      <h2>市场追踪</h2>
      <div class="market-switch" role="group" aria-label="市场追踪数据">
        <button type="button" class="bi-button" :aria-pressed="view==='online'" @click="view='online'">新发现挂牌</button>
        <button type="button" class="bi-button" :aria-pressed="view==='history'" @click="view='history'">历史成交走势</button>
      </div>
    </header>

    <template v-if="view==='online'">
      <div v-if="activity" class="market-metrics">
        <span>今日首次发现 <strong>{{activity.today}} 套</strong></span>
        <span>样本挂牌单价中位数 <strong>{{money(activity.unitPrice)}} 元/㎡</strong></span>
        <span v-if="newSinceOpen" class="new-count" role="status">本次打开后新增 <strong>{{newSinceOpen}} 套</strong></span>
        <span v-if="activity.startedAt">追踪起点 <strong>{{activity.startedAt.slice(0,10)}}</strong></span>
      </div>
      <label v-if="activity && activity.monthly.length>1" class="market-select">统计粒度
        <select v-model="period"><option value="daily">按日</option><option value="monthly">按月</option></select>
      </label>
      <p class="market-note">本站从追踪起点开始记录首次发现，首批包含当时已挂牌的房源。</p>
    </template>
    <template v-else>
      <label v-if="history" class="market-select">成交区域
        <select v-model="district"><option v-for="option in districts" :key="option" :value="option">{{option}}</option></select>
      </label>
      <p class="market-note">北京链家历史成交样本 · 按成交月统计 · 单价按成交总价除以面积计算
        <a v-if="history" :href="history.sourcePage" target="_blank" rel="noopener noreferrer">数据来源</a>
      </p>
    </template>

    <div v-if="view==='online' && series.length===1" class="single-period">
      <strong>{{series[0].period}}</strong><span>首次发现 {{series[0].count}} 套。当前只有一个观察时段，持续采集后会显示趋势。</span>
    </div>
    <div v-if="view==='history' ? series.length : series.length>1" :key="view" ref="chart" class="market-chart" role="img"
      :aria-label="view==='history'?'历史月度成交套数与单价中位数':'首次发现挂牌套数'"></div>
    <p v-if="chartError" class="market-note" role="status">{{chartError}}</p>
    <details v-if="view==='history' && series.length" :open="!!chartError" class="history-values">
      <summary>查看月度数据</summary>
      <div class="history-table">
        <table>
          <thead><tr><th scope="col">月份</th><th scope="col">成交样本（套）</th><th scope="col">单价中位数（元/㎡）</th></tr></thead>
          <tbody><tr v-for="item in series" :key="item.period">
            <th scope="row">{{item.period}}</th><td>{{money(item.count)}}</td><td>{{money(item.unitPrice)}}</td>
          </tr></tbody>
        </table>
      </div>
    </details>
    <p v-if="!series.length" class="market-note" role="status">{{view==='history' ? (historyError || '正在加载历史走势…') : '暂无成功采集记录。'}}</p>

    <div v-if="view==='online' && activity && activity.recent.length" class="recent-list">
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
    </div>
  </section>
</template>

<script>
import * as echarts from 'echarts';
import {getHistoricalTrend} from '../api/housing';

export default {
  props:{activity:{type:Object,default:null}},
  data(){return {view:'online', period:'daily', district:'全市样本', history:null, historyError:'', chartError:'', baselineCount:null};},
  computed:{
    newSinceOpen(){return this.activity && this.baselineCount!==null ? Math.max(0,(this.activity.discoveredCount || 0)-this.baselineCount) : 0;},
    districts(){
      return this.history ? ['全市样本',...Object.keys(this.history.series).filter(name=>name!=='全市样本')] : [];
    },
    series(){
      if(this.view==='online') return this.activity?.[this.period] || [];
      if(!this.history) return [];
      const selected=this.history.series[this.district] || [];
      if(this.district==='全市样本') return selected;
      const byMonth=new Map(selected.map(item=>[item.period,item]));
      return this.history.series['全市样本'].map(({period})=>byMonth.get(period) || {period,count:null,unitPrice:null});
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
      this.historyError='';
      try { this.history=await getHistoricalTrend(); }
      catch(error){this.historyError=error.message;}
    },
    queueChart(){this.$nextTick(this.renderChart);},
    disposeChart(){
      this._observer?.disconnect();
      this._observer=null;
      this._chart?.dispose();
      this._chart=null;
      this._surface=null;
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
      const volume=historical?'成交样本（套）':'首次发现（套）';
      const periods=this.series.map(item=>item.period);
      const zoom=periods.length>16;
      this._chart.setOption({
        animation:!window.matchMedia('(prefers-reduced-motion: reduce)').matches,
        animationDurationUpdate:220,
        legend:{top:4,textStyle:{color:ink}},
        grid:{top:48,bottom:zoom?54:20,left:14,right:14,containLabel:true},
        tooltip:{trigger:'axis',renderMode:'richText'},
        xAxis:{type:'category',data:periods,axisLabel:{...axisLabel,hideOverlap:true}},
        yAxis:[{type:'value',name:'套',minInterval:1,axisLabel,nameTextStyle:{color:ink}},
          ...(historical?[{type:'value',name:'元/㎡',axisLabel,nameTextStyle:{color:ink},splitLine:{show:false}}]:[])],
        dataZoom:zoom?[{type:'slider',bottom:5,height:20,textStyle:{color:ink}},{type:'inside',zoomOnMouseWheel:false}]:[],
        series:[
          {type:'bar',name:volume,data:this.series.map(item=>item.count),barMaxWidth:36,itemStyle:{color:'#9180db'}},
          ...(historical?[{type:'line',yAxisIndex:1,name:'成交单价中位数',data:this.series.map(item=>item.unitPrice),showSymbol:false,itemStyle:{color:dark?'#f4b794':'#a94932'}}]:[])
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
.single-period {display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 14px;padding:16px 0;color:var(--shell-muted);font-size:13px;}
.single-period strong {color:var(--shell-text);}
.recent-list h3 {margin:6px 0;font-size:14px;}
.recent-list {min-width:0;}
.new-count {display:inline-block;color:var(--shell-text);font-weight:600;}
.market-list {max-height:238px;overflow:auto;list-style:none;padding:0;margin:8px 0 0;}
.market-list li {display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:12px;align-items:center;padding:9px 0;border-top:1px solid var(--shell-line);}
.market-list small {display:block;color:var(--shell-muted);margin-top:4px;}
.market-list time {font-size:12px;color:var(--shell-muted);}
@media(min-width:1000px){
  .market-online {display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:0 22px;}
  .market-online > :not(.market-chart):not(.recent-list):not(.single-period) {grid-column:1/-1;}
}
@media(max-width:620px){.market-list li{grid-template-columns:minmax(0,1fr) auto;}.market-list time{grid-column:1/-1;}}
</style>
