<template>
  <section class="page-shell">
    <div class="bi-pagehead"><div><div class="eyebrow">DATA OPERATIONS / 数据运营</div><h1>数据管理中心</h1><p class="page-subtitle">数据源状态、文件导入预览、版本管理与服务健康状态。</p></div><button class="ui-btn" @click="load">刷新状态</button></div>
    <div class="three-col summary-row">
      <div class="section-card"><p class="kicker">房源总量</p><strong class="metric-value">{{summary.total===null?'—':summary.total.toLocaleString('zh-CN')}}</strong><p class="mini-note">来自 /api/data/summary</p></div>
      <div class="section-card"><p class="kicker">运行领域</p><strong class="metric-value">{{summary.domain||'—'}}</strong><p class="mini-note">按后端当前配置读取</p></div>
      <div class="section-card"><p class="kicker">数据源数量</p><strong class="metric-value">{{sources.length||'—'}}</strong><p class="mini-note">可选适配器类型</p></div>
    </div>
    <div v-if="error" class="status-note error">{{error}}</div>
    <div class="two-col content-row">
      <article class="section-card"><div class="card-heading"><h2>数据源与状态</h2><span class="chip mint">只读监控</span></div>
        <div class="source-line"><span>当前数据源</span><strong>{{currentSourceLabel}}</strong></div>
        <div class="table-wrapper"><table class="data-table"><thead><tr><th>适配器</th><th>标识</th><th>状态</th></tr></thead><tbody>
          <tr v-for="s in sources" :key="s.key"><td>{{s.label}}</td><td>{{s.key}}</td><td><span class="chip" :class="sourceKey===s.key?'mint':'gray'">{{sourceKey===s.key?'当前使用':'可配置'}}</span></td></tr>
          <tr v-if="!sources.length"><td colspan="3">暂无数据源信息</td></tr>
        </tbody></table></div>
        <div class="action-row"><button class="ui-btn" :disabled="working" @click="refreshData">触发重新读取</button><button class="ui-btn" @click="exportData">导出 CSV</button></div>
        <p class="mini-note">刷新操作可能改变后端数据缓存，请在课程演示环境中使用；当前接口不会在前端直接切换数据源。</p>
      </article>
      <article class="section-card"><div class="card-heading"><h2>文件导入预览</h2><span class="chip gray">只预览，不声称入库</span></div>
        <label class="field-stack"><span>CSV / Excel 文件</span><input type="file" accept=".csv,.xlsx,.xls" @change="fileChanged"></label>
        <p class="mini-note">服务端的 `/api/data/import` 返回解析条数和预览数据；是否实际入库以队友后端实现为准。</p>
        <div class="action-row"><button class="ui-btn primary" :disabled="!file||working" @click="upload">上传并解析</button></div>
        <div v-if="importInfo" class="status-note">解析记录：{{importInfo.parsed}} 条。接口提示：{{importMessage}}</div>
        <div class="table-wrapper" v-if="importInfo&&importInfo.preview&&importInfo.preview.length"><table class="data-table"><thead><tr><th>区域</th><th>户型</th><th>面积</th><th>总价</th></tr></thead><tbody><tr v-for="(r,i) in importInfo.preview" :key="i"><td>{{r.department||'—'}}</td><td>{{r.type||'—'}}</td><td>{{r.height||'—'}}</td><td>{{r.weight||'—'}}</td></tr></tbody></table></div>
      </article>
    </div>
    <article class="section-card content-row"><div class="card-heading"><h2>版本快照与恢复</h2><span class="chip gray">接口待联调</span></div>
      <div class="empty-illustration"><span class="empty-icon">▤</span><strong>版本接口尚待确认</strong><p class="mini-note">版本列表、差异对比、恢复确认由魏铃峻霏提供后端契约。这里预留管理区域，不提供无效的恢复按钮。</p></div>
    </article>
    <div v-if="feedback" class="status-note" :class="feedbackError?'error':''">{{feedback}}</div>
  </section>
</template>
<script>
import axios from 'axios';
const message=e=>(e.response&&e.response.data&&e.response.data.message)||e.message||'接口失败';
export default {
  name:'HousingDataCenter',
  data(){return {summary:{total:null,domain:''},sources:[],sourceKey:'',currentSourceLabel:'—',error:'',working:false,file:null,importInfo:null,importMessage:'',feedback:'',feedbackError:false};},
  mounted(){this.load();},
  methods:{
    async load(){
      this.error='';const res=await Promise.allSettled([axios.get('/api/data/summary'),axios.get('/api/data/sources')]);
      if(res[0].status==='fulfilled'){
        const d=res[0].value.data.data||{};this.summary.total=Number.isFinite(Number(d.total))?Number(d.total):null;this.summary.domain=d.domain||'';
      }
      if(res[1].status==='fulfilled'){
        const d=res[1].value.data.data||{};this.sources=Array.isArray(d.available)?d.available:[];
        this.sourceKey=(d.current&&d.current.key)||'';
        this.currentSourceLabel=(d.current&&((d.current.label)||d.current.name||d.current.key))||'当前数据源';
      }
      if(res.some(r=>r.status==='rejected'))this.error='部分数据管理接口不可用，请确认 Flask 服务状态。';
    },
    fileChanged(e){this.file=e.target.files&&e.target.files[0]||null;this.importInfo=null;},
    async upload(){
      if(!this.file)return;this.working=true;this.feedback='';this.importInfo=null;
      try{const form=new FormData();form.append('file',this.file);const r=await axios.post('/api/data/import',form,{timeout:60000});this.importInfo=r.data.data||{};this.importMessage=r.data.message||'已解析';}
      catch(e){this.feedback='导入解析失败：'+message(e);this.feedbackError=true;}
      finally{this.working=false;}
    },
    async refreshData(){
      if(!window.confirm('确定让服务端重新读取数据吗？这可能刷新当前缓存。'))return;
      this.working=true;this.feedback='';
      try{const r=await axios.post('/api/data/refresh',{}, {timeout:30000});this.feedback=`刷新完成：${(r.data.data||{}).total||0} 条`;this.feedbackError=false;await this.load();}
      catch(e){this.feedback='刷新失败：'+message(e);this.feedbackError=true;}
      finally{this.working=false;}
    },
    exportData(){window.location.assign('/api/data/export');}
  }
};
</script>
<style scoped>
.summary-row{margin-bottom:18px}.content-row{margin-top:18px}.source-line{display:flex;justify-content:space-between;align-items:center;background:#f8f9fd;padding:16px;border-radius:9px;color:#7c88a0;font-size:13px;margin-bottom:15px}.source-line strong{color:#4b5571;font-size:14px}
</style>
