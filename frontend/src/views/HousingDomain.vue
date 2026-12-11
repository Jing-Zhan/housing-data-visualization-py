<template>
  <section class="page-shell">
    <div class="two-col"><article class="section-card"><div class="card-heading"><h2>领域列表</h2><div class="card-heading-actions"><span class="chip mint">当前后端：{{current||'未知'}}</span><button class="ui-btn subtle-refresh" @click="load" :disabled="loading">{{loading?'读取中…':'↻ 刷新配置'}}</button></div></div>
      <div class="domain-cards"><button v-for="name in available" :key="name" class="domain-card" :class="{active:selected===name}" @click="selected=name"><span class="domain-glyph">{{name==='house'?'⌂':'✧'}}</span><strong>{{name==='house'?'二手房':name==='medical'?'医疗':name}}</strong><small>{{name===current?'后端正在使用':'可查看配置 · 非实际切换'}}</small></button></div>
      <div class="status-note" v-if="selected&&selected!==current">当前选择仅为界面预览。后端尚未提供经确认的领域切换接口，不会更改服务端配置。</div>
      <div class="status-note warn" v-if="error">{{error}}</div>
      <p class="mini-note">领域配置来源：GET /api/domain/list、GET /api/domain/profile。切换后的标签和数据一致性需要后端服务配合。</p>
    </article><article class="section-card"><div class="card-heading"><h2>当前领域资料</h2><span class="chip gray">只读</span></div>
      <div class="profile-title"><strong>{{profile.title||'当前领域'}}</strong><p>领域标识：{{profile.name||current||'—'}}</p></div>
      <div class="table-wrapper"><table class="data-table"><thead><tr><th>字段名</th><th>业务标签</th></tr></thead><tbody><tr v-for="(row,i) in fields" :key="i"><td>{{row.key}}</td><td>{{row.label}}</td></tr><tr v-if="!fields.length"><td colspan="2">暂无领域字段配置</td></tr></tbody></table></div>
    </article></div>
  </section>
</template>
<script>
import axios from 'axios';
export default {
  name:'HousingDomain',
  data(){return {current:'',selected:'',available:[],profile:{},loading:false,error:''};},
  computed:{fields(){const v=this.profile.fields||this.profile.fieldLabels||{};if(Array.isArray(v))return v.map(item=>({key:item.key||item.name,label:item.label||item.title||'—'}));return Object.keys(v).map(key=>({key,label:typeof v[key]==='object'?(v[key].label||v[key].name||key):String(v[key])}));}},
  mounted(){this.load();},
  methods:{async load(){this.loading=true;this.error='';try{
    const [list,info]=await Promise.all([axios.get('/api/domain/list'),axios.get('/api/domain/profile')]);
    const d=list.data.data||{};this.current=d.current||'';this.selected=this.selected||this.current;this.available=Array.isArray(d.available)?d.available:[];this.profile=info.data.data||{};
  }catch(e){this.error=(e.response&&e.response.data&&e.response.data.message)||'领域配置接口不可用';}finally{this.loading=false;}}}
};
</script>
<style scoped>
.domain-cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.domain-card{border:1px solid #e6e8f0;background:#fafbfe;border-radius:12px;padding:25px 12px;display:flex;flex-direction:column;align-items:center;gap:11px;color:#525e79}.domain-card.active{border-color:#8477e4;background:#f5f2ff}.domain-card strong{font-size:16px}.domain-card small{color:#9ba5bb;font-size:12px}.domain-glyph{color:#7668df;font-size:30px;background:#eae6ff;width:64px;height:64px;display:grid;place-items:center;border-radius:17px}.profile-title{padding:20px;background:#f8f9fc;border-radius:9px;margin-bottom:15px}.profile-title strong{font-size:17px;color:#48526b}.profile-title p{font-size:12px;color:#949fb1}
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
