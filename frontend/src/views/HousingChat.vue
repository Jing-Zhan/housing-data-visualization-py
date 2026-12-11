<template>
  <section class="page-shell chat-page">
    <div class="chat-layout">
      <article class="section-card chat-window">
        <div class="card-heading">
          <h2>对话工作台</h2>
          <div class="heading-status">
            <span class="bi-pill">{{statusText}}</span>
            <button class="ui-btn" :disabled="busy" @click="newConversation">新建对话</button>
          </div>
        </div>

        <div class="chat-messages" ref="messageBox" aria-live="polite">
          <div class="chat-bubble assistant">
            <span class="speaker">住房数据助手</span>
            <div class="md">你好！可以问房源数量、区域分布、挂牌价格，也可以让我按区域统计并画图。
              回答是流式输出的，对话会自动存库，刷新或重启后还能从右侧「历史会话」找回。</div>
          </div>

          <div v-for="(m,i) in messages" :key="i" class="chat-bubble message-enter"
            :class="[m.role, {'has-chart': m.charts && m.charts.length, 'is-error': m.error}]">
            <span class="speaker">{{m.role==='user'?'你':'住房数据助手'}}</span>

            <p v-if="m.role==='user'">{{m.text}}</p>

            <template v-else>
              <div v-if="!m.text && m.thinking" class="thinking">
                <i></i>模型思考中… 已推理 {{num(m.thinking)}} 字
              </div>
              <div v-if="!m.text && !m.thinking && m.streaming && !(m.toolCalls && m.toolCalls.length)"
                class="thinking"><i></i>正在连接模型…</div>

              <div v-if="m.text" class="md" v-html="renderMarkdown(m.text)"></div>
              <span v-if="m.streaming && m.text" class="caret" aria-hidden="true"></span>

              <details v-if="m.toolCalls && m.toolCalls.length" class="tool-trace" :open="m.streaming">
                <summary>{{m.streaming?'正在调用工具':'查看'}} {{m.toolCalls.length}} 步工具调用</summary>
                <ol><li v-for="(call, index) in m.toolCalls" :key="index" :class="call.status">
                  {{toolLabel(call.name)}} · {{call.status === 'ok' ? '完成' : '失败'}} · {{call.durationMs}} ms
                </li></ol>
              </details>

              <div v-if="m.error" class="chat-error">{{m.error}}</div>
              <AgentChart v-for="(chart, index) in m.charts" :key="index" :chart="chart" />

              <div v-if="m.role==='assistant' && i===messages.length-1 && m.suggestions && m.suggestions.length && !busy"
                class="reply-suggestions" aria-label="AI 推荐追问">
                <button v-for="(q,j) in m.suggestions" :key="j" type="button" class="suggestion" @click="sendSuggested(q)">{{q}}</button>
              </div>
            </template>
          </div>
        </div>

        <form class="chat-compose" @submit.prevent="submit">
          <textarea v-model.trim="question" maxlength="2000" rows="3" :disabled="busy"
            :placeholder="ready?'输入你的问题，例如：朝阳区有多少套二手房？':'请先在右侧「模型设置」里配置接口地址、模型名与密钥'"></textarea>
          <div class="compose-footer">
            <small>Ctrl + Enter 发送 · 流式输出 · 对话已落库</small>
            <button class="ui-btn primary" :disabled="busy||!question||!ready" type="submit">{{busy?'生成中…':'发送问题'}}</button>
          </div>
        </form>
      </article>

      <aside class="chat-side">
        <AgentConfig @changed="onConfigChanged" />

        <article class="section-card sessions-card">
          <div class="card-heading"><h2>历史会话</h2><span class="chip gray">{{sessions.length}}</span></div>
          <div v-if="sessionError" class="status-note warn">{{sessionError}}</div>
          <ul class="session-list">
            <li v-for="item in sessions" :key="item.id" :class="{active:item.id===session}">
              <button class="session-open" :disabled="busy" @click="openSession(item.id)">
                <strong>{{item.title || '未命名会话'}}</strong>
                <small>{{item.message_count}} 条 · {{String(item.updated_at).slice(5,16)}}</small>
              </button>
              <button class="session-del" :disabled="busy" title="删除这个会话" @click="removeSession(item)">×</button>
            </li>
            <li v-if="!sessions.length" class="mini-note">还没有历史会话，问一个问题就会自动建一条。</li>
          </ul>
        </article>

        <article class="section-card tool-panel">
          <div class="card-heading"><h2>智能工具</h2><span class="chip gray">{{tools.length}} 项</span></div>
          <div v-if="loadError" class="status-note warn">{{loadError}}</div>
          <div class="tools-compact">
            <span v-for="t in tools" :key="t.name" class="tool-chip" :title="t.desc||t.name">{{t.desc||t.name}}</span>
            <span v-if="!tools.length" class="mini-note">尚无可用工具</span>
          </div>
        </article>
      </aside>
    </div>
  </section>
</template>

<script>
import axios from 'axios';
import AgentChart from '../components/AgentChart.vue';
import AgentConfig from '../components/AgentConfig.vue';
import { renderMarkdown } from '../utils/markdown';
import {getChatSessions, getChatSession, deleteChatSession, apiError} from '../api/operations';

const LAST_SESSION = 'housing_chat_session';

export default {
  name:'HousingChat',
  components:{AgentChart, AgentConfig},
  data(){
    return {
      question:'',messages:[],busy:false,tools:[],health:'',loadError:'',session:'',
      sessions:[],sessionError:''
    };
  },
  computed:{
    ready(){ return this.health==='ready'; },
    statusText(){
      if(this.health==='unconfigured')return '模型未配置';
      if(this.health==='ready')return '服务可用';
      return '接口状态未确认';
    }
  },
  async mounted(){
    await Promise.all([this.loadHealth(), this.loadSessions()]);
    await this.restoreSession();
  },
  methods:{
    renderMarkdown,
    num(v){return Number(v||0).toLocaleString('zh-CN');},
    toolLabel(name){const tool=this.tools.find(item=>item.name===name);return tool ? tool.desc.split('，')[0] : name;},

    async loadHealth(){
      const results=await Promise.allSettled([axios.get('/api/ai/health'),axios.get('/api/ai/tools')]);
      if(results[0].status==='fulfilled')this.health=(results[0].value.data.data||{}).status||'unknown';
      if(results[1].status==='fulfilled')this.tools=Array.isArray(results[1].value.data.data)?results[1].value.data.data:[];
      if(results.some(r=>r.status==='rejected'))this.loadError='部分接口不可用，请确认 Flask 已启动';
    },
    onConfigChanged(){ this.loadHealth(); },

    async loadSessions(){
      try{
        const data=await getChatSessions({limit:20});
        this.sessions=Array.isArray(data.items)?data.items:[];
        this.sessionError='';
      }catch(e){ this.sessionError=apiError(e); }
    },
    async restoreSession(){
      const last=window.localStorage.getItem(LAST_SESSION);
      if(!last)return;
      if(!this.sessions.some(item=>item.id===last)){ window.localStorage.removeItem(LAST_SESSION); return; }
      await this.openSession(last);
    },
    rememberSession(id){
      if(id)window.localStorage.setItem(LAST_SESSION,id);
      else window.localStorage.removeItem(LAST_SESSION);
    },

    async openSession(id){
      if(this.busy||id===this.session)return;
      try{
        const data=await getChatSession(id);
        this.session=id;
        this.rememberSession(id);
        this.messages=(data.messages||[]).map(row=>({
          role:row.role,
          text:row.content,
          toolCalls:(row.meta&&row.meta.toolCalls)||[],
          charts:(row.meta&&row.meta.charts)||[],
          suggestions:[]
        }));
        this.sessionError='';
        this.scrollMessages(true);
      }catch(e){ this.sessionError=apiError(e); }
    },

    async removeSession(item){
      if(this.busy)return;
      if(!window.confirm(`删除会话「${item.title||'未命名会话'}」？消息会一起删掉。`))return;
      try{
        await deleteChatSession(item.id);
        if(this.session===item.id)this.newConversation();
        await this.loadSessions();
      }catch(e){ this.sessionError=apiError(e); }
    },

    newConversation(){
      if(this.busy)return;
      this.session='';this.messages=[];this.question='';this.rememberSession('');
    },
    normalizeSuggestions(d){
      const candidates=[d.suggestions,d.followUpQuestions,d.follow_up_questions,d.recommendedQuestions,d.quickReplies,d.quick_replies];
      const list=candidates.find(Array.isArray)||[];
      return [...new Set(list.map(item=>typeof item==='string'?item:(item&&(item.text||item.question||item.label))||'')
        .map(x=>String(x).trim()).filter(Boolean))].slice(0,6);
    },
    sendSuggested(text){if(this.busy)return;this.question=text;this.submit();},

    async submit(){
      if(!this.question||this.busy)return;
      const text=this.question;
      this.question='';this.busy=true;
      this.messages.forEach(m=>{if(m.suggestions)m.suggestions=[];});
      this.messages.push({role:'user',text});
      const reply={role:'assistant',text:'',toolCalls:[],charts:[],suggestions:[],thinking:0,streaming:true,error:''};
      this.messages.push(reply);
      this.scrollMessages(true);
      try{ await this.stream(text,reply); }
      catch(e){ reply.error=e.message||'请求失败，请检查网络或 Flask 服务。'; }
      finally{
        reply.streaming=false;reply.thinking=0;this.busy=false;
        this.rememberSession(this.session);
        this.loadSessions();
        this.scrollMessages(true);
      }
    },

    async stream(question, reply){
      const response=await fetch('/api/ai/chat/stream',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({question,session:this.session||null})
      });
      if(!response.ok){
        const body=await response.json().catch(()=>null);
        throw new Error((body&&body.message)||('请求失败 HTTP '+response.status));
      }
      if(!response.body) throw new Error('当前浏览器不支持流式读取，请更换浏览器');
      const reader=response.body.getReader();
      const decoder=new TextDecoder('utf-8');
      let buffer='';
      for(;;){
        const {done,value}=await reader.read();
        if(done)break;
        buffer+=decoder.decode(value,{stream:true});
        const chunks=buffer.split('\n\n');
        buffer=chunks.pop();
        for(const chunk of chunks){
          const line=chunk.split('\n').find(row=>row.startsWith('data:'));
          if(!line)continue;
          try{ this.handleEvent(JSON.parse(line.slice(5)),reply); }
          catch(e){ console.warn('无法解析的流式事件',line); }
        }
      }
    },

    handleEvent(event, reply){
      const data=event.data||{};
      if(data.session && !this.session){ this.session=data.session; }
      if(event.event==='delta')reply.text+=data.text||'';
      else if(event.event==='reset')reply.text='';
      else if(event.event==='thinking')reply.thinking=data.chars||0;
      else if(event.event==='tool'){
        reply.toolCalls.push(data);
        if(data.status==='error')reply.error='工具 '+data.name+' 失败：'+((data.result&&data.result.error)||'参数不合法');
      }
      else if(event.event==='done'){
        reply.text=data.answer||reply.text;
        reply.toolCalls=data.toolCalls||reply.toolCalls;
        reply.charts=data.charts||[];
        reply.suggestions=this.normalizeSuggestions(data);
        if(data.session)this.session=data.session;
      }
      else if(event.event==='error')reply.error=data.message||'模型返回错误';
      this.scrollMessages();
    },

    scrollMessages(force){
      const now=Date.now();
      if(!force && now-(this._scrolledAt||0)<80)return;
      this._scrolledAt=now;
      this.$nextTick(()=>{const box=this.$refs.messageBox;if(box)box.scrollTop=box.scrollHeight;});
    }
  }
};
</script>

<style scoped>
.chat-layout{display:grid;grid-template-columns:minmax(0,1fr) 278px;gap:18px;align-items:start}
.chat-side{display:flex;flex-direction:column;gap:14px;min-width:0}

.sessions-card{padding:16px!important}
.sessions-card .card-heading{margin-bottom:10px;flex-wrap:wrap;gap:8px}
.session-list{list-style:none;margin:0;padding:0;max-height:230px;overflow:auto;display:flex;flex-direction:column;gap:4px}
.session-list li{display:flex;align-items:stretch;gap:4px;border-radius:8px}
.session-list li.active{background:#f3f0ff}
.session-open{flex:1;min-width:0;text-align:left;border:0;background:none;padding:7px 8px;border-radius:8px;cursor:pointer;color:#4f5a74}
.session-open:hover{background:#f5f6fb}
.session-open strong{display:block;font-size:12.5px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.session-open small{display:block;font-size:11px;color:#9aa4b7;margin-top:2px}
.session-del{flex:none;width:26px;border:0;background:none;color:#b9c0ce;font-size:17px;line-height:1;cursor:pointer;border-radius:6px}
.session-del:hover{background:#fff0f1;color:#b05668}

.tool-panel{padding:16px!important}
.tool-panel .card-heading{flex-wrap:wrap;gap:8px}
.tools-compact{display:flex;flex-wrap:wrap;gap:7px;margin:10px 0 0}
.tool-chip{font-size:11px;color:#7165be;background:#f3f0ff;padding:6px 9px;border-radius:18px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.reply-suggestions{display:flex;gap:7px;flex-wrap:wrap;margin-top:12px}
.reply-suggestions .suggestion{cursor:pointer;white-space:normal;text-align:left}

.chat-window{display:flex;flex-direction:column;min-height:700px}
.chat-messages{flex:1;overflow-y:auto;max-height:460px;padding:12px 2px 18px;display:flex;flex-direction:column;gap:16px}
.chat-bubble{max-width:82%;padding:14px 18px;border-radius:13px;background:#f5f7fc;color:#47516b;font-size:13px;line-height:1.85;align-self:flex-start;flex-shrink:0}
.chat-bubble.user{background:#f0edff;align-self:flex-end}
.chat-bubble p{margin:6px 0 0;white-space:pre-wrap;overflow-wrap:anywhere}
.chat-bubble.is-error{background:#fff5f6}
.speaker{font-size:11px;color:#7668df;font-weight:700}

.thinking{display:flex;align-items:center;gap:8px;margin:8px 0 0;color:#8a93a8;font-size:12.5px}
.thinking i{width:8px;height:8px;border-radius:50%;background:#7668df;animation:pulse 1.2s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:.25;transform:scale(.8)}50%{opacity:1;transform:scale(1.15)}}
.caret{display:inline-block;width:7px;height:15px;margin-left:2px;vertical-align:-2px;background:#7668df;animation:blink 1s step-end infinite}
@keyframes blink{50%{opacity:0}}
.chat-error{margin-top:10px;padding:9px 12px;border-radius:8px;background:#fff0f1;color:#ab5363;font-size:12.5px}

.tool-trace{margin-top:10px;font-size:12.5px;color:#6b7690}
.tool-trace summary{cursor:pointer}
.tool-trace ol{margin:7px 0 0;padding-left:20px}
.tool-trace li{padding:2px 0}
.tool-trace li.error{color:#b05668}

.chat-compose{border:1px solid #e6e9f2;border-radius:10px;padding:12px}
.chat-compose textarea{width:100%;border:0;outline:0;resize:vertical;min-height:70px;color:#47516b}
.compose-footer{display:flex;justify-content:space-between;align-items:center;gap:12px;color:#a0a9bc;font-size:12px}

.md{margin-top:6px;overflow-wrap:anywhere;overflow-x:auto}
.md > :first-child{margin-top:0}
.md h1,.md h2,.md h3,.md h4{font-size:14px;color:#3c4560;margin:14px 0 7px;line-height:1.5}
.md h3,.md h4{font-size:13px}
.md p{margin:7px 0;white-space:normal}
.md ul,.md ol{margin:7px 0;padding-left:20px}
.md li{margin:3px 0}
.md strong{color:#3b4460}
.md code{background:#eceafd;color:#5b4fc4;padding:1px 5px;border-radius:4px;font-size:12px}
.md pre{background:#f4f4fb;border-radius:8px;padding:10px 12px;overflow-x:auto;margin:9px 0}
.md pre code{background:none;padding:0;color:#3f4762}
.md table{border-collapse:collapse;margin:10px 0;font-size:12.5px;min-width:100%}
.md th,.md td{border:1px solid #e3e7f1;padding:6px 9px;text-align:left;white-space:nowrap}
.md th{background:#f7f8fc;color:#6c7790;font-weight:650}
.md blockquote{margin:9px 0;padding:6px 12px;border-left:3px solid #d9d4f8;color:#7b849b;background:#fafaff}
.md a{color:#6254c4;text-decoration:underline}
.md .md-image{color:#98a2b4;font-size:12px}
.md hr{border:0;border-top:1px solid #eceff6;margin:12px 0}

.heading-status{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
@media(max-width:1100px){.chat-layout{grid-template-columns:1fr}.chat-window{min-height:0}}
@media(max-width:650px){.chat-window .card-heading{flex-wrap:wrap;gap:9px}}
@media(prefers-reduced-motion:no-preference){
  .message-enter{animation:message-in 180ms ease-out both}
  @keyframes message-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}
}
.chat-bubble.has-chart{width:100%;max-width:100%;box-sizing:border-box}
</style>
