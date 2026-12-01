<template>
  <div id="app"><Header /><main class="bi-main"><router-view /></main></div>
</template>
<script>
import Header from './components/Header.vue';
import './assets/bi-pages.css';
export default {name:'App',components:{Header}};
</script>
<style>
*{box-sizing:border-box}
html,body{margin:0;padding:0;min-height:100%;background:#f5f6fa;color:#303750;font-family:Inter,"PingFang SC","Microsoft YaHei",system-ui,Arial,sans-serif}
#app{min-height:100vh;background:#f5f6fa}
.bi-main{max-width:1740px;margin:0 auto;padding:28px clamp(18px,3vw,46px) 55px}
button,select,textarea,input{font:inherit}
button{cursor:pointer}
button:disabled{cursor:not-allowed;opacity:.55}
.bi-panel{background:#fff;border:1px solid #e9ebf3;border-radius:8px;box-shadow:0 2px 10px rgba(38,45,80,.025)}
.bi-button{padding:10px 15px;border-radius:8px;border:1px solid #e2e6f0;background:#fff;color:#4d5670;font-size:13px;transition:background .15s}
.bi-button:hover{background:#f3f1ff}
.bi-button.primary{background:#7165dc;border-color:#7165dc;color:#fff}
.bi-button.primary:hover{background:#6054cb}
.bi-field{min-width:0;padding:10px 12px;border-radius:8px;border:1px solid #e2e5ee;background:#fff;color:#3c4560;font-size:13px;outline:none}
.bi-field:focus{border-color:#7165dc}
.bi-muted{color:#8791a8}
.bi-pagehead{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;margin:0 0 23px}
.bi-pagehead h1{font-size:24px;line-height:1.4;font-weight:750;margin:0;color:#29324c}
.bi-pagehead p{font-size:13px;color:#8d97aa;margin:7px 0 0}
.bi-pill{padding:8px 11px;font-size:12px;color:#6d5cc9;background:#f0edff;border-radius:6px}
@media(max-width:760px){.bi-main{padding:20px 14px 40px}.bi-pagehead{align-items:flex-start;flex-direction:column}}
</style>
