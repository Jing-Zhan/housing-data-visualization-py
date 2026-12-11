<template>
  <div id="app" class="workspace-app">
    <aside class="workspace-sidebar" :class="{'sidebar-open':mobileNav}">
      <router-link to="/" class="sidebar-logo" @click.native="mobileNav=false"><img class="sidebar-brand-symbol" src="./assets/housing-logo.png" alt="城市居住数据平台" /></router-link>
      <div class="nav-section-title">WORKSPACE <span>工作空间</span></div>
      <nav class="sidebar-links" aria-label="页面导航">
        <router-link v-for="link in navLinks" :key="link.to" :to="navDestination(link.to)" exact-active-class="sidebar-active" @click.native="mobileNav=false"><span class="nav-icon">{{link.icon}}</span><span>{{link.name}}</span><span class="nav-chevron">›</span></router-link>
      </nav>
      <div class="sidebar-foot"><div class="sidebar-foot-kicker">SYSTEM STATUS</div><div class="sidebar-status"><span class="status-light"></span> 前后端协作环境</div><small>Housing Analytics · v0.1</small></div>
    </aside>
    <div v-if="mobileNav" class="sidebar-backdrop" @click="mobileNav=false"></div>
    <div class="workspace-content"><div class="mobile-nav-trigger"><button type="button" @click="mobileNav=!mobileNav" aria-label="展开页面导航">☰</button></div><Header :theme="theme" @toggle-theme="setTheme(theme==='dark'?'light':'dark')" /><main class="bi-main"><transition name="workspace-view"><router-view /></transition></main></div>
  </div>
</template>
<script>
import Header from './components/Header.vue';
import { BLANK_FILTERS, normalizedQuery, serializeFilters } from './utils/housingFilters';
import './assets/bi-pages.css';
import './assets/dark-theme.css';
import './assets/workspace-theme.css';
import './assets/reference-frame.css';
import './assets/layout-polish.css';
export default {
  name:'App', components:{Header},
  data(){return {theme:'light',mobileNav:false,navLinks:[
    {to:'/',name:'市场总览',icon:'▥'}, {to:'/houses',name:'房源明细',icon:'▤'}, {to:'/regions',name:'区域地图',icon:'◈'},
    {to:'/pred',name:'智能预测',icon:'✧'}, {to:'/ai-chat',name:'AI 智能助手',icon:'◉'},
    {to:'/data-center',name:'数据管理',icon:'▦'}, {to:'/report',name:'报告生成',icon:'▧'},
    {to:'/model-evaluation',name:'模型评估',icon:'◷'}
  ]};},
  created(){
    try{this.theme=window.localStorage.getItem('housing-theme')==='dark'?'dark':'light';}catch(e){this.theme='light';}
    document.documentElement.setAttribute('data-theme',this.theme);
  },
  methods:{
    navDestination(path) {
      const linked=['/','/houses','/regions'];
      if(!linked.includes(path) || !(linked.includes(this.$route.path) || this.$route.path.startsWith('/houses/detail/')))return path;
      const current=normalizedQuery(this.$route.query||{});
      const query=serializeFilters(current);
      return {path,query};
    },
    setTheme(next){
      this.theme=next;
      document.documentElement.setAttribute('data-theme',next);
      try{window.localStorage.setItem('housing-theme',next);}catch(e){}
      window.dispatchEvent(new Event('housing-theme-change'));
    }
  }
};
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

<style>
@media (prefers-reduced-motion: no-preference) {
  .workspace-view-enter-active { transition: opacity 150ms ease-out, transform 150ms ease-out; }
  .workspace-view-enter { opacity: 0; transform: translateY(4px); }
}
@media (prefers-reduced-motion: reduce) {
  .workspace-sidebar, .sidebar-links a { transition: none !important; }
}
</style>
