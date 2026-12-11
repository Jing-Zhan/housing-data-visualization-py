<template>
  <section class="page-shell chat-page">
    
    <div class="chat-layout">
      <article class="section-card chat-window">
        <div class="card-heading"><h2>对话工作台</h2><div class="heading-status"><span class="bi-pill">{{statusText}}</span><button class="ui-btn" :disabled="busy" @click="clearConversation">新建对话</button></div></div>
        <div class="chat-messages" ref="messageBox" aria-live="polite">
          <div class="chat-bubble assistant"><span class="speaker">住房数据助手</span><p>你好！可以尝试询问房源数量、区域分布或挂牌价格，也可以请我按区域统计并画图。</p></div>
          <div v-for="(m,i) in messages" :key="i" class="chat-bubble message-enter" :class="[m.role, {'has-chart': m.charts && m.charts.length}]">
            <span class="speaker">{{m.role==='user'?'你':'住房数据助手'}}</span><p>{{m.text}}</p>
            <details v-if="m.toolCalls && m.toolCalls.length" class="tool-trace">
              <summary>查看 {{m.toolCalls.length}} 步工具调用</summary>
              <ol><li v-for="(call, index) in m.toolCalls" :key="index">
                {{toolLabel(call.name)}} · {{call.status === 'ok' ? '完成' : '失败'}} · {{call.durationMs}} ms
              </li></ol>
            </details>
            <AgentChart v-for="(chart, index) in m.charts" :key="index" :chart="chart" />
            <div v-if="m.role==='assistant' && i===messages.length-1 && m.suggestions && m.suggestions.length && !busy" class="reply-suggestions" aria-label="AI 推荐追问">
              <button v-for="(q,j) in m.suggestions" :key="j" type="button" class="suggestion" @click="sendSuggested(q)">{{q}}</button>
            </div>
          </div>
          <div v-if="busy" class="chat-bubble assistant"><span class="speaker">系统</span><p>模型正在处理问题…</p></div>
        </div>
        <form class="chat-compose" @submit.prevent="submit">
          <textarea v-model.trim="question" maxlength="2000" rows="3" placeholder="输入你的问题，例如：朝阳区有多少套二手房？" :disabled="busy" @keydown.ctrl.enter="submit"></textarea>
          <div class="compose-footer"><small>Ctrl + Enter 发送 · 后端结果不做虚构</small><button class="ui-btn primary" :disabled="busy||!question" type="submit">{{busy?'发送中…':'发送问题'}}</button></div>
        </form>
      </article>
      <aside class="section-card tool-panel"><div class="card-heading"><h2>智能工具</h2><span class="chip gray">{{tools.length}} 项可调用工具</span></div>
        <div v-if="loadError" class="status-note warn">{{loadError}}</div>
        <div class="tools-compact"><span v-for="t in tools" :key="t.name" class="tool-chip" :title="t.desc||t.name">{{t.desc||t.name}}</span><span v-if="!tools.length" class="mini-note">尚无可用工具</span></div>
      </aside>
    </div>
  </section>
</template>
<script>
import axios from 'axios';
import AgentChart from '../components/AgentChart.vue';
export default {
  name:'HousingChat',
  components:{AgentChart},
  data(){return {question:'',messages:[],busy:false,tools:[],health:'',loadError:'',session:''};},
  computed:{statusText(){return this.health==='unconfigured'?'模型未配置':this.health==='ready'?'服务可用':'接口状态未确认';}},
  mounted(){this.init();},
  methods:{
    async init(){
      const results=await Promise.allSettled([axios.get('/api/ai/health'),axios.get('/api/ai/tools')]);
      if(results[0].status==='fulfilled')this.health=(results[0].value.data.data||{}).status||'unknown';
      if(results[1].status==='fulfilled')this.tools=Array.isArray(results[1].value.data.data)?results[1].value.data.data:[];
      if(results.some(r=>r.status==='rejected'))this.loadError='部分工具状态接口不可用，请确认 Flask 已启动';
    },
    toolLabel(name){const tool=this.tools.find(item=>item.name===name);return tool ? tool.desc.split('，')[0] : name;},
    clearConversation(){this.messages=[];this.session='';this.question='';},
    normalizeSuggestions(d){
      // Only show actual recommendations returned by the AI service, never pre-populate them.
      const candidates=[d.suggestions,d.followUpQuestions,d.follow_up_questions,d.recommendedQuestions,d.quickReplies,d.quick_replies];
      const list=candidates.find(Array.isArray)||[];
      return [...new Set(list.map(item=>typeof item==='string'?item:(item&& (item.text||item.question||item.label))||'').map(x=>String(x).trim()).filter(Boolean))].slice(0,6);
    },
    sendSuggested(text){if(this.busy)return;this.question=text;this.submit();},
    async submit(){
      if(!this.question||this.busy)return;
      const text=this.question;this.question='';this.messages.forEach(m=>{if(m.suggestions)m.suggestions=[];});this.messages.push({role:'user',text});this.busy=true;
      this.scrollMessages();
      try{
        const r=await axios.post('/api/ai/chat',{question:text,session:this.session||null},{timeout:20000});
        const d=r.data.data||{};const response=d.answer||d.reply||d.message||r.data.message;
        this.messages.push({role:'assistant',text:String(response||'服务未返回回答内容'),suggestions:this.normalizeSuggestions(d),toolCalls:d.toolCalls,charts:d.charts});
        if(d.session)this.session=d.session;
      }catch(e){
        const msg=e.response&&e.response.data&&e.response.data.message;
        this.messages.push({role:'assistant',text:msg||'请求失败，请检查网络或 Flask 服务。'});
      }finally{this.busy=false;this.scrollMessages();}
    },
    scrollMessages(){
      this.$nextTick(()=>{const box=this.$refs.messageBox;if(box)box.scrollTop=box.scrollHeight;});
    }
  }
};
</script>
<style scoped>
.chat-layout{display:grid;grid-template-columns:minmax(0,1fr) 245px;gap:18px;align-items:start}
.tool-panel{padding:16px!important}.tool-panel .card-heading{flex-wrap:wrap;gap:8px}.tools-compact{display:flex;flex-wrap:wrap;gap:7px;margin:12px 0}
.tool-chip{font-size:11px;color:#7165be;background:#f3f0ff;padding:6px 9px;border-radius:18px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.reply-suggestions{display:flex;gap:7px;flex-wrap:wrap;margin-top:12px}
.reply-suggestions .suggestion{cursor:pointer;white-space:normal;text-align:left}
@media(max-width:1050px){.chat-layout{grid-template-columns:1fr}.tool-panel{max-width:none}}

.chat-window{display:flex;flex-direction:column;min-height:630px}.chat-messages{flex:1;overflow-y:auto;max-height:420px;padding:12px 2px 18px;display:flex;flex-direction:column;gap:16px}
.chat-bubble{max-width:82%;padding:14px 18px;border-radius:13px;background:#f5f7fc;color:#47516b;font-size:13px;line-height:1.85;align-self:flex-start}
.chat-bubble.user{background:#f0edff;align-self:flex-end}.chat-bubble p{margin:6px 0 0;white-space:pre-wrap;overflow-wrap:anywhere}.speaker{font-size:11px;color:#7668df;font-weight:700}
.suggested{display:flex;flex-wrap:wrap;gap:8px;margin:13px 0}.suggestion{background:#fff;border:1px solid #e1e5f0;border-radius:20px;padding:7px 11px;color:#727f98;font-size:12px}
.chat-compose{border:1px solid #e6e9f2;border-radius:10px;padding:12px}.chat-compose textarea{width:100%;border:0;outline:0;resize:vertical;min-height:70px;color:#47516b}
.compose-footer{display:flex;justify-content:space-between;align-items:center;gap:12px;color:#a0a9bc;font-size:12px}.tool-line{display:flex;align-items:center;gap:11px;border-bottom:1px solid #f0f1f5;padding:13px 2px}
.tool-glyph{display:grid;place-items:center;background:#f0edff;color:#7668df;width:33px;height:33px;border-radius:9px}.tool-line strong{display:block;font-size:13px;color:#404a64}.tool-line small{font-size:11px;color:#9fa9b9}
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

<style scoped>
.heading-status{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
@media(max-width:650px){.chat-window .card-heading{flex-wrap:wrap;gap:9px}}
</style>

<style scoped>
/* Match the smart-tools column to the chat window's full height. */
.chat-page .chat-layout{
  align-items:stretch!important;
}
.chat-page .chat-window,
.chat-page .tool-panel{
  min-height:630px;
  height:100%;
  box-sizing:border-box;
}
.chat-page .tool-panel{
  display:flex;
  flex-direction:column;
}
@media(max-width:1050px){
  .chat-page .chat-layout{align-items:start!important}
  .chat-page .tool-panel{min-height:0;height:auto}
}
</style>

<style scoped>
.chat-bubble { flex-shrink: 0; }
.chat-bubble.has-chart { width: 100%; max-width: 100%; box-sizing: border-box; }
.tool-trace { margin-top: 8px; }
.tool-trace summary { cursor: pointer; }
@media (prefers-reduced-motion: no-preference) {
  .message-enter { animation: message-in 180ms ease-out both; }
  @keyframes message-in {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: translateY(0); }
  }
}
</style>
