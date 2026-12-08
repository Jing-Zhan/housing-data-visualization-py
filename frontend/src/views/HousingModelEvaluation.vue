<template>
  <section class="page-shell">
    <div class="bi-pagehead"><div><div class="eyebrow">MODEL LAB / 模型质量</div><h1>模型评估</h1><p class="page-subtitle">观察文本分类模型训练状态、准确率、F1 和混淆矩阵。</p></div><button class="ui-btn" @click="load" :disabled="loading">{{loading?'读取中…':'刷新指标'}}</button></div>
    <div class="three-col"><article class="section-card" v-for="m in metrics" :key="m.key"><p class="kicker">{{m.label}}</p><strong class="metric-value">{{formatMetric(m.key)}}</strong><p class="mini-note">仅展示后端返回的真实评估指标</p></article></div>
    <div v-if="error" class="status-note error">{{error}}</div>
    <div class="two-col" style="margin-top:18px"><article class="section-card"><div class="card-heading"><h2>模型运行状态</h2><span class="chip" :class="ready?'mint':'gray'">{{ready?'已就绪':'待训练'}}</span></div>
      <div class="status-box"><span class="status-icon">◎</span><h3>{{ready?'模型指标已连接':'模型尚未训练或接入'}}</h3><p>服务状态：{{status}}。训练和指标计算由李艺森负责；该页面只负责实时读取及展示。</p></div>
      <div v-if="labels.length"><p class="mini-note">分类标签</p><span class="chip" v-for="(label,i) in labels" :key="i" style="margin:4px">{{label}}</span></div>
    </article><article class="section-card"><div class="card-heading"><h2>混淆矩阵</h2><span class="chip gray">后端评估数据</span></div>
      <div v-if="matrix.length" class="table-wrapper"><table class="data-table"><thead><tr><th>真实 / 预测</th><th v-for="(row,i) in matrix" :key="i">{{labels[i]||i+1}}</th></tr></thead><tbody><tr v-for="(row,i) in matrix" :key="i"><th>{{labels[i]||i+1}}</th><td v-for="(val,j) in row" :key="j" :style="{background:matrixColor(val)}">{{val}}</td></tr></tbody></table></div>
      <div v-else class="empty-illustration"><span class="empty-icon">▦</span><strong>暂无混淆矩阵</strong><p class="mini-note">模型训练完成并返回矩阵后，此处自动展示；不会绘制示例假结果。</p></div>
    </article></div>
  </section>
</template>
<script>
import axios from 'axios';
export default {
  name:'HousingModelEvaluation',
  data(){return {loading:false,error:'',status:'未知',raw:{},labels:[],matrix:[],metrics:[{key:'accuracy',label:'准确率 Accuracy'},{key:'f1',label:'F1 Score'},{key:'precision',label:'精确率 Precision'}]};},
  computed:{ready(){return ['ready','trained','available','online'].includes(this.status.toLowerCase());},maxCell(){return Math.max(1,...this.matrix.reduce((a,r)=>a.concat(r.map(Number).filter(Number.isFinite)),[]));}},
  mounted(){this.load();},
  methods:{
    async load(){this.loading=true;this.error='';try{
      const r=await axios.get('/api/ai/model',{timeout:15000});const d=r.data.data||{};
      this.status=String(d.status||'未知');this.raw=d.metrics||{};this.labels=Array.isArray(d.labels)?d.labels:[];
      const matrix=this.raw.confusionMatrix||this.raw.confusion_matrix||d.confusionMatrix||[];
      this.matrix=Array.isArray(matrix)&&matrix.every(row=>Array.isArray(row))?matrix:[];
    }catch(e){this.error=(e.response&&e.response.data&&e.response.data.message)||e.message||'模型状态获取失败';}
    finally{this.loading=false;}},
    formatMetric(key){const v=this.raw[key];if(v===undefined||v===null)return '—';const n=Number(v);return Number.isFinite(n)?(n>=0&&n<=1?(n*100).toFixed(1)+'%':n.toFixed(2)):String(v);},
    matrixColor(v){return `rgba(118,104,223,${0.07+0.55*Math.max(0,Number(v)||0)/this.maxCell})`;}
  }
};
</script>
<style scoped>
.status-box{min-height:275px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;gap:10px}.status-icon{font-size:43px;color:#786adf;background:#f0eeff;padding:12px 21px;border-radius:20px}.status-box h3{color:#4f5973;font-size:17px;margin:9px 0 0}.status-box p{color:#949fb1;font-size:13px;max-width:380px;line-height:1.8}
</style>
