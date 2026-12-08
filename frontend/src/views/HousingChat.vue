<template>
  <section class="page-shell chat-page">
    <div class="bi-pagehead"><div><div class="eyebrow">AI WORKSPACE / 智能分析</div><h1>AI 智能助手</h1><p class="page-subtitle">自然语言查询房源、分析市场数据，等待团队 AI 服务接入后即可正式对话。</p></div><span class="bi-pill">{{statusText}}</span></div>
    <div class="two-col">
      <article class="section-card chat-window">
        <div class="card-heading"><h2>对话工作台</h2><button class="ui-btn" @click="clearConversation">新建对话</button></div>
        <div class="chat-messages" ref="messageBox" aria-live="polite">
          <div class="chat-bubble assistant"><span class="speaker">住房数据助手</span><p>你好！可以尝试询问房源数量、区域分布或挂牌价格。当前后端若尚未接入对话模型，会明确提示服务状态。</p></div>
          <div v-for="(m,i) in messages" :key="i" class="chat-bubble" :class="m.role"><span class="speaker">{{m.role==='user'?'你':'住房数据助手'}}</span><p>{{m.text}}</p></div>
          <div v-if="busy" class="chat-bubble assistant"><span class="speaker">系统</span><p>正在等待服务响应…</p></div>
        </div>
        <div class="suggested"><button v-for="q in suggestions" :key="q" class="suggestion" @click="question=q">{{q}}</button></div>
        <form class="chat-compose" @submit.prevent="submit">
          <textarea v-model.trim="question" maxlength="2000" rows="3" placeholder="输入你的问题，例如：朝阳区有多少套二手房？" :disabled="busy" @keydown.ctrl.enter="submit"></textarea>
          <div class="compose-footer"><small>Ctrl + Enter 发送 · 后端结果不做虚构</small><button class="ui-btn primary" :disabled="busy||!question" type="submit">{{busy?'发送中…':'发送问题'}}</button></div>
        </form>
      </article>
      <aside class="section-card"><div class="card-heading"><h2>智能工具</h2><span class="chip gray">{{tools.length}} 项可用声明</span></div>
        <p class="mini-note">以下工具名称由后端 `/api/ai/tools` 返回；列出工具不表示已经实现。</p>
        <div v-if="loadError" class="status-note warn">{{loadError}}</div>
        <div v-for="t in tools" :key="t.name" class="tool-line"><span class="tool-glyph">✦</span><div><strong>{{t.desc||t.name}}</strong><small>{{t.name}}</small></div></div>
        <div class="status-note" :class="health==='planned'?'warn':''">服务状态：{{health||'尚未获取'}}。聊天接口将按实际返回内容展示结果。</div>
      </aside>
    </div>
  </section>
</template>
<script>
import axios from 'axios';
export default {
  name:'HousingChat',
  data(){return {question:'',messages:[],busy:false,tools:[],health:'',loadError:'',session:'',suggestions:['朝阳区房源有多少？','比较各区挂牌均价','哪些户型最常见？']};},
  computed:{statusText(){return this.health==='planned'?'服务待接入':this.health==='ready'?'服务可用':'接口状态未确认';}},
  mounted(){this.init();},
  methods:{
    async init(){
      const results=await Promise.allSettled([axios.get('/api/ai/health'),axios.get('/api/ai/tools')]);
      if(results[0].status==='fulfilled')this.health=(results[0].value.data.data||{}).status||'unknown';
      if(results[1].status==='fulfilled')this.tools=Array.isArray(results[1].value.data.data)?results[1].value.data.data:[];
      if(results.some(r=>r.status==='rejected'))this.loadError='部分工具状态接口不可用，请确认 Flask 已启动';
    },
    clearConversation(){this.messages=[];this.session='';this.question='';},
    async submit(){
      if(!this.question||this.busy)return;
      const text=this.question;this.question='';this.messages.push({role:'user',text});this.busy=true;
      try{
        const r=await axios.post('/api/ai/chat',{question:text,session:this.session||null},{timeout:20000});
        const d=r.data.data||{};const response=d.answer||d.reply||d.message||r.data.message;
        this.messages.push({role:'assistant',text:String(response||'服务未返回回答内容')});
        if(d.session)this.session=d.session;
      }catch(e){
        const status=e.response&&e.response.status;
        const msg=e.response&&e.response.data&&e.response.data.message;
        this.messages.push({role:'assistant',text:status===501?'对话接口已建立，但后端 AI 服务尚未接入。请等组长完成对话服务后联调。':(msg||'请求失败，请检查网络或 Flask 服务。')});
      }finally{this.busy=false;this.$nextTick(()=>{const box=this.$refs.messageBox;if(box)box.scrollTop=box.scrollHeight;});}
    }
  }
};
</script>
<style scoped>
.chat-window{display:flex;flex-direction:column;min-height:630px}.chat-messages{flex:1;overflow-y:auto;max-height:420px;padding:12px 2px 18px;display:flex;flex-direction:column;gap:16px}
.chat-bubble{max-width:82%;padding:14px 18px;border-radius:13px;background:#f5f7fc;color:#47516b;font-size:13px;line-height:1.85;align-self:flex-start}
.chat-bubble.user{background:#f0edff;align-self:flex-end}.chat-bubble p{margin:6px 0 0;white-space:pre-wrap;overflow-wrap:anywhere}.speaker{font-size:11px;color:#7668df;font-weight:700}
.suggested{display:flex;flex-wrap:wrap;gap:8px;margin:13px 0}.suggestion{background:#fff;border:1px solid #e1e5f0;border-radius:20px;padding:7px 11px;color:#727f98;font-size:12px}
.chat-compose{border:1px solid #e6e9f2;border-radius:10px;padding:12px}.chat-compose textarea{width:100%;border:0;outline:0;resize:vertical;min-height:70px;color:#47516b}
.compose-footer{display:flex;justify-content:space-between;align-items:center;gap:12px;color:#a0a9bc;font-size:12px}.tool-line{display:flex;align-items:center;gap:11px;border-bottom:1px solid #f0f1f5;padding:13px 2px}
.tool-glyph{display:grid;place-items:center;background:#f0edff;color:#7668df;width:33px;height:33px;border-radius:9px}.tool-line strong{display:block;font-size:13px;color:#404a64}.tool-line small{font-size:11px;color:#9fa9b9}
</style>
