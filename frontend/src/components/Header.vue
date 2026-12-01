<template>
  <header class="bi-nav">
    <router-link to="/" class="bi-brand">
      <span class="bi-symbol">居</span>
      <span><strong>城市二手房</strong><small>数据分析平台</small></span>
    </router-link>
    <nav aria-label="主要导航">
      <router-link to="/" exact>市场总览</router-link>
      <router-link to="/houses">房源明细</router-link>
      <router-link to="/pred">智能预测</router-link>
      <router-link to="/ai-chat">AI 助手</router-link>
      <router-link to="/data-center">数据管理</router-link>
      <router-link to="/report">报告生成</router-link>
      <router-link to="/regions">区域地图</router-link>
      <router-link to="/model-evaluation">模型评估</router-link>
      <router-link to="/domain">领域配置</router-link>
    </nav>
    <div class="bi-nav-right">
      <span class="bi-workspace"><span class="bi-dot"></span>课程演示环境</span>
      <span class="bi-date">{{ today }}</span>
    </div>
  </header>
</template>
<script>
export default {
  name:'Header',
  data(){return {today:''};},
  mounted(){this.today=new Date().toLocaleDateString('zh-CN',{year:'numeric',month:'2-digit',day:'2-digit'});}
};
</script>
<style scoped>
.bi-nav{position:sticky;top:0;z-index:1000;height:70px;padding:0 clamp(20px,3vw,48px);box-sizing:border-box;display:flex;align-items:center;justify-content:space-between;gap:24px;border-bottom:1px solid #e6eaf1;background:#fff;}
.bi-brand{display:flex;gap:11px;align-items:center;color:#252c45;text-decoration:none;white-space:nowrap}
.bi-symbol{height:36px;width:36px;display:grid;place-items:center;background:#7165dc;border-radius:10px;color:white;font-weight:800;font-size:18px}
.bi-brand strong{display:block;font-size:16px;line-height:1.25}.bi-brand small{display:block;font-size:11px;color:#99a1b6;margin-top:3px}
nav{display:flex;gap:2px;align-items:center;height:100%;overflow-x:auto;scrollbar-width:thin;flex:1;justify-content:center;min-width:0}
nav a{height:100%;padding:0 11px;white-space:nowrap;display:flex;align-items:center;font-size:14px;text-decoration:none;color:#69738b;box-sizing:border-box;border-bottom:3px solid transparent}
nav a.router-link-exact-active{color:#685ad5;border-bottom-color:#7165dc;font-weight:650}
nav a:hover{color:#685ad5}
.bi-nav-right{display:flex;align-items:center;gap:11px;color:#8a94aa;font-size:11px;white-space:nowrap}
.bi-workspace{display:flex;gap:7px;align-items:center}.bi-dot{background:#1cc99d;border-radius:50%;height:7px;width:7px}
@media(max-width:1220px){.bi-nav-right{display:none}.bi-nav{padding:0 18px}nav{justify-content:flex-start}}
@media(max-width:850px){.bi-nav{height:auto;min-height:62px;flex-wrap:wrap;padding:9px 15px 0}.bi-brand{min-height:44px}nav{height:44px;width:100%;flex:1 0 100%;justify-content:flex-start}nav a{padding:0 12px;font-size:12px}}
</style>
