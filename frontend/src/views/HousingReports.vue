<template>
  <section class="page-shell">
    <div class="bi-pagehead"><div><div class="eyebrow">REPORT STUDIO / 智能报告</div><h1>报告生成</h1><p class="page-subtitle">选择模板和数据范围，生成包含指标、图表与表格的市场报告。</p></div><span class="bi-pill">{{serviceStatus}}</span></div>
    <div class="two-col">
      <article class="section-card"><div class="card-heading"><h2>报告配置</h2><span class="chip gray">前端模板草稿</span></div>
        <div class="template-grid"><button v-for="t in templates" :key="t.id" type="button" class="template-tile" :class="{chosen:templateId===t.id}" @click="templateId=t.id"><span class="template-art">▤</span><strong>{{t.title}}</strong><small>{{t.desc}}</small></button></div>
        <div class="config-grid">
          <label class="field-stack"><span>报告标题</span><input v-model.trim="title" maxlength="80" placeholder="例如：北京二手房市场月报"></label>
          <label class="field-stack"><span>区域范围</span><select v-model="filters.department"><option value="">全部区域</option><option v-for="region in options" :key="region" :value="region">{{region}}</option></select></label>
          <label class="field-stack"><span>导出格式</span><select v-model="format"><option value="pdf">PDF</option><option value="docx" disabled>Word（待接入）</option></select></label>
        </div>
        <div class="action-row"><button class="ui-btn primary" :disabled="loading" @click="generate">{{loading?'生成中…':'请求生成报告'}}</button><button class="ui-btn" @click="reset">重置条件</button></div>
        <p class="mini-note">此按钮会调用 `/api/reports/generate`。接口尚未实现时会显示 501，不会生成虚假 PDF。</p>
        <div class="status-note" v-if="feedback" :class="error?'warn':''">{{feedback}}</div>
        <div v-if="downloadUrl" class="action-row"><a class="ui-btn primary" :href="downloadUrl" target="_blank" rel="noopener noreferrer" download>打开 / 下载生成的报告</a></div>
      </article>
      <article class="section-card"><div class="card-heading"><h2>报告结构预览</h2><span class="chip mint">{{selectedTitle}}</span></div>
        <div class="report-sheet"><div class="sheet-brand">HOUSING INSIGHTS · REPORT</div><h3>{{title||'二手房市场分析报告'}}</h3><div class="sheet-line"></div>
          <div class="outline" v-for="(b,i) in blocks" :key="i"><div class="outline-head"><span class="outline-number">0{{i+1}}</span><strong>{{b.title}}</strong></div><p>{{b.desc}}</p></div>
          <p class="sheet-foot">当前是报告结构占位预览，不包含编造的市场数据。</p>
        </div>
      </article>
    </div>
  </section>
</template>
<script>
import axios from 'axios';
export default {
  name:'HousingReports',
  data(){return {templateId:'tpl-month',title:'城市二手房市场分析报告',format:'pdf',filters:{department:''},options:[],serviceStatus:'查询中',feedback:'',error:false,loading:false,downloadUrl:'',
    templates:[{id:'tpl-month',title:'市场月报',desc:'趋势与价格分布'},{id:'tpl-region',title:'区域分析',desc:'区域供给与均价'},{id:'tpl-summary',title:'市场摘要',desc:'核心指标速览'}],
    blocks:[{title:'市场概览',desc:'指标总量、挂牌总价及平均面积'},{title:'分布图表',desc:'按区域、户型、价格区间分析'},{title:'房源明细',desc:'选定条件下的房源列表摘要'},{title:'分析结论',desc:'由报告生成服务按真实数据填充'}]};},
  computed:{selectedTitle(){const item=this.templates.find(t=>t.id===this.templateId);return item?item.title:'';}},
  mounted(){this.load();},
  methods:{
    async load(){
      const res=await Promise.allSettled([axios.get('/api/reports/health'),axios.get('/api/data/cases',{params:{offset:0,limit:200}})]);
      if(res[0].status==='fulfilled')this.serviceStatus=((res[0].value.data||{}).data||{}).status==='planned'?'报告接口待接入':'接口已响应';else this.serviceStatus='接口不可用';
      if(res[1].status==='fulfilled'){const rows=((res[1].value.data||{}).data||{}).items||[];this.options=[...new Set(rows.map(r=>r.department).filter(Boolean))].sort();}
    },
    reset(){this.filters={department:''};this.title='城市二手房市场分析报告';this.templateId='tpl-month';this.feedback='';this.downloadUrl='';},
    async generate(){
      this.loading=true;this.feedback='';this.error=false;this.downloadUrl='';
      try{
        const r=await axios.post('/api/reports/generate',{templateId:this.templateId,title:this.title,filters:this.filters,format:this.format},{timeout:30000});
        const d=r.data.data||{};
        const url=d.downloadUrl||d.download_url||d.fileUrl||d.url||'';
        // Allow only app-relative or http(s) URLs; never open javascript: / data: URLs from an API.
        if(typeof url==='string' && (/^https?:\/\//i.test(url)||(/^\/(?!\/)/.test(url)))){
          this.downloadUrl=url;this.feedback='报告已生成，点击下方按钮打开或下载。';
        } else this.feedback=url?'接口返回了不支持的下载地址格式，请确认后端契约。':'接口已响应，但没有提供下载地址或文件流。';
      }catch(e){const status=e.response&&e.response.status;this.feedback=status===501?'报告生成后端尚未接入。模板和条件已在前端准备，待付惊安完成接口后即可联调。':((e.response&&e.response.data&&e.response.data.message)||e.message||'报告生成失败');this.error=true;}
      finally{this.loading=false;}
    }
  }
};
</script>
<style scoped>
.template-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.template-tile{border:1px solid #e6e9f2;border-radius:10px;background:#fafbfe;text-align:left;display:flex;flex-direction:column;gap:9px;padding:15px;color:#56617c}.template-tile.chosen{border-color:#786be2;background:#f3f0ff;box-shadow:0 0 0 2px #7668df16}.template-tile strong{font-size:13px}.template-tile small{font-size:11px;color:#919db2}.template-art{display:grid;place-items:center;width:34px;height:34px;background:#e9e6ff;color:#7668df;font-size:20px;border-radius:9px}.config-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:22px}.config-grid label:first-child{grid-column:span 2}.report-sheet{margin:0 auto;max-width:480px;border:1px solid #e9ebf3;box-shadow:0 16px 35px #29375d10;background:#fff;padding:30px;min-height:540px}.sheet-brand{color:#7668df;letter-spacing:2px;font-size:10px;font-weight:750}.report-sheet h3{font-size:23px;color:#353d58;margin:23px 0 14px}.sheet-line{height:5px;background:linear-gradient(to right,#7668df,#27bfa5);border-radius:5px;margin:16px 0 25px}.outline{border-bottom:1px solid #eef0f5;padding:13px 0}.outline-head{display:flex;align-items:center;gap:11px;color:#46506b;font-size:14px}.outline-number{color:#9489e9;font-size:12px}.outline p{font-size:12px;color:#929caf;margin:8px 0 0 27px}.sheet-foot{font-size:11px;color:#a0abbc;line-height:1.6;margin-top:26px}@media(max-width:630px){.template-grid{grid-template-columns:1fr}.config-grid{grid-template-columns:1fr}.config-grid label:first-child{grid-column:auto}}
</style>
