<template>
  <section class="page-shell">
    <div class="dataset-bar">
      <div class="dataset-switch" role="group" aria-label="训练数据">
        <button type="button" class="ui-btn" :aria-pressed="dataset==='online'" @click="setDataset('online')">在线采集</button>
        <button type="button" class="ui-btn" :aria-pressed="dataset==='history'" @click="setDataset('history')">历史成交</button>
      </div>
      <button class="ui-btn subtle-refresh" :disabled="loading" @click="load">{{loading?'读取中…':'↻ 重新计算指标'}}</button>
    </div>

    <div class="three-col summary-row">
      <article class="section-card"><p class="kicker">可训练样本</p><strong class="metric-value">{{num(data.samples)}}</strong></article>
      <article class="section-card"><p class="kicker">数据源记录条数</p><strong class="metric-value">{{num(data.sourceRows)}}</strong></article>
      <article class="section-card"><p class="kicker">评估方式</p><strong class="metric-value">{{data.folds||'—'}} 折</strong></article>
    </div>

    <div v-if="error" class="status-note error">{{error}}</div>
    <p v-if="data.revision" class="consistency">
      指标算在 <span class="chip mint">{{data.datasetLabel}}</span>
      快照 <code>{{data.revision.slice(0,8)}}</code>（{{data.sourceLabel}}）上；
      与「数据管理」页显示的 {{num(data.sourceRows)}} 条记录同源。
    </p>

    <article class="section-card">
      <div class="card-heading"><h2>模型指标对比</h2><span class="chip gray">{{data.models ? data.models.length : 0}} 个模型</span></div>
      <div class="table-wrapper"><table class="data-table">
        <thead><tr><th>模型</th><th>任务</th><th>主要指标</th><th>误差 / 次要指标</th><th>说明</th></tr></thead>
        <tbody>
          <tr v-for="m in data.models" :key="m.id" class="model-row" :class="{chosen:m.id===modelId}" @click="pick(m)">
            <td><strong>{{m.name}}</strong></td>
            <td>{{m.task==='regression'?'回归':'分类'}}</td>
            <td><strong class="score">{{primary(m)}}</strong></td>
            <td>{{secondary(m)}}</td>
            <td class="note">{{m.metrics.status ? m.metrics.message : m.description}}</td>
          </tr>
          <tr v-if="!data.models || !data.models.length"><td colspan="5">暂无模型</td></tr>
        </tbody>
      </table></div>
    </article>

    <article class="section-card detail-row" v-if="selected">
      <div class="card-heading"><h2>{{selected.name}} · 评估详情</h2>
        <span class="chip" :class="selected.task==='regression'?'gray':'mint'">{{selected.task==='regression'?'回归模型':'分类模型'}}</span></div>

      <div v-if="selected.metrics.status" class="status-note warn">{{selected.metrics.message}}</div>

      <template v-else-if="selected.task==='classification'">
        <div class="table-wrapper"><table class="data-table">
          <thead><tr><th>真实 \ 预测</th><th v-for="name in selected.metrics.labels" :key="name">{{name}}</th><th>召回率</th></tr></thead>
          <tbody><tr v-for="(row,i) in selected.metrics.confusionMatrix" :key="i">
            <th>{{selected.metrics.labels[i]}}</th>
            <td v-for="(cell,j) in row" :key="j" :style="{background:cellColor(cell)}">{{cell}}</td>
            <td>{{selected.metrics.perClass[i].recall}}</td>
          </tr></tbody>
        </table></div>
        <div class="table-wrapper per-class"><table class="data-table">
          <thead><tr><th>类别</th><th>精确率</th><th>召回率</th><th>F1</th><th>样本数</th></tr></thead>
          <tbody><tr v-for="row in selected.metrics.perClass" :key="row.label">
            <td>{{row.label}}</td><td>{{row.precision}}</td><td>{{row.recall}}</td><td>{{row.f1}}</td><td>{{row.support}}</td>
          </tr></tbody>
        </table></div>
      </template>

      <template v-else>
        <div class="three-col">
          <div class="metric-tile"><p class="kicker">决定系数 R²</p><strong>{{selected.metrics.r2}}</strong></div>
          <div class="metric-tile"><p class="kicker">平均绝对误差 MAE</p><strong>{{selected.metrics.mae}} <small>{{selected.unit}}</small></strong></div>
          <div class="metric-tile"><p class="kicker">均方根误差 RMSE</p><strong>{{selected.metrics.rmse}} <small>{{selected.unit}}</small></strong></div>
        </div>
        <p class="mini-note">R² 越接近 1 越好；MAE 表示平均误差多少万元。样本只有 {{num(data.samples)}} 条，指标波动大，仅用于流程演示。</p>
      </template>

      <p class="mini-note features" v-if="data.features">
        参与建模的字段：<span class="chip gray" v-for="f in data.features" :key="f.key">{{f.label}}</span>
      </p>
    </article>
  </section>
</template>

<script>
import {getModelEvaluation, apiError} from '../api/operations';

export default {
  name:'HousingModelEvaluation',
  data(){ return {dataset:'online', data:{}, modelId:'', loading:false, error:''}; },
  computed:{
    selected(){ return (this.data.models||[]).find(m=>m.id===this.modelId) || (this.data.models||[])[0] || null; }
  },
  mounted(){ this.load(); },
  methods:{
    num(v){ return v===null||v===undefined ? '—' : Number(v).toLocaleString('zh-CN'); },
    primary(m){
      if(m.metrics.status) return '—';
      return m.task==='regression' ? 'R² '+m.metrics.r2 : '准确率 '+(m.metrics.accuracy*100).toFixed(1)+'%';
    },
    secondary(m){
      if(m.metrics.status) return '—';
      return m.task==='regression'
        ? 'MAE '+m.metrics.mae+' · RMSE '+m.metrics.rmse+' '+m.unit
        : '宏平均 F1 '+m.metrics.f1+' · '+(m.metrics.labels||[]).length+' 类';
    },
    pick(m){ this.modelId=m.id; },
    cellColor(cell){
      const flat=((this.selected&&this.selected.metrics.confusionMatrix)||[]).flat();
      const peak=Math.max(1,...flat);
      return 'rgba(118,104,223,'+(0.06+0.5*cell/peak)+')';
    },
    async setDataset(name){ if(this.dataset===name||this.loading) return; this.dataset=name; this.modelId=''; await this.load(); },
    async load(){
      this.loading=true; this.error='';
      try{ this.data=await getModelEvaluation(this.dataset); }
      catch(e){ this.error=apiError(e); }
      finally{ this.loading=false; }
    }
  }
};
</script>

<style scoped>
.dataset-bar{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px}
.dataset-switch{display:flex;gap:8px}
.dataset-switch .ui-btn[aria-pressed="true"]{background:#6656bd;color:#fff;border-color:#6656bd}
.summary-row{margin-bottom:16px}
.consistency{font-size:12.5px;color:#7f8b9f;margin:0 0 16px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.consistency code{background:#f2f1fb;border-radius:4px;padding:2px 5px;color:#6556b9}
.model-row{cursor:pointer}
.model-row.chosen{background:#f6f4ff}
.model-row .score{color:#5f52c0}
.model-row .note{color:#8e98ac;font-size:12px;max-width:320px}
.detail-row{margin-top:16px}
.per-class{margin-top:14px}
.metric-tile{background:#f8f8fd;border-radius:10px;padding:14px 16px}
.metric-tile strong{font-size:25px;color:#4d5573}
.metric-tile strong small{font-size:12px;color:#98a2b5;font-weight:500}
.features{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-top:16px}
</style>
