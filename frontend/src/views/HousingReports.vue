<template>
  <section class="page-shell">
    <div class="two-col">
      <article class="section-card">
        <div class="card-heading"><h2>报告配置</h2>
          <span class="chip" :class="ready?'mint':'gray'">{{ready?'接口就绪':'接口不可用'}}</span></div>

        <div class="template-grid">
          <button v-for="t in templates" :key="t.id" type="button" class="template-tile"
            :class="{chosen:templateId===t.id}" @click="selectTemplate(t.id)">
            <span class="template-art">▤</span><strong>{{t.title}}</strong><small>{{t.desc}}</small>
          </button>
        </div>

        <div class="config-grid">
          <label class="field-stack wide"><span>报告标题</span>
            <input v-model.trim="title" maxlength="80" placeholder="例如：北京二手房市场月报"></label>
          <label class="field-stack"><span>区域范围</span>
            <select v-model="filters.department">
              <option value="">全部区域</option>
              <option v-for="region in options" :key="region" :value="region">{{region}}</option>
            </select></label>
          <label class="field-stack"><span>户型</span>
            <select v-model="filters.type">
              <option value="">全部户型</option>
              <option v-for="item in layouts" :key="item" :value="item">{{item}}</option>
            </select></label>
        </div>

        <div class="action-row">
          <button class="ui-btn primary" :disabled="loading" @click="generate">{{loading?'生成中…':'生成报告'}}</button>
          <button class="ui-btn" :disabled="loading" @click="reset">重置条件</button>
        </div>

        <div v-if="error" class="status-note error">{{error}}</div>
        <div v-if="report" class="action-row">
          <a class="ui-btn primary" :href="report.downloadUrl" target="_blank" rel="noopener noreferrer">打开报告（可打印为 PDF）</a>
          <a class="ui-btn" :href="report.downloadUrlDocx">下载 Word</a>
        </div>
        <p v-if="report" class="mini-note">
          报告 ID <code>{{report.id}}</code> · 生成于 {{report.generatedAt}} · 数据本次留在服务端内存，重启后失效。
        </p>
      </article>

      <article class="section-card">
        <div class="card-heading"><h2>报告内容</h2>
          <span class="chip" :class="report?'mint':'gray'">{{report?'已生成':'待生成'}}</span></div>

        <div v-if="!report" class="empty-illustration">
          <span class="empty-icon">▤</span><strong>还没有生成报告</strong>
          <p class="mini-note">这个面板显示的是后端按当前数据算出的真实数字，
            不再放示例文案。选好模板与条件后点"生成报告"。</p>
        </div>

        <template v-else>
          <div class="source-line"><span>数据来源</span><strong>{{report.source.label}}</strong></div>
          <div class="source-line"><span>记录性质</span><strong>{{report.source.recordKind}}</strong></div>
          <div class="source-line"><span>数据源总记录</span><strong>{{num(report.source.recordCount)}} 条</strong></div>
          <div class="source-line"><span>命中筛选</span><strong>{{num(report.matched)}} 套</strong></div>

          <div class="metric-grid">
            <div><p class="kicker">平均总价</p><strong>{{wan(report.metrics.avgPrice)}}</strong></div>
            <div><p class="kicker">总价中位数</p><strong>{{wan(report.metrics.medianPrice)}}</strong></div>
            <div><p class="kicker">平均面积</p><strong>{{report.metrics.avgArea===null?'—':report.metrics.avgArea+' ㎡'}}</strong></div>
            <div><p class="kicker">平均单价</p><strong>{{report.metrics.avgUnitPrice===null?'—':report.metrics.avgUnitPrice+' 万/㎡'}}</strong></div>
          </div>

          <div class="table-wrapper" v-if="report.sections.includes('districts') && report.districts.length">
            <table class="data-table"><thead><tr><th>区域</th><th>套数</th><th>均价（万元）</th></tr></thead>
              <tbody><tr v-for="row in report.districts" :key="row.name">
                <td>{{row.name}}</td><td>{{row.count}}</td><td>{{row.avgWeight}}</td>
              </tr></tbody></table>
          </div>

          <div class="table-wrapper" v-if="report.sections.includes('bands')">
            <table class="data-table"><thead><tr><th>总价档位</th><th>套数</th></tr></thead>
              <tbody><tr v-for="row in report.bands" :key="row.name">
                <td>{{row.name}}</td><td>{{row.count}}</td>
              </tr></tbody></table>
          </div>
        </template>
      </article>
    </div>
  </section>
</template>

<script>
import axios from 'axios';
import {apiError} from '../api/operations';

export default {
  name:'HousingReports',
  data(){
    return {
      templateId:'tpl-month', title:'北京二手房市场月报',
      filters:{department:'', type:''},
      templates:[], options:[], layouts:[],
      ready:false, loading:false, error:'', report:null
    };
  },
  mounted(){ this.load(); },
  methods:{
    num(v){ return v===null||v===undefined ? '—' : Number(v).toLocaleString('zh-CN'); },
    wan(v){ return v===null||v===undefined ? '—' : v+' 万元'; },
    async load(){
      const results=await Promise.allSettled([
        axios.get('/api/reports/templates'),
        axios.get('/api/data/cases',{params:{limit:200}})
      ]);
      if(results[0].status==='fulfilled'){
        this.templates=(results[0].value.data.data||[]);
        this.ready=this.templates.length>0;
      }
      if(results[1].status==='fulfilled'){
        const items=((results[1].value.data.data)||{}).items||[];
        this.options=[...new Set(items.map(row=>row.department).filter(Boolean))].sort();
        this.layouts=[...new Set(items.map(row=>row.type).filter(Boolean))].sort();
      }
      if(results.every(r=>r.status==='rejected')) this.error='报告接口不可用，请确认 Flask 已启动';
    },
    selectTemplate(id){ this.templateId=id; this.report=null; this.error=''; },
    reset(){
      this.templateId='tpl-month'; this.title='北京二手房市场月报';
      this.filters={department:'',type:''}; this.report=null; this.error='';
    },
    async generate(){
      this.loading=true; this.error=''; this.report=null;
      try{
        const response=await axios.post('/api/reports/generate',{
          templateId:this.templateId, title:this.title, filters:this.filters
        },{timeout:30000});
        const body=response.data||{};
        if(body.code!==200) throw new Error(body.message||'生成失败');
        this.report=body.data;
      }catch(e){ this.error=apiError(e); }
      finally{ this.loading=false; }
    }
  }
};
</script>

<style scoped>
.template-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.template-tile{border:1px solid #e6e9f2;border-radius:10px;background:#fafbfe;text-align:left;
  display:flex;flex-direction:column;gap:9px;padding:14px;color:#56617c;font:inherit;cursor:pointer}
.template-tile.chosen{border-color:#786be2;background:#f3f0ff;box-shadow:0 0 0 2px #7668df16}
.template-tile strong{font-size:13px}
.template-tile small{font-size:11px;color:#919db2;line-height:1.5}
.template-art{display:grid;place-items:center;width:32px;height:32px;background:#e9e6ff;color:#7668df;font-size:19px;border-radius:9px}
.config-grid{display:grid;grid-template-columns:1fr 1fr;gap:15px;margin-top:20px}
.config-grid .wide{grid-column:1/-1}
.source-line{display:flex;justify-content:space-between;align-items:center;background:#f8f9fd;
  padding:10px 14px;border-radius:9px;color:#7c88a0;font-size:13px;margin-bottom:8px}
.source-line strong{color:#4b5571;font-size:13px}
.metric-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:14px 0}
.metric-grid > div{background:#f4f2ff;border-radius:9px;padding:12px 14px}
.metric-grid strong{font-size:19px;color:#5a4fbb}
.mini-note code{background:#f2f1fb;border-radius:4px;padding:2px 5px;color:#6556b9}
</style>
