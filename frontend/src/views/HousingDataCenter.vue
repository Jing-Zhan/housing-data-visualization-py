<template>
  <section class="page-shell">
    <div class="three-col summary-row">
      <div class="section-card"><p class="kicker">查询房源总量</p><strong class="metric-value">{{fmt(summary.total)}}</strong><button class="ui-btn subtle-refresh metric-refresh" :disabled="loading||working" @click="loadAll">{{loading?'读取中…':'↻ 刷新全部状态'}}</button></div>
      <div class="section-card"><p class="kicker">MySQL 房源总量</p><strong class="metric-value">{{dbHealth ? fmt(dbHealth.cases_total) : '—'}}</strong></div>
      <div class="section-card"><p class="kicker">数据库状态</p><strong class="metric-value">{{dbHealth ? (dbHealth.db==='ok'?'正常':dbHealth.db) : '未连接'}}</strong></div>
    </div>
    <div v-if="errors.length" class="status-note warn"><strong>部分数据加载失败：</strong><p v-for="(msg,i) in errors" :key="i">{{msg}}</p></div>
    <div v-if="feedback" class="status-note" :class="feedbackError?'error':''" role="status">{{feedback}}</div>
    <div class="two-col content-row source-layout">
      <article class="section-card source-table-card adapter-card"><div class="card-heading"><h2>采集适配器</h2><span class="chip mint">当前：{{sourceKey||'未知'}}</span></div>
        
        <div class="table-wrapper"><table class="data-table"><thead><tr><th>名称</th><th>标识</th><th>配置状态</th></tr></thead><tbody>
          <tr v-for="s in sources" :key="s.key"><td>{{s.label}}</td><td>{{s.key}}</td><td>{{s.key===sourceKey?'当前适配器':'可配置'}}</td></tr><tr v-if="!sources.length"><td colspan="3">暂无适配器信息</td></tr>
        </tbody></table></div>
        <div class="action-row"><button class="ui-btn" :disabled="working||loading" @click="refreshData">触发采集并入库</button><button class="ui-btn" :disabled="working||loading" @click="exportData">导出 CSV</button></div>
        <p class="mini-note">采集操作将更新数据库并生成新版本，请确认后执行。</p>
      </article>
      <article class="section-card"><div class="card-heading"><h2>文件导入 MySQL</h2></div>
        <label class="field-stack"><span>选择 CSV / Excel</span><input ref="fileInput" type="file" accept=".csv,.xlsx,.xls" @change="fileChanged"></label>
        <div v-if="file" class="selected-file"><span :title="file.name">📄 {{file.name}} <small>({{(file.size/1024).toFixed(1)}} KB)</small></span><button type="button" class="file-remove" aria-label="移除已选文件" @click="removeFile">×</button></div>
        <p class="mini-note">支持单个 CSV / Excel 文件；导入时自动去重并保存版本。</p>
        <div class="action-row"><button class="ui-btn primary" :disabled="!file||working||loading" @click="upload">{{working?'处理中…':'确认导入数据库'}}</button></div>
        <div v-if="importInfo" class="import-stats"><div>解析 <strong>{{fmt(importInfo.parsed)}}</strong></div><div>新增 <strong>{{fmt(importInfo.inserted)}}</strong></div><div>重复 <strong>{{fmt(importInfo.skipped)}}</strong></div><div>异常 <strong>{{fmt(importInfo.invalid)}}</strong></div></div>
      </article>
    </div>
    <div class="two-col content-row source-layout">
      <article class="section-card source-table-card monitor-card"><div class="card-heading"><h2>数据源运行监控</h2></div>
        <div class="table-wrapper"><table class="data-table"><thead><tr><th>数据源</th><th>启用</th><th>最近结果 / 时间</th><th>操作</th></tr></thead><tbody>
          <tr v-for="(s,i) in sourceStatuses" :key="s.code||i"><td><strong>{{s.name||s.label||s.code||'—'}}</strong><br><small>{{s.code||''}}</small></td><td>{{s.enabled===1||s.enabled===true?'启用':'停用'}}</td><td>{{s.status||'—'}}<br><small>{{s.last_run_at||'暂无运行记录'}}</small></td><td><button class="ui-btn" :disabled="working||!s.code" @click="toggleSource(s)">{{s.enabled===1||s.enabled===true?'停用':'启用'}}</button></td></tr>
          <tr v-if="!sourceStatuses.length"><td colspan="4">暂无运行状态记录（导入或采集后可能出现）</td></tr>
        </tbody></table></div>
        <p class="mini-note">启停设置将在后续采集任务中生效。</p>
      </article>
      <article class="section-card"><div class="card-heading"><h2>数据库健康信息</h2><span class="chip" :class="dbHealth?'mint':'gray'">{{dbHealth?'已读取':'不可用'}}</span></div>
        <div class="source-line"><span>页面读取来源</span><strong>{{readSourceLabel}}</strong></div>
        <p class="mini-note">{{readSourceHint}}</p>
        <div class="source-line"><span>MySQL 连通性</span><strong>{{dbHealth?dbHealth.db:'未知'}}</strong></div>
        <div class="source-line"><span>版本数量</span><strong>{{dbHealth?fmt(dbHealth.versions_total):'—'}}</strong></div>
        <div class="source-line"><span>最新版本</span><strong>{{dbHealth&&dbHealth.latest_version ? '#'+dbHealth.latest_version.id : '—'}}</strong></div>
        <div class="source-line"><span>采集适配器</span><strong>{{currentSourceLabel}}</strong></div>
      </article>
    </div>
    <article class="section-card content-row"><div class="card-heading"><h2>系统运行概况</h2></div>
      <div class="three-col"><div><p class="kicker">系统版本</p><strong>{{systemHealth ? (systemHealth.version||'—') : '未知'}}</strong></div><div><p class="kicker">当前数据源</p><strong>{{systemHealth ? (systemHealth.dataSource||'—') : '未知'}}</strong></div><div><p class="kicker">大屏房源总数</p><strong>{{dashboardCases?fmt(dashboardCases.total):'—'}}</strong></div></div>
      
      <div class="table-wrapper" v-if="dashboardCases&&dashboardCases.items&&dashboardCases.items.length"><table class="data-table"><thead><tr><th>区域</th><th>小区</th><th>户型</th><th>挂牌总价（万）</th></tr></thead><tbody><tr v-for="(r,i) in dashboardCases.items" :key="r.id||i"><td>{{r.department||'—'}}</td><td>{{r.docHospital||'—'}}</td><td>{{r.type||'—'}}</td><td>{{r.weight||'—'}}</td></tr></tbody></table></div>
    </article>
    <article class="section-card content-row"><div class="card-heading"><h2>数据版本与快照恢复</h2></div>
      <div class="table-wrapper"><table class="data-table"><thead><tr><th>版本 ID</th><th>创建时间</th><th>操作类型</th><th>说明</th><th>恢复</th></tr></thead><tbody>
        <tr v-for="v in versions" :key="v.id"><td>#{{v.id}}</td><td>{{v.created_at||'—'}}</td><td>{{v.action||'—'}}</td><td>{{v.description||'—'}}</td><td><button class="ui-btn" :disabled="working||loading" @click="restore(v)">恢复到此版本</button></td></tr>
        <tr v-if="!versions.length"><td colspan="5">{{versionsLoaded?'暂无历史版本':'未获取版本记录'}}</td></tr>
      </tbody></table></div>
      <div class="action-row pagination-row"><span class="mini-note">共 {{versionTotal}} 条 · 第 {{versionPage}} 页</span><button class="ui-btn" :disabled="working||versionOffset===0" @click="changePage(-1)">上一页</button><button class="ui-btn" :disabled="working||versionOffset+versionLimit>=versionTotal" @click="changePage(1)">下一页</button></div>
      <p class="mini-note">恢复历史版本将覆盖当前房源数据，请谨慎操作。</p>
    </article>
  </section>
</template>
<script>
import axios from 'axios';
import {getSystemHealth, getDashboardCases, getDatabaseHealth, getSourceStatuses, getVersions, setSourceEnabled, restoreVersion, apiError} from '../api/operations';
const data = response => { const body=response.data||{}; if(body.code!==200)throw new Error(body.message||'接口错误');return body.data||{};};
const STATE_TTL = 60 * 1000;
const cachedFields = ['summary', 'sources', 'sourceKey', 'currentSourceLabel', 'dbHealth',
  'systemHealth', 'dashboardCases', 'sourceStatuses', 'versions', 'versionTotal',
  'versionOffset', 'versionsLoaded', 'errors'];
let cachedState = null;
let checkedAt = 0;
let newestRead = 0;

export default {
  name:'HousingDataCenter',
  data(){return {summary:{total:null,domain:''},sources:[],sourceKey:'',currentSourceLabel:'—',dbHealth:null,systemHealth:null,dashboardCases:null,sourceStatuses:[],versions:[],versionTotal:0,versionOffset:0,versionLimit:10,versionsLoaded:false,errors:[],loading:false,working:false,file:null,importInfo:null,feedback:'',feedbackError:false,...cachedState};},
  computed:{
    versionPage(){return Math.floor(this.versionOffset/this.versionLimit)+1;},
    readSourceValue(){return (this.dbHealth&&this.dbHealth.readSource)||'';},
    readSourceLabel(){return this.readSourceValue==='db'?'数据库（MySQL）':this.readSourceValue==='mock'?'演示适配器缓存':this.readSourceValue||'—';},
    readSourceHint(){
      if(this.readSourceValue==='db')return '页面数字来自 MySQL，与「MySQL 房源总量」一致。';
      if(this.readSourceValue==='mock')return '页面数字来自适配器缓存，不是库内数据；导入成功也不会改变列表条数。';
      return '健康接口暂未返回读取来源，无法判断页面数字取自数据库还是适配器。';
    }
  },
  mounted(){if(!cachedState || Date.now()-checkedAt>=STATE_TTL)this.loadAll();},
  methods:{
    fmt(n){return n===null||n===undefined?'—':Number(n).toLocaleString('zh-CN');},
    notify(msg,error=false){this.feedback=msg;this.feedbackError=error;},
    async loadAll(){
      if(this.loading)return;
      const request = ++newestRead;
      checkedAt=0;
      this.loading=true;
      this.errors=[];

      const jobs=[['数据摘要',()=>axios.get('/api/data/summary').then(data)],['适配器',()=>axios.get('/api/data/sources').then(data)],['MySQL 健康',getDatabaseHealth],['运行状态',getSourceStatuses],['系统健康',getSystemHealth],['大屏简表',()=>getDashboardCases({limit:5})]];
      const results=await Promise.allSettled(jobs.map(x=>x[1]()));
      results.forEach((r,i)=>{if(r.status==='rejected'){this.errors.push(jobs[i][0]+'：'+apiError(r.reason));return;}
        const d=r.value||{};
        if(i===0){this.summary={total:d.total===undefined?null:d.total,domain:d.domain||''};}
        if(i===1){this.sources=Array.isArray(d.available)?d.available:[];this.sourceKey=(d.current&&d.current.key)||'';this.currentSourceLabel=(d.current&&(d.current.label||d.current.name||d.current.key))||'—';}
        if(i===2)this.dbHealth=d;
        if(i===3)this.sourceStatuses=Array.isArray(d.sources)?d.sources:[];
        if(i===4)this.systemHealth=d;
        if(i===5)this.dashboardCases=d;
      });
      await this.loadVersions();
      if(request===newestRead){
        checkedAt=Date.now();
        this.cacheState();
      }
      this.loading=false;
    },
    cacheState(){
      cachedState=Object.fromEntries(cachedFields.map(key=>[key,this[key]]));
    },
    async loadVersions(){try{const d=await getVersions({limit:this.versionLimit,offset:this.versionOffset});this.versions=Array.isArray(d.items)?d.items:[];this.versionTotal=Number(d.total)||0;this.versionsLoaded=true;}catch(e){this.versions=[];this.versionsLoaded=false;this.errors.push('版本列表：'+apiError(e));}},
    async changePage(dir){const n=this.versionOffset+dir*this.versionLimit;if(n<0||n>=this.versionTotal)return;this.versionOffset=n;await this.loadVersions();if(!this.loading)this.cacheState();},
    fileChanged(e){this.file=e.target.files&&e.target.files[0]||null;this.importInfo=null;},
    removeFile(){this.file=null;this.importInfo=null;if(this.$refs.fileInput)this.$refs.fileInput.value='';},
    async confirmAction(message,title='确认操作',danger=false){
      try{await this.$confirm(message,title,{confirmButtonText:danger?'确认执行':'确定',cancelButtonText:'取消',type:danger?'warning':'info',closeOnClickModal:false,distinguishCancelAndClose:true});return true;}
      catch(e){return false;}
    },
    async upload(){if(!this.file)return;if(!await this.confirmAction('确定将 '+this.file.name+' 导入 MySQL 吗？后端会执行去重并生成版本记录。','确认文件导入'))return;
      this.working=true;checkedAt=0;++newestRead;this.importInfo=null;try{const form=new FormData();form.append('file',this.file);const d=await axios.post('/api/data/import',form,{timeout:90000}).then(data);this.importInfo=d;this.versionOffset=0;this.notify(`导入完成：解析 ${d.parsed||0} 条，新增 ${d.inserted||0} 条，重复 ${d.skipped||0} 条，异常 ${d.invalid||0} 条`);await this.loadAll();}catch(e){this.notify('导入失败：'+apiError(e),true);}finally{this.working=false;}},
    async refreshData(){if(!await this.confirmAction('确认执行数据采集并入库？后端将写入 MySQL 并刷新缓存。','确认采集',true))return;
      this.working=true;checkedAt=0;++newestRead;try{const d=await axios.post('/api/data/refresh',{}, {timeout:90000}).then(data);this.notify(`采集完成：抓取 ${d.total||0} 条，新增 ${d.inserted||0}，跳过 ${d.skipped||0}，库内总数 ${d.dbTotal===null||d.dbTotal===undefined?'未知':d.dbTotal}`);this.versionOffset=0;await this.loadAll();}catch(e){this.notify('采集失败：'+apiError(e),true);}finally{this.working=false;}},
    exportData(){window.location.assign('/api/data/export');},
    async toggleSource(s){const enabled=!(s.enabled===1||s.enabled===true);if(!await this.confirmAction(`确定${enabled?'启用':'停用'}数据源 ${s.code}？`,'确认数据源操作',true))return;this.working=true;checkedAt=0;++newestRead;try{await setSourceEnabled(s.code,enabled);this.notify(`数据源 ${s.code} 已${enabled?'启用':'停用'}（不改变运行中的采集适配器配置）`);await this.loadAll();}catch(e){this.notify('状态修改失败：'+apiError(e),true);}finally{this.working=false;}},
    async restore(v){if(!await this.confirmAction(`高风险操作：确定恢复到版本 #${v.id}（${v.created_at||''}）吗？当前房源数据可能被覆盖。请先备份重要数据。`,'确认恢复历史版本',true))return;
      this.working=true;checkedAt=0;++newestRead;try{const d=await restoreVersion(v.id);this.notify(`版本 #${v.id} 恢复成功，恢复记录数：${d.restored===undefined?'未知':d.restored}`);this.versionOffset=0;await this.loadAll();}catch(e){this.notify('版本恢复失败：'+apiError(e),true);}finally{this.working=false;}}
  }
};
</script>
<style scoped>
.selected-file{margin-top:10px;display:flex;align-items:center;justify-content:space-between;gap:12px;border:1px solid #dfd9f8;background:#f5f2ff;color:#5f548c;border-radius:9px;padding:9px 12px;font-size:12px}
.selected-file span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.selected-file small{color:#8d85af}
.file-remove{flex:none;background:transparent;border:0;color:#7e6cbd;font-size:23px;line-height:1;cursor:pointer}

.summary-row{margin-bottom:18px}.content-row{margin-top:18px}.source-line{display:flex;justify-content:space-between;align-items:center;background:#f8f9fd;padding:12px 16px;border-radius:9px;color:#7c88a0;font-size:13px;margin-bottom:10px}.source-line strong{color:#4b5571;font-size:13px}.import-stats{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:17px}.import-stats div{padding:14px 5px;text-align:center;border-radius:9px;background:#f4f2ff;font-size:12px;color:#7c88a0}.import-stats strong{display:block;font-size:20px;color:#7462d4;margin-top:4px}.pagination-row{justify-content:flex-end;align-items:center}.data-table small{color:#9ba4b7}@media(max-width:600px){.import-stats{grid-template-columns:repeat(2,1fr)}}

/* Allocate more of each row to the source tables without changing the shared gap. */
.page-shell .source-layout {
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
}
.page-shell .source-table-card .data-table {
  width: 100%;
  min-width: 0;
  table-layout: fixed;
}
.page-shell .source-table-card .data-table th,
.page-shell .source-table-card .data-table td {
  white-space: normal;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.adapter-card th:nth-child(1) { width: 38%; }
.adapter-card th:nth-child(2) { width: 36%; }
.monitor-card th:nth-child(1) { width: 29%; }
.monitor-card th:nth-child(2) { width: 15%; }
.monitor-card th:nth-child(3) { width: 36%; }
.page-shell .monitor-card .data-table .ui-btn {
  max-width: 100%;
  padding: 8px 12px;
  white-space: normal;
  overflow-wrap: anywhere;
}
@media (max-width: 1000px) {
  .page-shell .source-layout { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 600px) {
  .page-shell .source-table-card .data-table th,
  .page-shell .source-table-card .data-table td { padding: 9px 6px; }
  .page-shell .monitor-card .data-table .ui-btn { padding: 6px 4px; }
}
</style>

<style>

/* Compact action/status row after removing decorative page introductions. */
.page-actions {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
}
.page-actions:empty { display: none; }

</style>
