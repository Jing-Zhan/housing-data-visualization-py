import Vue from 'vue';
import VueRouter from 'vue-router';
import Index from '../views/Index.vue';
import HouseCases from '../views/HouseCases.vue';
import HouseDetail from '../views/HouseDetail.vue';
import HousePrediction from '../views/HousePrediction.vue';
import HousingChat from '../views/HousingChat.vue';
import HousingDataCenter from '../views/HousingDataCenter.vue';
import HousingReports from '../views/HousingReports.vue';
import HousingRegions from '../views/HousingRegions.vue';
import HousingModelEvaluation from '../views/HousingModelEvaluation.vue';
import HousingDomain from '../views/HousingDomain.vue';
Vue.use(VueRouter);
const routes=[
  {path:'/',name:'Index',component:Index,meta:{name:'市场总览'}},
  {path:'/houses',name:'HouseCases',component:HouseCases,meta:{name:'房源明细'}},
  {path:'/houses/detail/:id',name:'HouseDetail',component:HouseDetail,meta:{name:'房源详情'}},
  {path:'/pred',name:'HousePrediction',component:HousePrediction,meta:{name:'智能预测'}},
  {path:'/ai-chat',name:'HousingChat',component:HousingChat,meta:{name:'AI 助手'}},
  {path:'/data-center',name:'HousingDataCenter',component:HousingDataCenter,meta:{name:'数据管理'}},
  {path:'/report',name:'HousingReports',component:HousingReports,meta:{name:'报告生成'}},
  {path:'/regions',name:'HousingRegions',component:HousingRegions,meta:{name:'区域地图'}},
  {path:'/model-evaluation',name:'HousingModelEvaluation',component:HousingModelEvaluation,meta:{name:'模型评估'}},
  {path:'/domain',name:'HousingDomain',component:HousingDomain,meta:{name:'领域配置'}},
  // 兼容旧书签与队友原有代码文件；不删除旧页面文件
  {path:'/tableData',redirect:'/data-center'},
  {path:'/ai-chat-legacy',component:()=>import('../views/AiChat.vue'),meta:{hidden:true}},
  {path:'/report-legacy',component:()=>import('../views/Report.vue'),meta:{hidden:true}},
  {path:'*',redirect:'/'}
];
export default new VueRouter({mode:'history',base:process.env.BASE_URL,routes});
