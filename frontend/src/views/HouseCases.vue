<template>
  <section class="houses">
    <div class="bi-pagehead">
      <div><h1>房源明细</h1><p>按区域、户型、装修和挂牌日期查找在售房源</p></div>
      <span class="bi-pill">数据来自 Flask 房源接口</span>
    </div>

    <div class="filter-panel bi-panel">
      <div class="panel-top"><h2>筛选房源</h2><button @click="clear" class="link-btn">清除筛选</button></div>
      <div class="search-grid">
        <label v-for="f in definitions" :key="f.key">
          <span>{{f.title}}</span>
          <select class="bi-field" v-model="filters[f.key]">
            <option value="">全部{{f.title}}</option>
            <option v-for="v in choices(f.key)" :key="v" :value="v">{{v}}</option>
          </select>
        </label>
        <button @click="goFirst" class="bi-button primary">查询房源</button>
      </div>
      <p class="hint">筛选直接发送至后端，分页总数来自接口返回值。</p>
    </div>

    <div class="list-panel bi-panel">
      <div class="list-top">
        <div><h2>在售房源列表</h2><p>共 <strong>{{total.toLocaleString('zh-CN')}}</strong> 条匹配记录</p></div>
        <div class="list-actions"><span>每页</span>
          <select class="bi-field small" v-model.number="pageSize"><option :value="10">10</option><option :value="20">20</option><option :value="50">50</option></select>
          <button class="bi-button" :disabled="loading" @click="load">刷新</button>
        </div>
      </div>
      <div v-if="error" class="message error" role="alert">{{error}}</div>
      <div v-if="loading" class="message">正在查询房源…</div>
      <div class="table-scroll" v-if="!loading && !error">
        <table><thead><tr>
          <th>区域 / 小区</th><th>户型</th><th>装修</th><th>面积</th><th>房龄</th><th>总价</th><th>挂牌日期</th><th>详情</th>
        </tr></thead>
        <tbody>
          <tr v-for="(r,i) in rows" :key="(r.detailUrl||'row')+i">
            <td><strong>{{r.department||'—'}}</strong><small>{{r.docHospital||'小区未填写'}}</small></td>
            <td>{{r.type||'—'}}</td><td>{{r.gender||'—'}}</td>
            <td>{{num(r.height,'㎡')}}</td><td>{{num(r.age,'年')}}</td>
            <td class="price">{{num(r.weight,'万')}}</td><td>{{r.time||'—'}}</td>
            <td><a v-if="safeUrl(r.detailUrl)" :href="r.detailUrl" target="_blank" rel="noopener noreferrer">查看</a><span v-else>—</span></td>
          </tr>
          <tr v-if="!rows.length"><td colspan="8" class="empty">没有符合筛选条件的房源</td></tr>
        </tbody></table>
      </div>
      <div class="pager">
        <span>第 {{page}} / {{pageCount}} 页</span>
        <div class="pager-buttons">
          <button class="bi-button" :disabled="page===1||loading" @click="page--">上一页</button>
          <template v-for="(n,i) in pageNumbers">
            <span v-if="n==='…'" :key="'dots'+i" class="page-dots">…</span>
            <button v-else :key="'page'+n" type="button" class="bi-button page-number"
              :class="{'is-current':page===n}" :aria-current="page===n?'page':null"
              :disabled="loading" @click="page=n">{{n}}</button>
          </template>
          <button class="bi-button" :disabled="page>=pageCount||loading" @click="page++">下一页</button>
        </div>
      </div>
    </div>
    <div class="footnote">当前使用后端 offset/limit 分页和筛选；模拟数据只用于课程功能演示，不代表真实挂牌市场行情。</div>
  </section>
</template>

<script>
import {getCases,houseNumber} from '../api/housing';
export default {
  name:'HouseCases',
  data(){return {
    rows:[],total:0,page:1,pageSize:10,loading:false,error:'',
    filterOptions:[],
    filters:{department:'',type:'',gender:'',time:''},
    definitions:[{key:'department',title:'区域'},{key:'type',title:'户型'},{key:'gender',title:'装修'},{key:'time',title:'挂牌日期'}],
    sequence:0
  };},
  computed:{
    pageCount(){return Math.max(1,Math.ceil(this.total/this.pageSize));},
    pageNumbers(){
      const total=this.pageCount,current=this.page;
      if(total<=7)return Array.from({length:total},(_,i)=>i+1);
      const keep=new Set([1,total,current-1,current,current+1].filter(n=>n>=1&&n<=total));
      const values=[...keep].sort((a,b)=>a-b),out=[];
      values.forEach((n,i)=>{
        if(i&&n-values[i-1]>1){if(n-values[i-1]===2)out.push(n-1);else out.push('…');}
        out.push(n);
      });
      return out;
    }
  },
  watch:{
    page(){this.load();},
    pageSize(){this.goFirst();},
    '$route.query':{handler(){this.readQuery();},deep:true}
  },
  created(){
    this.readQuery();
    this.getOptions();
  },
  methods:{
    readQuery(){
      const next={};
      Object.keys(this.filters).forEach(k=>{
        const v=this.$route.query[k];next[k]=typeof v==='string'?v:'';
      });
      this.filters=next;this.page=1;this.load();
    },
    async getOptions(){
      try{const res=await getCases({offset:0,limit:200});this.filterOptions=res.items;}
      catch(e){this.filterOptions=[];}
    },
    choices(key){
      return [...new Set(this.filterOptions.map(r=>String(r[key]||'').trim())
        .concat([this.filters[key]]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'zh-CN'));
    },
    goFirst(){
      if(this.page!==1)this.page=1;
      else this.load();
    },
    clear(){
      this.filters={department:'',type:'',gender:'',time:''};
      this.$router.replace({path:'/houses',query:{}}).catch(()=>{});
      this.goFirst();
    },
    async load(){
      const id=++this.sequence;this.error='';this.loading=true;
      try {
        const params={offset:(this.page-1)*this.pageSize,limit:this.pageSize};
        Object.keys(this.filters).forEach(k=>{if(this.filters[k])params[k]=this.filters[k];});
        const result=await getCases(params);
        if(id!==this.sequence)return;
        this.rows=result.items;this.total=result.total;
        if(this.page>this.pageCount)this.page=this.pageCount;
      }catch(e){
        if(id!==this.sequence)return;
        this.rows=[];this.total=0;this.error=e.message||'查询失败';
      }finally{if(id===this.sequence)this.loading=false;}
    },
    num(v,unit){const n=houseNumber(v);return n===null?'—':`${n} ${unit}`;},
    safeUrl(v){return typeof v==='string' && /^https?:\/\//i.test(v);}
  }
};
</script>
<style scoped>
.filter-panel,.list-panel{padding:22px 24px;margin-bottom:20px}
.panel-top,.list-top{display:flex;justify-content:space-between;align-items:center;gap:15px;margin-bottom:20px}
h2{font-size:19px;font-weight:700;margin:0}
.link-btn{border:0;color:#7364da;background:none;font-size:13px}
.search-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) auto;gap:12px;align-items:end}
.search-grid label{display:flex;flex-direction:column;gap:8px;color:#7d87a0;font-size:12px;min-width:0}
.search-grid select{width:100%;min-width:0}
.hint{color:#a1a9bb;font-size:12px;margin:14px 0 0}
.list-top{margin-bottom:16px}
.list-top p{color:#9ba4b7;font-size:12px;margin:5px 0 0}.list-top p strong{color:#7165dc}
.list-actions{display:flex;align-items:center;gap:9px;color:#8790a4;font-size:13px}
.small{width:70px}.table-scroll{width:100%;overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px;min-width:835px}
th{text-align:left;color:#929cb0;background:#f8f9fc;font-size:12px;font-weight:600}
td,th{padding:12px 13px;border-bottom:1px solid #edf0f5;height:46px;white-space:nowrap}
td{color:#59637d}td strong{display:block;color:#38415b;font-weight:650}td small{display:block;color:#9ca5b7;font-size:11px;margin-top:4px}
tbody tr:nth-child(even) td{background:#fbfcfe}
td.price{color:#7165dc;font-weight:750;font-variant-numeric:tabular-nums}
td a{color:#7165dc;text-decoration:none}
.pager{padding-top:18px;display:flex;justify-content:space-between;align-items:center;color:#8790a4;font-size:13px}
.pager-buttons{display:flex;align-items:center;gap:7px;flex-wrap:wrap;justify-content:flex-end}
.page-number{min-width:36px;padding:9px 11px}
.page-number.is-current{background:#7165dc;border-color:#7165dc;color:#fff;pointer-events:none}
.page-dots{padding:0 3px;color:#8790a4}
.empty,.message{text-align:center;padding:36px 12px;color:#9ca5b5}
.message.error{color:#c36b78;background:#fff7f8;border-radius:8px}
.footnote{color:#a0a9ba;font-size:12px}
@media(max-width:1100px){.search-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.search-grid button{grid-column:span 2}}
@media(max-width:600px){.list-top{align-items:flex-start;flex-direction:column}.filter-panel,.list-panel{padding:18px}.search-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>
