<template>
  <section class="page-shell detail-page">
    <div v-if="loading" class="section-card state-card">正在获取房源详情…</div>
    <div v-else-if="error" class="section-card state-card"><router-link class="ui-btn back-link error-back" :to="backRoute">← 返回房源列表</router-link><h2>暂时无法加载该房源</h2><p>{{error}}</p><button class="ui-btn primary" @click="load">重新获取</button></div>
    <template v-else-if="house">
      <div class="section-card hero-card">
        <router-link class="ui-btn back-link hero-back" :to="backRoute">← 返回房源列表</router-link>
        <div class="hero-copy">
          <span class="house-kicker">{{listingId ? '链家房源 ' + listingId : '平台房源 #' + (house.id || $route.params.id)}}</span>
          <h2>{{house.content || house.department || '房源详情'}}</h2>
          <div class="tags"><span v-for="(tag,i) in tags" :key="i">{{tag}}</span></div>
        </div>
        <div class="hero-price">
          <small>挂牌总价</small><strong>{{withUnit(house.weight,'万元')}}</strong>
          <small v-if="unitPrice">{{unitPrice}} 元/㎡</small>
        </div>
      </div>
      <div class="detail-stats"><div class="section-card"><small>建筑面积</small><strong>{{displayNumber(house.height)}} <em>㎡</em></strong></div><div class="section-card"><small>户型</small><strong>{{house.type||'—'}}</strong></div><div class="section-card"><small>房龄</small><strong>{{displayNumber(house.age)}} <em>年</em></strong></div><div class="section-card"><small>{{listingId ? '采集日期' : '记录日期'}}</small><strong>{{house.time||'—'}}</strong></div></div>
      <div class="two-col details-bottom">
        <article class="section-card"><div class="card-heading"><h2>房源基本信息</h2></div><dl class="detail-fields"><div v-for="item in details" :key="item.label"><dt>{{item.label}}</dt><dd>{{item.value}}</dd></div></dl></article>
        <article class="section-card source-card">
          <div class="card-heading lower-heading">
            <h2>房源原站</h2>
            <a v-if="safeExternalUrl" :href="safeExternalUrl" class="ui-btn primary" target="_blank" rel="noopener noreferrer">在新标签页打开原站 ↗</a>
          </div>
          <details v-if="previewUrl" :key="previewUrl" open class="source-preview">
            <summary>链家原站预览</summary>
            <p class="source-help">如果原站拒绝连接或要求验证，请使用上方的「在新标签页打开原站」。</p>
            <iframe :src="previewUrl" title="链家房源原站预览"
              sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer"></iframe>
          </details>
          <p v-else class="source-help">{{safeExternalUrl ? '可通过原站链接查看该房源。' : '该记录暂无有效的原始房源链接。'}}</p>
        </article>
      </div>
    </template>
  </section>
</template>
<script>
import {getCases,houseNumber} from '../api/housing';
export default {
  name:'HouseDetail',
  data(){return {house:null,loading:false,error:''};},
  computed:{
    tags(){return [this.house.department,this.house.gender,this.house.illDuration].filter(Boolean);},
    backRoute(){
      const query = { ...this.$route.query };
      delete query.from;
      delete query.record;
      return { path: this.$route.query.from === 'overview' ? '/' : '/houses', query };
    },
    safeExternalUrl(){
      try {
        const url = new URL(this.house.detailUrl);
        return ['https:', 'http:'].includes(url.protocol) && !url.username && !url.password ? url.href : '';
      } catch (error) {
        return '';
      }
    },
    previewUrl(){
      const match = /^https:\/\/bj\.lianjia\.com(\/ershoufang\/\d+\.html)(?:[?#].*)?$/.exec(this.safeExternalUrl);
      return match ? `https://bj.lianjia.com${match[1]}` : '';
    },
    listingId(){
      return this.previewUrl ? this.previewUrl.match(/(\d+)\.html$/)[1] : '';
    },
    unitPrice(){
      const total = houseNumber(this.house.weight);
      const area = houseNumber(this.house.height);
      return total > 0 && area > 0 ? this.displayNumber(Math.round(total * 10000 / area)) : '';
    },
    details(){
      const h = this.house;
      const community = /^(?:[东西南北]{1,3}\s*)+$/.test(String(h.docHospital || '').trim()) ? '' : h.docHospital;
      return [
        ['所在板块', h.department], ['所属小区', community], ['装修情况', h.gender],
        ['楼层信息', h.illDuration], ['朝向与权属', h.allergy], ['经纪人', h.docName]
      ].map(([label, value]) => ({ label, value: value || '未披露' }));
    }
  },
  watch:{'$route.params.id'(){this.load();}},
  created(){this.load();},
  methods:{
    displayNumber(value){const n=houseNumber(value);return n===null?'—':n.toLocaleString('zh-CN');},
    withUnit(value,unit){const n=houseNumber(value);return n===null?'—':`${n.toLocaleString('zh-CN')} ${unit}`;},
    async load(){
      const id=String(this.$route.params.id||'');
      this.house=null;this.error='';this.loading=true;
      if(!id){this.error='房源编号无效';this.loading=false;return;}
      try {
        const stored=sessionStorage.getItem('housing-detail-'+id);
        if(stored){
          const row=JSON.parse(stored);
          if(row && typeof row==='object' &&
           ((row.id!==null && row.id!==undefined && String(row.id)===id) ||
            (/^(overview-row|list-row)-\d+$/.test(id) && (row.id===null || row.id===undefined || String(row.id)===''))))
            this.house=row;
        }
      } catch(e) { /* Browser storage is optional. */ }
      // Vue Router persists the selected API record in the URL, so details
      // also work after refresh or when sessionStorage is unavailable.
      if(!this.house && typeof this.$route.query.record==='string'){
        try {
          const selected=JSON.parse(this.$route.query.record);
          const synthetic=/^(overview-row|list-row)-\d+$/.test(id);
          if(selected && typeof selected==='object' && !Array.isArray(selected) &&
             (synthetic || String(selected.id)===id)) this.house=selected;
        } catch(e) { /* Ignore invalid or hand-edited record snapshots. */ }
      }
      // Selection from either list is shown immediately. A direct link or page
      // refresh without cached data searches the actual housing API by ID.
      if(this.house){this.loading=false;return;}
      if(/^(overview-row|list-row)-\d+$/.test(id)){
        this.error='当前房源详情已过期，请返回房源列表重新点击查看详情。';
        this.loading=false;return;
      }
      try {
        const query=this.$route.query||{};
        const narrow={};
        ['department','type','gender','time'].forEach(key=>{
          if(typeof query[key]==='string' && query[key])narrow[key]=query[key];
        });
        const searches=Object.keys(narrow).length?[narrow,{}]:[{}];
        let found=null;
        for(const params of searches){
          let offset=0;
          while(offset<100000){
            const result=await getCases({...params,offset,limit:500});
            const items=result.items||[];
            found=items.find(item=>String(item.id)===id)||null;
            if(found||!items.length||offset+items.length>=Number(result.total||0))break;
            offset+=items.length;
          }
          if(found)break;
        }
        if(!found)throw new Error('未找到该房源，请返回列表重新选择。');
        this.house=found;
        try {sessionStorage.setItem('housing-detail-'+id,JSON.stringify(found));}
        catch(e) { /* Browser storage is optional. */ }
      }catch(e){this.error=e.message||'房源详情获取失败';}
      finally{this.loading=false;}
    }
  }
};
</script>
<style scoped>
.back-link{text-decoration:none}.state-card{text-align:center;padding:45px 24px;color:#8994ab}.state-card h2{color:#46516d}.hero-card{display:flex;justify-content:space-between;align-items:center;gap:24px;padding:30px 34px;margin-bottom:18px}
.hero-copy h2{font-size:26px;color:#303b57;margin:12px 0}.hero-copy p{font-size:13px;color:#8591a9;line-height:1.7}.house-kicker{font-size:11px;color:#8575d9;font-weight:700;letter-spacing:1px}.tags{display:flex;gap:9px;flex-wrap:wrap;margin-top:16px}.tags span{background:#f0edff;color:#7362c8;border-radius:16px;padding:6px 12px;font-size:12px}
.hero-price{flex:none;text-align:right;color:#826edb}.hero-price small{display:block;font-size:12px;color:#8b96ae}.hero-price strong{display:inline-block;font-size:37px;margin-top:8px}.hero-price span{font-size:13px;margin-left:4px}
.detail-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-bottom:18px}.detail-stats .section-card{padding:20px}.detail-stats small{display:block;color:#8a96ac;font-size:12px;margin-bottom:12px}.detail-stats strong{font-size:21px;color:#3e4968}.detail-stats em{font-size:12px;font-weight:400;font-style:normal;color:#8e98aa}
.detail-fields{margin:0;display:grid;grid-template-columns:1fr 1fr;column-gap:16px}.detail-fields div{padding:13px 0;border-bottom:1px solid #e9ecf2}.detail-fields dt{font-size:11px;color:#9da5b8}.detail-fields dd{font-size:13px;color:#485470;margin:6px 0 0;overflow-wrap:anywhere}.detail-subheading{font-size:14px;color:#4d5976;margin:20px 0 8px}.description{line-height:1.85;color:#626e87;font-size:13px;white-space:pre-wrap}.external-link{color:#7668dc;font-size:13px;overflow-wrap:anywhere}.source-note{margin-top:30px;line-height:1.7}
@media(max-width:800px){.detail-stats{grid-template-columns:repeat(2,minmax(0,1fr))}.hero-card{flex-direction:column;align-items:flex-start}.hero-price{text-align:left}}
@media(max-width:520px){.detail-fields{grid-template-columns:1fr}.hero-card{padding:20px}}

/* Balanced detail layout: readable spacing with equal-height lower cards. */
.detail-page{min-width:0}
.detail-page .hero-card{padding:23px 28px;margin-bottom:16px;gap:22px}
.detail-page .hero-copy{min-width:0}
.detail-page .hero-copy h2{font-size:24px;margin:10px 0}
.detail-page .hero-copy p{margin:8px 0;line-height:1.65;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
.detail-page .tags{margin-top:12px;gap:8px}
.detail-page .tags span{padding:5px 11px}
.detail-page .hero-price strong{font-size:35px;margin-top:7px}
.detail-page .detail-stats{gap:16px;margin-bottom:16px}
.detail-page .detail-stats .section-card{padding:17px 20px}
.detail-page .detail-stats small{margin-bottom:9px}
.detail-page .detail-stats strong{font-size:21px}
.detail-page .details-bottom{grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:16px;align-items:start}
.detail-page .details-bottom>.section-card{padding:21px 24px;height:100%;box-sizing:border-box;min-width:0}
.detail-page .details-bottom .card-heading{margin-bottom:13px}
.detail-page .lower-heading{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
.detail-page .back-link{white-space:nowrap;text-decoration:none;padding:8px 13px;font-size:12px}
.detail-page .detail-fields{column-gap:20px}
.detail-page .detail-fields div{padding:10px 0}
.detail-page .detail-fields dd{margin:5px 0 0;line-height:1.5}
.detail-page .detail-subheading{margin:15px 0 8px}
.detail-page .description{margin:7px 0 12px;line-height:1.7;max-height:11.9em;overflow:auto;overflow-wrap:anywhere}
.detail-page .state-card{position:relative;padding:36px 24px}
.detail-page .error-back{position:absolute;top:14px;right:16px}
@media(max-width:1000px){
  .detail-page .details-bottom{grid-template-columns:minmax(0,1fr)}
  .detail-page .details-bottom>.section-card{height:auto}
  .detail-page .description{max-height:none}
}
@media(max-width:800px){
  .detail-page .hero-card{padding:20px;align-items:flex-start}
  .detail-page .detail-stats{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:520px){
  .detail-page .detail-stats{gap:10px}
  .detail-page .detail-stats .section-card{padding:14px}
  .detail-page .detail-fields{grid-template-columns:1fr}
  .detail-page .lower-heading{align-items:flex-start}
}

/* Return link belongs to the top-right corner of the property overview. */
.detail-page .hero-card{position:relative}
.detail-page .hero-back{position:absolute;top:18px;right:24px;z-index:1;display:inline-flex;align-items:center;justify-content:center}
.detail-page .hero-price{padding-top:28px}
@media(max-width:800px){
  .detail-page .hero-card{padding-top:56px}
  .detail-page .hero-back{top:14px;right:16px}
  .detail-page .hero-price{padding-top:0}
}
 .hero-copy h2{overflow-wrap:anywhere}
.hero-price small:last-child{margin-top:4px}
.source-help{color:var(--shell-muted);font-size:13px;line-height:1.6}
.source-preview summary{cursor:pointer;color:var(--shell-text);}
.source-card iframe{display:block;width:100%;height:clamp(400px,70vh,820px);border:1px solid var(--shell-line);border-radius:8px;background:#fff}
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
