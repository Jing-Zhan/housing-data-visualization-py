<template>
  <article class="section-card config-card">
    <div class="card-heading">
      <h2>模型设置</h2>
      <span class="chip" :class="state.keySet&&state.model?'mint':'gray'">
        {{state.keySet&&state.model?'已配置':'未配置'}}
      </span>
    </div>

    <div v-if="loading" class="mini-note">正在读取配置…</div>

    <template v-else>
      <p class="source-line">
        <span>来源</span>
        <strong>{{sourceLabel}}</strong>
      </p>
      <p v-if="state.keySet" class="source-line">
        <span>当前密钥</span><strong class="mono">{{state.keyHint}}</strong>
      </p>

      <label class="field-stack"><span>接口地址</span>
        <input v-model.trim="form.baseUrl" placeholder="https://api.deepseek.com" autocomplete="off" spellcheck="false">
      </label>
      <label class="field-stack"><span>模型名</span>
        <input v-model.trim="form.model" placeholder="deepseek-flash" autocomplete="off" spellcheck="false">
      </label>
      <label class="field-stack"><span>超时（秒）</span>
        <input v-model.number="form.timeout" type="number" min="10" max="600" step="10">
      </label>
      <label class="field-stack">
        <span>密钥 {{state.keySet?'（留空表示不修改）':''}}</span>
        <input v-model.trim="form.apiKey" type="password" autocomplete="new-password" spellcheck="false"
          :placeholder="state.keySet?('已配置 '+state.keyHint+'，留空则不修改'):'粘贴 API Key'">
      </label>

      <div class="action-row">
        <button class="ui-btn primary" :disabled="saving" @click="save">{{saving?'保存中…':'保存配置'}}</button>
        <button class="ui-btn" :disabled="saving||!state.stored" @click="reset">回落到 .env</button>
      </div>

      <div v-if="message" class="status-note" :class="failed?'error':''">{{message}}</div>

      <p class="security-note">
        密钥只写进后端 <code>instance/agent_config.json</code>（已在 <code>.gitignore</code> 里），
        并以加密形式落盘；页面读到的永远是掩码，拿不回明文，也不会存进浏览器。
        传输层请在部署时用 HTTPS——浏览器端的"加密"保护不了密钥本身，bundle 里有解密逻辑。
      </p>
    </template>
  </article>
</template>

<script>
import {getAgentConfig, saveAgentConfig, clearAgentConfig, apiError} from '../api/operations';

const EMPTY = {baseUrl:'', model:'', timeout:100, keySet:false, keyHint:'', source:'none', stored:false, updatedAt:null};

export default {
  name:'AgentConfig',
  data(){
    return {state:{...EMPTY}, form:{baseUrl:'', model:'', timeout:100, apiKey:''}, loading:false, saving:false, message:'', failed:false};
  },
  computed:{
    sourceLabel(){
      if(this.state.source==='saved')return '页面保存的配置';
      if(this.state.source==='env')return '.env 环境变量';
      return '尚未配置';
    }
  },
  mounted(){this.load();},
  methods:{
    async load(){
      this.loading=true;
      try{
        this.state=await getAgentConfig();
        this.form={baseUrl:this.state.baseUrl||'', model:this.state.model||'',
          timeout:this.state.timeout||100, apiKey:''};
      }catch(e){ this.failed=true; this.message=apiError(e); }
      finally{ this.loading=false; }
    },
    notify(text, failed=false){ this.message=text; this.failed=failed; },
    async save(){
      this.saving=true; this.message='';
      try{
        const payload={baseUrl:this.form.baseUrl, model:this.form.model, timeout:this.form.timeout};
        if(this.form.apiKey)payload.apiKey=this.form.apiKey;
        this.state=await saveAgentConfig(payload);
        this.form.apiKey='';                                    // 提交后立刻从内存里清掉
        this.failed=false;
        this.notify('已保存。密钥只留在后端，页面只显示掩码。');
        this.$emit('changed', this.state);
      }catch(e){ this.notify(apiError(e), true); }
      finally{ this.saving=false; }
    },
    async reset(){
      if(!window.confirm('清除页面保存的配置，回落到 .env 里的设置？'))return;
      this.saving=true; this.message='';
      try{
        this.state=await clearAgentConfig();
        await this.load();
        this.notify('已清除页面配置。');
        this.$emit('changed', this.state);
      }catch(e){ this.notify(apiError(e), true); }
      finally{ this.saving=false; }
    }
  }
};
</script>

<style scoped>
.config-card{padding:16px!important}
.config-card .card-heading{flex-wrap:wrap;gap:8px;margin-bottom:12px}
.config-card .field-stack{margin-bottom:10px;font-size:12px}
.config-card .field-stack input{padding:8px 10px;font-size:12.5px}
.config-card .action-row{margin-top:12px;gap:8px}
.config-card .ui-btn{padding:8px 14px;font-size:12.5px}
.source-line{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:#8b95a9;margin:0 0 8px}
.source-line strong{color:#4b5571;font-weight:600}
.mono{font-family:ui-monospace,Consolas,monospace}
.security-note{margin:12px 0 0;font-size:11px;line-height:1.7;color:#a0a9bb}
.security-note code{background:#f2f1fb;border-radius:4px;padding:1px 4px;color:#6556b9}
</style>
