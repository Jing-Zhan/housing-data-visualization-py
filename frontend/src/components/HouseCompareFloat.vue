<template>
  <div class="house-compare-dock" aria-label="房源对比工具">
    <transition name="compare-pop">
      <section v-if="expanded" class="compare-panel" role="dialog" aria-label="两套房源详情对比">
        <div class="compare-panel-head">
          <div class="compare-panel-title"><span class="compare-title-symbol">⇄</span>
            <div><strong>房源详情对比</strong><small>最多同时对比两套房源</small></div>
          </div>
          <button type="button" class="compare-close" aria-label="收起对比面板" @click="expanded=false">×</button>
        </div>
        <div class="compare-columns">
          <article v-for="(slot,i) in slots" :key="i" class="compare-column" :class="{occupied:!!slot,locked:locks[i]}">
            <div class="compare-slot-head">
              <span class="compare-side">{{i===0?'房源 A':'房源 B'}}</span>
              <div class="compare-slot-actions" v-if="slot">
                <button type="button" class="compare-small-btn" :class="{locked:locks[i]}"
                  :aria-pressed="locks[i]?'true':'false'" @click="toggleLock(i)">{{locks[i]?'已锁定':'锁定'}}</button>
                <button type="button" class="compare-small-btn danger" :disabled="locks[i]"
                  :title="locks[i]?'请先解锁，再移出房源':'移出该房源'" @click="removeSlot(i)">移出</button>
              </div>
            </div>
            <template v-if="slot">
              <strong class="compare-community">{{slot.docHospital||slot.department||'未命名小区'}}</strong>
              <div class="compare-address">{{slot.department||'区域未填写'}} · {{slot.type||'户型未填写'}}</div>
              <div class="compare-highlight"><strong>{{value(slot.weight)}}</strong><small>万元 · 挂牌总价</small></div>
              <dl class="compare-facts">
                <div><dt>建筑面积</dt><dd>{{value(slot.height,'㎡')}}</dd></div>
                <div><dt>房龄</dt><dd>{{value(slot.age,'年')}}</dd></div>
                <div><dt>装修结构</dt><dd>{{slot.gender||'—'}}</dd></div>
                <div><dt>挂牌日期</dt><dd>{{slot.time||'—'}}</dd></div>
                <div><dt>挂牌单价</dt><dd>{{unitPrice(slot)}}</dd></div>
              </dl>
              <p v-if="slot.content" class="compare-description">{{slot.content}}</p>
            </template>
            <div v-else class="compare-empty">
              <span>＋</span>
              <strong>等待添加{{i===0?'第一':'第二'}}套房源</strong>
              <small>从在售房源列表点击“对比”</small>
            </div>
          </article>
        </div>
        <p v-if="notice" class="compare-notice" role="status">{{notice}}</p>
      </section>
    </transition>
    <button type="button" class="compare-fab" :aria-expanded="expanded?'true':'false'"
      :aria-label="'房源对比，已选择'+chosenCount+'套'" @click="expanded=!expanded">
      <span class="compare-fab-mark" aria-hidden="true">
        <svg viewBox="0 0 32 32" width="25" height="25" fill="none">
          <path d="M5 10H25M25 10L20.5 5.5M25 10L20.5 14.5M27 22H7M7 22L11.5 17.5M7 22L11.5 26.5" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </span>
      <span class="compare-fab-halves" aria-hidden="true">
        <i :class="{filled:!!slots[0]}"></i><i :class="{filled:!!slots[1]}"></i>
      </span>
      <span class="compare-fab-count">{{chosenCount}} / 2</span>
    </button>
  </div>
</template>

<script>
import { houseNumber } from '../api/housing';

const STORE_KEY='housing-house-compare-v1';
function signature(row){
  if(row && row.id!==null && row.id!==undefined && String(row.id).trim())return 'id:'+String(row.id);
  // A stable fallback across pagination/navigation, using immutable listing fields.
  return ['department','docHospital','type','height','age','weight','time','detailUrl']
    .map(key=>String((row&&row[key])||'')).join('|');
}
function persisted(){
  try{
    const raw=JSON.parse(localStorage.getItem(STORE_KEY)||'null');
    if(raw && Array.isArray(raw.slots) && raw.slots.length===2){
      return {slots:raw.slots.map(item=>item&&typeof item==='object'?item:null),
        locks:Array.isArray(raw.locks)?[!!raw.locks[0],!!raw.locks[1]]:[false,false]};
    }
  }catch(e){/* storage is optional; in-memory state still functions */}
  return {slots:[null,null],locks:[false,false]};
}
export default {
  name:'HouseCompareFloat',
  data(){
    const state=persisted();
    return {slots:state.slots,locks:state.locks,expanded:false,notice:''};
  },
  computed:{
    chosenCount(){return this.slots.filter(Boolean).length;}
  },
  methods:{
    value(n,unit=''){
      const value=houseNumber(n);
      return value===null?'—':String(value)+(unit?' '+unit:'');
    },
    unitPrice(row){
      const p=houseNumber(row.weight),a=houseNumber(row.height);
      return p!==null&&a!==null&&a>0?(p*10000/a).toLocaleString('zh-CN',{maximumFractionDigits:0})+' 元/㎡':'—';
    },
    isCompared(row){return this.slots.some(item=>item&&signature(item)===signature(row));},
    add(row){
      this.notice='';
      if(this.isCompared(row)){
        this.expanded=true;
        this.notice='这套房源已在对比列表中';
        return;
      }
      const index=this.slots.findIndex(item=>!item);
      if(index<0){
        this.expanded=true;
        this.notice='最多对比两套房源，请先解锁并移出一套房源';
        return;
      }
      this.$set(this.slots,index,{...row});
      this.$set(this.locks,index,false);
      this.save();
      if(this.chosenCount===2)this.expanded=true;
    },
    removeSlot(index){
      if(this.locks[index])return;
      this.$set(this.slots,index,null);
      this.$set(this.locks,index,false);
      this.notice='';
      this.save();
    },
    toggleLock(index){
      if(!this.slots[index])return;
      this.$set(this.locks,index,!this.locks[index]);
      this.save();
    },
    save(){
      try{localStorage.setItem(STORE_KEY,JSON.stringify({slots:this.slots,locks:this.locks}));}
      catch(e){this.notice='浏览器未允许本地存储，切换页面后可能无法保留对比记录';}
    }
  }
};
</script>

<style scoped>
.house-compare-dock{position:fixed;right:24px;bottom:24px;z-index:600;pointer-events:none;max-width:calc(100vw - 30px);font-family:inherit}
.house-compare-dock button,.compare-panel{pointer-events:auto}
.compare-fab{margin-left:auto;display:flex;align-items:center;gap:9px;padding:8px 12px 8px 9px;border:1px solid #bcb6fb;border-radius:30px;background:#fff;box-shadow:0 10px 32px #33316437;cursor:pointer;color:#383455;font-weight:750;min-height:56px}
.compare-fab-mark{display:grid;place-items:center;width:38px;height:38px;border-radius:50%;background:linear-gradient(135deg,#6659cf,#988af3);color:white}
.compare-fab-halves{display:flex;gap:3px;align-items:center}
.compare-fab-halves i{height:23px;width:13px;border:1.5px solid #a9aecb;background:#edf0f7;transition:background .22s ease}
.compare-fab-halves i:first-child{border-radius:6px 0 0 6px}
.compare-fab-halves i:last-child{border-radius:0 6px 6px 0}
.compare-fab-halves i.filled{background:#7279e9;border-color:#646cda}
.compare-fab-count{font-size:12px;white-space:nowrap}
.compare-panel{width:min(660px,calc(100vw - 32px));max-height:min(76vh,690px);overflow:auto;margin-bottom:14px;border:1px solid #e3e4f2;border-radius:19px;background:#fff;box-shadow:0 20px 56px #28245040;color:#323853}
.compare-panel-head{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:17px 19px;border-bottom:1px solid #eaebf3}
.compare-panel-title{display:flex;align-items:center;gap:11px}
.compare-title-symbol{display:grid;place-items:center;background:#efeefe;color:#7064d1;width:35px;height:35px;border-radius:11px;font-size:25px}
.compare-panel-title strong{display:block;font-size:16px}.compare-panel-title small{display:block;color:#8a93a9;font-size:11px;margin-top:2px}
.compare-close{border:0;background:#f3f4f9;color:#757f97;border-radius:8px;width:30px;height:30px;font-size:23px;cursor:pointer}
.compare-columns{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
.compare-column{padding:16px 18px 19px;min-width:0}
.compare-column+.compare-column{border-left:1px solid #e9eaf2}
.compare-slot-head{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;min-height:29px}
.compare-side{background:#f0efff;color:#7165ce;border-radius:6px;padding:4px 8px;font-size:11px;font-weight:700}
.compare-slot-actions{display:flex;gap:5px}
.compare-small-btn{font-size:11px;cursor:pointer;padding:5px 7px;border:1px solid #dcdfee;color:#646d88;background:white;border-radius:6px}
.compare-small-btn.locked{background:#eae7ff;border-color:#b9acf6;color:#6959c7}
.compare-small-btn.danger{color:#c36a78}.compare-small-btn:disabled{opacity:.4;cursor:not-allowed}
.compare-community{display:block;margin-top:15px;font-size:15px;overflow-wrap:anywhere}
.compare-address{font-size:12px;color:#929bb0;margin-top:5px;overflow-wrap:anywhere}
.compare-highlight{margin:15px 0;border-radius:10px;background:#f5f4ff;padding:13px 12px}
.compare-highlight strong{font-size:25px;color:#655acf;display:block}
.compare-highlight small{font-size:11px;color:#8a86a9}
.compare-facts{margin:0}.compare-facts div{display:flex;align-items:baseline;justify-content:space-between;gap:8px;padding:9px 0;border-bottom:1px solid #f0f0f5}
.compare-facts dt{font-size:11px;color:#99a1b1}.compare-facts dd{margin:0;font-size:12px;color:#3d4560;text-align:right;font-weight:650;overflow-wrap:anywhere}
.compare-description{font-size:11px;line-height:1.6;color:#7c859e;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.compare-empty{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:9px;min-height:245px;color:#a2aac1}
.compare-empty span{font-size:35px;color:#aaa3e8}.compare-empty strong{font-size:12px}.compare-empty small{font-size:10px}
.compare-notice{margin:0 18px 15px;color:#8366bd;font-size:12px}
.compare-pop-enter-active,.compare-pop-leave-active{transition:opacity .24s ease,transform .24s ease}
.compare-pop-enter,.compare-pop-leave-to{opacity:0;transform:translateY(15px) scale(.98)}
@media(max-width:540px){
  .house-compare-dock{right:12px;bottom:12px}
  .compare-column{padding:10px}
  .compare-panel-head{padding:13px}
  .compare-facts div{display:block}.compare-facts dd{text-align:left;margin-top:4px}
  .compare-slot-actions{flex-direction:column}
}
@media(prefers-reduced-motion:reduce){
  .compare-fab-halves i,.compare-pop-enter-active,.compare-pop-leave-active{transition:none}
}
</style>
