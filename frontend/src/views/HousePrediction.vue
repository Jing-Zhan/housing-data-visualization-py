<template>
  <main class="prediction-page">
    <header class="page-heading">
      <div>
        <div class="eyebrow">HOUSING INTELLIGENCE / TEXT CLASSIFICATION</div>
        <h2>房源智能预测</h2>
        <p>输入二手房标题和描述，调用团队的模型接口预测户型或价格档位。</p>
      </div>
      <div class="model-state">
        <i :class="modelReady ? 'online' : 'offline'"></i>
        {{ modelReady ? '模型已就绪' : modelLoading ? '查询模型状态中' : '模型尚未就绪' }}
      </div>
    </header>
    <section class="overview">
      <article><span>模型状态</span><strong>{{ modelReady ? '可调用' : '待接入' }}</strong><small>{{ modelStatus }}</small></article>
      <article><span>本次输入长度</span><strong>{{ content.trim().length }}</strong><small>字符</small></article>
      <article><span>预测结果</span><strong>{{ prediction ? '已返回' : '暂无' }}</strong><small>仅展示后端真实响应</small></article>
    </section>
    <div class="content-grid">
      <section class="panel">
        <div class="panel-header"><h3>输入房源信息</h3><span>文字分类</span></div>
        <label for="house-description">房源标题与描述</label>
        <textarea id="house-description" v-model="content" maxlength="2000"
          placeholder="例如：朝阳区，南北通透两室一厅，建筑面积89平方米，精装修，近地铁，满五唯一……"
          :disabled="busy"></textarea>
        <div class="input-bottom"><small>建议描述户型、区域、面积、装修、交通等信息</small><small>{{ content.length }}/2000</small></div>
        <div class="actions">
          <button class="primary" :disabled="busy || !content.trim()" @click="submitPredict">
            {{ busy ? '正在请求…' : '开始预测' }}
          </button>
          <button class="secondary" :disabled="busy" @click="resetForm">清空</button>
          <button class="secondary" :disabled="modelLoading" @click="checkModel">刷新模型状态</button>
        </div>
        <p class="explain">请求接口：<code>POST /api/ai/predict</code>，请求体字段为 <code>content</code>。模型计算由其他组员负责，本页只负责调用和展示。</p>
      </section>
      <section class="panel result-panel">
        <div class="panel-header"><h3>预测结果</h3><span>接口响应</span></div>
        <div v-if="busy" class="result-placeholder"><div class="spinner"></div><strong>正在请求后端</strong><p>等待模型服务返回结果</p></div>
        <div v-else-if="notice" class="result-placeholder">
          <span class="notice-icon">!</span>
          <strong>{{ noticeTitle }}</strong>
          <p>{{ notice }}</p>
          <small v-if="serverCode">HTTP 状态码：{{ serverCode }}</small>
        </div>
        <div v-else-if="prediction" class="prediction-output">
          <span class="hint">模型预测标签</span>
          <strong class="prediction-label">{{ prediction.label }}</strong>
          <div class="confidence">
            <span>置信度</span><strong>{{ prediction.confidence === null ? '后端未提供' : Math.round(prediction.confidence * 100) + '%' }}</strong>
          </div>
          <div v-if="prediction.confidence !== null" class="progress">
            <div :style="{ width: Math.round(prediction.confidence * 100) + '%' }"></div>
          </div>
          <p v-if="prediction.model" class="explain">模型：{{ prediction.model }}</p>
          <p class="explain">仅显示接口返回内容，不代表房屋真实价格或估值建议。</p>
        </div>
        <div v-else class="result-placeholder">
          <span class="empty-icon">⌂</span><strong>等待预测</strong>
          <p>输入房源描述后点击“开始预测”。模型未接入时，会明确显示服务状态。</p>
        </div>
      </section>
    </div>
  </main>
</template>

<script>
import axios from 'axios';

export default {
  name: 'HousePrediction',
  data() {
    return {
      content: '',
      busy: false,
      modelLoading: false,
      modelReady: false,
      modelStatus: '尚未检查',
      prediction: null,
      notice: '',
      noticeTitle: '',
      serverCode: null
    };
  },
  mounted() { this.checkModel(); },
  methods: {
    resetForm() {
      this.content = '';
      this.prediction = null;
      this.notice = '';
      this.noticeTitle = '';
      this.serverCode = null;
    },
    async checkModel() {
      this.modelLoading = true;
      try {
        const response = await axios.get('/api/ai/model', { timeout: 10000 });
        const data = (response.data && response.data.data) || {};
        this.modelStatus = data.status === 'not_trained' ? '尚未训练 / 接入模型' : (data.status || '状态未知');
        this.modelReady = ['ready', 'trained', 'available', 'online'].includes(String(data.status || '').toLowerCase());
      } catch (error) {
        this.modelStatus = '接口不可用';
        this.modelReady = false;
      } finally {
        this.modelLoading = false;
      }
    },
    parsePrediction(responseData) {
      const data = responseData && responseData.data;
      if (!data || typeof data !== 'object') return null;
      const rawLabel = data.label !== undefined ? data.label :
        data.prediction !== undefined ? data.prediction : data.category;
      if (rawLabel === undefined || rawLabel === null || String(rawLabel).trim() === '') return null;
      const rawConfidence = data.confidence !== undefined ? data.confidence : data.probability;
      let confidence = rawConfidence === undefined || rawConfidence === null ? null : Number(rawConfidence);
      if (confidence !== null && !Number.isFinite(confidence)) confidence = null;
      if (confidence !== null && confidence > 1 && confidence <= 100) confidence /= 100;
      if (confidence !== null && (confidence < 0 || confidence > 1)) confidence = null;
      return { label: String(rawLabel), confidence, model: data.model || data.modelVersion || '' };
    },
    async submitPredict() {
      const value = this.content.trim();
      if (!value || this.busy) return;
      this.busy = true;
      this.prediction = null;
      this.notice = '';
      this.serverCode = null;
      try {
        const response = await axios.post('/api/ai/predict', { content: value }, { timeout: 20000 });
        const result = this.parsePrediction(response.data);
        if (!result) {
          this.noticeTitle = '接口已响应，但未返回预测标签';
          this.notice = '需要和模型负责人确认返回字段（如 label、confidence）。';
          return;
        }
        this.prediction = result;
      } catch (error) {
        this.serverCode = error.response ? error.response.status : null;
        if (this.serverCode === 501) {
          this.noticeTitle = '模型服务尚未接入';
          this.notice = (error.response.data && error.response.data.message) || '后端预测接口已存在，但模型还没有实现。';
        } else if (this.serverCode === 404) {
          this.noticeTitle = '预测接口不存在';
          this.notice = '请检查前端 /api 代理配置和后端 /api/ai/predict 路由。';
        } else {
          this.noticeTitle = '预测请求失败';
          this.notice = (error.response && error.response.data && error.response.data.message) ||
            error.message || '无法连接后端';
        }
      } finally {
        this.busy = false;
      }
    }
  }
};
</script>

<style scoped>
.prediction-page{min-height:calc(100vh - 110px);padding:28px 40px 50px;color:#e5f0ff;font-family:"Microsoft YaHei",Arial,sans-serif}
.page-heading{display:flex;justify-content:space-between;align-items:center;gap:20px;margin-bottom:23px}
.eyebrow{font-size:11px;letter-spacing:2.2px;color:#51d3d3;font-weight:bold}
.page-heading h2{margin:8px 0;font-size:28px}.page-heading p{font-size:13px;color:#9db8d6;margin:0}
.model-state{border:1px solid #375775;background:#0e2a49;border-radius:9px;padding:10px 14px;font-size:12px;white-space:nowrap}
.model-state i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:8px}
.model-state .offline{background:#dfa65a}.model-state .online{background:#46d5a2}
.overview{display:grid;grid-template-columns:repeat(3,1fr);gap:15px;margin-bottom:20px}
.overview article,.panel{background:linear-gradient(135deg,#102e50,#081c36);border:1px solid #294e70;border-radius:13px;box-shadow:0 12px 28px #02102133}
.overview article{padding:17px 22px;display:flex;flex-direction:column;gap:6px}.overview span,.overview small{color:#93b1ce;font-size:12px}.overview strong{font-size:23px}
.content-grid{display:grid;grid-template-columns:1.15fr 1fr;gap:18px}.panel{padding:24px;min-height:365px}
.panel-header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #284968;padding-bottom:16px;margin-bottom:20px}
.panel-header h3{font-size:17px;margin:0}.panel-header span{font-size:11px;color:#71bdc8}
.panel label{display:block;font-size:13px;color:#bad1e7;margin-bottom:10px}
textarea{width:100%;min-height:168px;resize:vertical;box-sizing:border-box;border:1px solid #3b5d7b;border-radius:9px;padding:15px;background:#0a2442;color:#f2f7ff;line-height:1.8;font:13px "Microsoft YaHei",sans-serif;outline:none}
textarea:focus{border-color:#62c8d5}.input-bottom{display:flex;justify-content:space-between;gap:10px;margin-top:9px;color:#8caac6;font-size:11px}
.actions{display:flex;flex-wrap:wrap;gap:10px;margin:23px 0}
button{border-radius:8px;padding:10px 20px;border:1px solid #426584;cursor:pointer;font-size:13px}
button.primary{background:#176e91;border-color:#39bdd0;color:white;font-weight:bold}
button.secondary{background:#173552;color:#daeafa}button:disabled{opacity:.45;cursor:not-allowed}
.explain{color:#8fa9c6;font-size:12px;line-height:1.8;word-break:break-word}
code{color:#84d8e5}
.result-placeholder{min-height:245px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:12px}
.result-placeholder strong{font-size:19px}.result-placeholder p{font-size:13px;line-height:1.8;color:#9db6d0;max-width:315px;margin:0}
.result-placeholder small{color:#6e92b5}.notice-icon,.empty-icon{height:65px;width:65px;border-radius:50%;display:grid;place-items:center;font-size:36px;color:#6ccdda;background:#123b58;border:1px solid #356883}
.notice-icon{color:#f6bc77}.spinner{width:32px;height:32px;border:3px solid #30516b;border-top-color:#5fd2d7;border-radius:50%;animation:spin 1s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}@media(prefers-reduced-motion:reduce){.spinner{animation:none}}
.prediction-output{display:flex;flex-direction:column;gap:14px}.hint,.confidence{color:#92aecb;font-size:13px}
.prediction-label{font-size:31px;color:#67ded6;margin:16px 0}
.confidence{display:flex;justify-content:space-between}.confidence strong{color:#e2f2ff}
.progress{height:8px;border-radius:8px;background:#25445e;overflow:hidden}.progress div{height:100%;background:#4cc9c1}
@media(max-width:900px){.content-grid{grid-template-columns:1fr}.prediction-page{padding:20px}.overview{grid-template-columns:1fr 1fr}}
</style>
