<template>
  <section class="prediction">
    <div class="prediction-grid">
      <div class="bi-panel form-panel">
        <div class="panel-heading"><h2>房源描述</h2><span>文本分类</span></div>
        <label for="desc">房源标题与描述</label>
        <textarea id="desc" class="bi-field" v-model="content" :disabled="busy" maxlength="2000"
          placeholder="例如：海淀区，建筑面积 89㎡，两室一厅，南北通透，精装修，近地铁……"></textarea>
        <div class="assist"><span>建议包含区域、户型、面积、装修、交通等信息</span><span>{{content.length}} / 2000</span></div>
        <div class="buttons">
          <button class="bi-button primary" :disabled="busy||!content.trim()" @click="submit">
            {{busy?'正在请求…':'开始预测'}}
          </button>
          <button class="bi-button" :disabled="busy" @click="clear">清空</button>
        </div>
        <div class="instruction">预测结果由团队模型服务返回。模型未接入时不会生成模拟标签或置信度。</div>
      </div>

      <div class="bi-panel result-panel">
        <div class="panel-heading"><h2>预测结果</h2><button class="refresh" @click="checkModel">刷新模型状态</button></div>
        <div class="model-banner"><span class="dot" :class="{on:modelReady}"></span>
          <div><strong>{{modelReady?'模型服务可用':'模型尚未就绪'}}</strong>
            <small>{{modelStatus}}</small></div>
        </div>
        <div v-if="busy" class="result-center"><span class="result-icon">◌</span><strong>正在请求预测接口</strong></div>
        <div v-else-if="error" class="result-center"><span class="result-icon warning">!</span>
          <strong>{{errorTitle}}</strong><p>{{error}}</p></div>
        <div v-else-if="result" class="result-body">
          <small>预测分类</small><strong>{{result.label}}</strong>
          <div class="confidence"><span>置信度</span><b>{{result.confidence===null?'后端未提供':Math.round(result.confidence*100)+'%'}}</b></div>
          <div class="track" v-if="result.confidence!==null"><div :style="{width:result.confidence*100+'%'}"></div></div>
          <p>预测仅用于模型演示，不等同于实际成交价。</p>
        </div>
        <div v-else class="result-center"><span class="result-icon">⌂</span><strong>等待房源预测</strong>
          <p>在左侧输入房源描述并点击开始预测</p></div>
      </div>
    </div>
    <div class="bi-panel similar-panel">
      <div class="panel-heading"><h2>相似房源检索</h2><span>POST /api/ai/similar</span></div>
      <p class="instruction">使用上方房源描述发起真实检索请求；模型未接入时显示 501，不生成模拟房源。</p>
      <label class="similar-label">返回数量 <select v-model.number="topK" class="bi-field"><option :value="3">3 条</option><option :value="5">5 条</option><option :value="10">10 条</option></select></label>
      <div class="buttons"><button class="bi-button primary" :disabled="similarBusy||!content.trim()" @click="searchSimilar">{{similarBusy?'检索中…':'查找相似房源'}}</button></div>
      <div class="status-note" v-if="similarError" role="status">{{similarError}}</div>
      <div v-if="similarRows.length" class="similar-list"><div v-for="(item,i) in similarRows" :key="i" class="similar-item"><strong>{{item.title||item.content||item.docHospital||('相似房源 '+(i+1))}}</strong><small>{{item.department||''}} {{item.type||''}} {{item.weight===undefined?'':item.weight+' 万元'}} {{item.score===undefined?'':' · 相似度 '+item.score}}</small></div></div>
      <p v-if="similarResponse&&!similarRows.length" class="instruction">接口已响应，但没有返回可展示的相似房源列表。请与模型负责人确认返回结构。</p>
    </div>
    <div class="footnote">接口：POST /api/ai/predict · 模型由李艺森负责，本页面只负责输入、调用和结果展示。</div>
  </section>
</template>
<script>
import {getModelStatus,predictHousing} from '../api/housing';
import {getSimilar,apiError} from '../api/operations';
export default {
  name:'HousePrediction',
  data(){return {content:'',busy:false,modelReady:false,modelStatus:'正在检查服务状态',result:null,error:'',errorTitle:'',topK:5,similarBusy:false,similarError:'',similarRows:[],similarResponse:false};},
  mounted(){this.checkModel();},
  methods:{
    clear(){this.content='';this.error='';this.errorTitle='';this.result=null;this.similarRows=[];this.similarError='';this.similarResponse=false;},
    async searchSimilar(){if(!this.content.trim()||this.similarBusy)return;this.similarBusy=true;this.similarError='';this.similarRows=[];this.similarResponse=false;try{const d=await getSimilar(this.content.trim(),this.topK);const rows=Array.isArray(d)?d:(d.items||d.matches||d.similar||d.results||[]);if(!Array.isArray(rows))throw new Error('相似房源响应格式不正确');this.similarRows=rows;this.similarResponse=true;}catch(e){this.similarError=apiError(e);}finally{this.similarBusy=false;}},
    async checkModel(){
      try{
        const data=await getModelStatus();
        const status=String(data.status||data.state||'未知');
        this.modelReady=['ready','trained','available','online'].includes(status.toLowerCase());
        this.modelStatus=status==='not_trained'?'模型尚未训练或接入':status;
      }catch(e){this.modelReady=false;this.modelStatus=e.message;}
    },
    async submit(){
      if(this.busy||!this.content.trim())return;
      this.busy=true;this.error='';this.errorTitle='';this.result=null;
      try{
        const data=await predictHousing(this.content.trim());
        const label=data.label!==undefined?data.label:(data.prediction!==undefined?data.prediction:data.category);
        if(label===undefined||label===null||label==='')throw new Error('接口未返回预测标签，请与模型负责人确认字段格式');
        let confidence=data.confidence!==undefined?Number(data.confidence):data.probability!==undefined?Number(data.probability):null;
        if(confidence!==null&&(!Number.isFinite(confidence)||confidence<0))confidence=null;
        if(confidence!==null&&confidence>1&&confidence<=100)confidence/=100;
        if(confidence!==null&&confidence>1)confidence=null;
        this.result={label:String(label),confidence};
      }catch(e){
        this.errorTitle=e.status===501?'模型功能开发中':'预测请求失败';
        this.error=e.message||'网络异常，请稍后重试';
      }finally{this.busy=false;}
    }
  }
};
</script>
<style scoped>
.prediction-grid{display:grid;grid-template-columns:1.05fr 1fr;gap:20px}
.form-panel,.result-panel{padding:27px 30px;min-height:420px}
.panel-heading{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #eef0f5;padding-bottom:19px;margin-bottom:24px}
.panel-heading h2{font-size:19px;margin:0}
.panel-heading span{color:#98a2b8;font-size:12px}
.form-panel label{font-size:13px;color:#596680;display:block;margin-bottom:11px}
textarea{width:100%;height:193px;resize:vertical;line-height:1.75;padding:14px 15px;display:block}
.assist{display:flex;justify-content:space-between;gap:12px;color:#a1aabc;font-size:12px;margin-top:11px}
.buttons{display:flex;gap:10px;margin:25px 0}
.instruction,.footnote{color:#a0a9ba;font-size:12px;line-height:1.7}
.footnote{margin-top:16px}
.refresh{border:0;background:none;color:#7165dc;font-size:13px}
.model-banner{display:flex;align-items:center;gap:10px;padding:12px 14px;background:#f8f9fd;border-radius:8px}
.dot{height:9px;width:9px;border-radius:50%;background:#e9b260}.dot.on{background:#19bea2}
.model-banner strong{display:block;font-size:13px;color:#505c77}.model-banner small{color:#9ca7ba;font-size:11px;display:block;margin-top:4px}
.result-center{min-height:232px;display:flex;align-items:center;justify-content:center;flex-direction:column;text-align:center;gap:12px}
.result-icon{display:grid;place-items:center;width:63px;height:63px;background:#eeebfe;border-radius:18px;font-size:32px;color:#7165dc}
.result-icon.warning{color:#c2804b;background:#fff3e9}
.result-center strong{font-size:17px;color:#424b64}.result-center p,.result-body p{color:#a1abbd;font-size:12px;max-width:280px;line-height:1.75}
.result-body{padding:36px 4px 0}.result-body small{font-size:12px;color:#9ca6b9}.result-body>strong{display:block;font-size:33px;color:#6e63cd;margin:10px 0 34px}
.confidence{display:flex;justify-content:space-between;color:#69748d;font-size:13px}.confidence b{color:#5145af}
.track{height:7px;border-radius:8px;background:#eeedf5;overflow:hidden;margin-top:12px}.track div{height:100%;background:#7668df;border-radius:8px}
.similar-panel{margin-top:20px;padding:25px 30px}.similar-label{display:flex;align-items:center;gap:12px;font-size:13px;margin-top:20px}.similar-label select{width:125px;height:36px}.similar-list{display:grid;gap:10px}.similar-item{border:1px solid #e9eaf4;border-radius:10px;padding:13px;background:#fbfbfe}.similar-item strong,.similar-item small{display:block}.similar-item small{color:#929bb0;margin-top:7px}@media(max-width:920px){.prediction-grid{grid-template-columns:1fr}}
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
