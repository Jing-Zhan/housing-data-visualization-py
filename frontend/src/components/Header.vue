<template>
  <header class="workspace-topbar">
    <div class="topbar-path"><span class="topbar-eyebrow">HOUSING INTELLIGENCE</span><span class="topbar-separator">/</span><strong>{{ $route.meta.name || '数据工作台' }}</strong></div>
    <div class="topbar-right"><span class="online-mark"><i></i> 本地工作台</span><span class="topbar-clock">{{ today }}</span><button class="theme-toggle" type="button" :aria-label="theme==='dark'?'切换浅色模式':'切换深色模式'" @click="$emit('toggle-theme')"><span>{{ theme==='dark'?'☀':'☾' }}</span> {{theme==='dark'?'浅色模式':'深色模式'}}</button></div>
  </header>
</template>
<script>
export default {name:'Header',props:{theme:{type:String,default:'light'}},data(){return{today:''}},mounted(){this.today=new Date().toLocaleDateString('zh-CN',{year:'numeric',month:'2-digit',day:'2-digit'})}};
</script>
<style scoped>
.workspace-topbar{height:72px;display:flex;align-items:center;justify-content:space-between;gap:16px;padding:0 clamp(20px,3vw,45px);border-bottom:1px solid var(--shell-line);background:var(--shell-top);color:var(--shell-text)}
.topbar-path,.topbar-right{display:flex;align-items:center;gap:16px;white-space:nowrap}.topbar-path strong{font-size:15px;letter-spacing:.02em}.topbar-eyebrow{font-size:11px;color:var(--shell-muted);letter-spacing:.13em;font-weight:700}.topbar-separator{color:var(--shell-muted)}.topbar-right{font-size:12px;color:var(--shell-muted)}.online-mark{display:flex;align-items:center;gap:7px}.online-mark i{width:7px;height:7px;background:#46c9af;border-radius:50%}.theme-toggle{display:flex;align-items:center;gap:9px;padding:9px 14px;border-radius:9px;background:var(--shell-inset);border:1px solid var(--shell-line);color:var(--shell-text);font-size:12px}.theme-toggle span{font-size:18px;line-height:1}.theme-toggle:hover{border-color:var(--shell-accent)}
@media(max-width:800px){.workspace-topbar{height:60px;padding:0 14px}.topbar-eyebrow,.topbar-separator,.topbar-clock,.online-mark{display:none}.topbar-right{gap:5px}}
</style>
