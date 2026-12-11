<template>
  <section class="page-shell prediction">
    <!-- 训练数据：指标算在哪一批数据上，这里必须写清楚 -->
    <div class="dataset-bar">
      <div class="dataset-switch" role="group" aria-label="训练数据">
        <button type="button" class="ui-btn" :aria-pressed="dataset==='online'" @click="setDataset('online')">在线采集</button>
        <button type="button" class="ui-btn" :aria-pressed="dataset==='history'" @click="setDataset('history')">历史成交</button>
      </div>
      <p class="dataset-meta" v-if="catalogue">
        <span class="chip mint">{{catalogue.datasetLabel}}</span>
        样本 <strong>{{num(catalogue.samples)}}</strong> 条 · 源记录 <strong>{{num(catalogue.sourceRows)}}</strong> 条
        · 快照 <code>{{(catalogue.revision||'').slice(0,8)}}</code> · {{catalogue.folds}} 折交叉验证
      </p>
    </div>
    <p class="dataset-hint" v-if="catalogue && !catalogue.districts.length">
      这份数据的「区域」只到商圈（每类平均一两条，不足以做特征），所以价格模型只靠面积、户型、装修等在解释，
      指标偏低是数据决定的，不是算法问题。切到「历史成交」可以看带 13 个区县的模型。
    </p>
    <p class="dataset-hint" v-else-if="catalogue">
      这份数据有 {{catalogue.districts.length}} 个区县可作区域特征，价格模型的主要解释力来自地段。
    </p>

    <div v-if="loading" class="status-note">正在读取模型列表并跑交叉验证…</div>
    <div v-else-if="loadError" class="status-note error">{{loadError}}</div>

    <!-- 模型列表 -->
    <div v-if="catalogue" class="model-grid">
      <button v-for="m in catalogue.models" :key="m.id" type="button" class="model-card"
        :class="{chosen:m.id===modelId, off:!usable(m)}" :disabled="!usable(m)" @click="choose(m)">
        <span class="model-top">
          <span class="model-kind" :class="m.task">{{m.task==='regression'?'回归':'分类'}}</span>
          <span class="model-score">{{score(m)}}</span>
        </span>
        <strong>{{m.name}}</strong>
        <p>{{m.description}}</p>
        <span class="model-foot">{{surface(m)}}</span>
      </button>
    </div>

    <div class="two-col work-row" v-if="model">
      <!-- 输入 -->
      <article class="section-card">
        <div class="card-heading"><h2>输入特征</h2><span class="chip">{{model.name}}</span></div>
        <div class="form-grid">
          <label v-for="field in model.inputs" :key="field.key" class="field-stack"
            :class="{wide:field.type==='textarea'}">
            <span>{{field.label}} <small v-if="field.unit">（{{field.unit}}）</small></span>
            <textarea v-if="field.type==='textarea'" v-model="inputs[field.key]" :disabled="busy"
              maxlength="2000" :placeholder="field.placeholder"></textarea>
            <input v-else-if="field.type==='number'" v-model.number="inputs[field.key]" type="number"
              :min="field.min" :max="field.max" :step="field.step" :disabled="busy">
            <select v-else v-model="inputs[field.key]" :disabled="busy">
              <option v-for="option in field.options" :key="option.value" :value="option.value">{{option.label}}</option>
            </select>
          </label>
        </div>
        <div class="action-row">
          <button class="ui-btn primary" :disabled="busy" @click="run">{{busy?'预测中…':'开始预测'}}</button>
          <button class="ui-btn" :disabled="busy" @click="resetInputs">恢复默认值</button>
        </div>
        <div v-if="error" class="status-note error">{{error}}</div>
      </article>

      <!-- 结果 -->
      <article class="section-card">
        <div class="card-heading"><h2>预测结果</h2><span class="chip gray">{{label(model.task)}}</span></div>
        <div v-if="!result" class="empty-illustration">
          <span class="empty-icon">◎</span><strong>还没有预测结果</strong>
          <p class="mini-note">左侧填好特征后点击"开始预测"，过程与依据会显示在下方。</p>
        </div>
        <template v-else>
          <div v-if="result.value!==undefined" class="result-value">
            <strong>{{result.value}}</strong><small>{{model.unit}}</small>
          </div>
          <div v-else class="result-value">
            <strong class="text">{{result.label}}</strong><small>置信度 {{percent(result.confidence)}}</small>
          </div>
          <div v-if="result.low!==undefined" class="result-range">
            交叉验证误差（RMSE {{payload.metrics.rmse}} {{model.unit}}）区间：
            <strong>{{result.low}} ~ {{result.high}} {{model.unit}}</strong>
          </div>
          <div v-else class="result-range">次优档位：<strong>{{runnerUp}}</strong></div>
          <dl class="result-meta">
            <template v-for="item in resultSummary">
              <dt :key="item.k">{{item.k}}</dt><dd :key="item.k+'-v'">{{item.v}}</dd>
            </template>
          </dl>
        </template>
      </article>
    </div>

    <!-- 预测过程 -->
    <article class="section-card process-row" v-if="payload">
      <div class="card-heading"><h2>预测过程</h2><span class="chip gray">{{processTitle}}</span></div>

      <template v-if="payload.process.kind==='regression'">
        <div class="chart-grid">
          <figure><figcaption>真实总价 × 交叉验证预测值</figcaption>
            <div ref="chartParity" class="chart" role="img" aria-label="真实值与折外预测值散点"></div>
            <p class="mini-note">点贴对角线说明预测准；样本 {{payload.samples}} 条，图上等距抽样。</p>
          </figure>
          <figure><figcaption>面积 — 总价响应曲线</figcaption>
            <div ref="chartCurve" class="chart" role="img" aria-label="固定其他特征时的面积价格曲线"></div>
            <p class="mini-note">其余特征固定为你填的取值，只有面积在变；红点是本次输入。</p>
          </figure>
        </div>

        <div v-if="payload.process.contributions.length" class="block">
          <h3>每项特征贡献了多少 {{model.unit}}</h3>
          <ul class="contrib">
            <li v-for="item in payload.process.contributions" :key="item.key">
              <span class="contrib-label">{{item.label}}</span>
              <span class="contrib-bar" :style="contribStyle(item.effect)"></span>
              <span class="contrib-value">{{item.effect>0?'+':''}}{{item.effect}}</span>
              <small>{{item.coefficient}} × {{item.value}}</small>
            </li>
          </ul>
        </div>

        <details v-if="payload.process.rules.length" class="block">
          <summary>{{payload.process.rules.length}} 条树规则（叶子均价即预测口径）</summary>
          <div class="table-wrapper"><table class="data-table">
            <thead><tr><th>条件</th><th>样本数</th><th>覆盖样本均价（{{model.unit}}）</th></tr></thead>
            <tbody><tr v-for="(rule,i) in payload.process.rules" :key="i">
              <td>{{rule.rule}}</td><td>{{rule.samples}}</td><td>{{rule.value}}</td>
            </tr></tbody>
          </table></div>
        </details>
      </template>

      <template v-else>
        <div class="chart-grid">
          <figure><figcaption>各类别概率</figcaption>
            <div ref="chartProba" class="chart" role="img" aria-label="分类概率条形图"></div>
          </figure>
          <figure v-if="payload.process.evidence && payload.process.evidence.length"><figcaption>起作用的字符片段</figcaption>
            <ul class="evidence">
              <li v-for="item in payload.process.evidence" :key="item.gram">
                <code>{{item.gram}}</code><span class="bar" :style="{width:evidenceWidth(item)}"></span>
              </li>
            </ul>
          </figure>
          <figure v-else-if="payload.process.neighbours && payload.process.neighbours.length"><figcaption>最近的 5 套房源</figcaption>
            <ul class="neighbours">
              <li v-for="(item,i) in payload.process.neighbours" :key="i">
                <span>#{{i+1}}</span><strong>{{item.label}}</strong><small>距离 {{item.distance}}</small>
              </li>
            </ul>
          </figure>
        </div>

        <div class="block" v-if="payload.metrics.confusionMatrix">
          <h3>混淆矩阵 · 行＝真实，列＝预测</h3>
          <div class="table-wrapper"><table class="data-table">
            <thead><tr><th>真实 \ 预测</th><th v-for="name in payload.metrics.labels" :key="name">{{name}}</th><th>召回</th></tr></thead>
            <tbody><tr v-for="(row,i) in payload.metrics.confusionMatrix" :key="i">
              <th>{{payload.metrics.labels[i]}}</th>
              <td v-for="(cell,j) in row" :key="j" :style="{background:cellColor(cell)}">{{cell}}</td>
              <td>{{payload.metrics.perClass[i].recall}}</td>
            </tr></tbody>
          </table></div>
        </div>
      </template>
    </article>

    <!-- 相似房源：真正的向量检索，不再是 501 -->
    <article class="section-card" v-if="modelId==='layout-nb'||similarRows.length">
      <div class="card-heading"><h2>相似房源检索</h2><span class="chip gray">字符 2-gram 余弦相似度</span></div>
      <div class="similar-controls">
        <label class="field-stack"><span>检索文本</span>
          <input v-model.trim="similarText" placeholder="例如：新通国际花园 2室1厅 精装 近地铁" maxlength="200"></label>
        <label class="field-stack narrow"><span>返回条数</span>
          <select v-model.number="topK"><option :value="3">3 条</option><option :value="5">5 条</option><option :value="10">10 条</option></select></label>
        <button class="ui-btn primary" :disabled="similarBusy||!similarText" @click="searchSimilar">{{similarBusy?'检索中…':'检索'}}</button>
      </div>
      <div v-if="similarError" class="status-note warn">{{similarError}}</div>
      <div class="table-wrapper" v-if="similarRows.length"><table class="data-table">
        <thead><tr><th>相似度</th><th>标题</th><th>商圈</th><th>户型</th><th>面积（㎡）</th><th>总价（万）</th></tr></thead>
        <tbody><tr v-for="(row,i) in similarRows" :key="i">
          <td>{{row.score}}</td><td>{{row.title||'—'}}</td><td>{{row.department||'—'}}</td>
          <td>{{row.type||'—'}}</td><td>{{row.height||'—'}}</td><td>{{row.weight||'—'}}</td>
        </tr></tbody>
      </table></div>
    </article>
  </section>
</template>

<script>
import * as echarts from 'echarts';
import {getModels, runPrediction, getSimilar, apiError} from '../api/operations';

const EMPTY = {process:{kind:'',contributions:[],rules:[],evidence:[],neighbours:[],probabilities:[]},metrics:{},samples:0};

export default {
  name:'HousePrediction',
  data(){
    return {
      dataset:'online', catalogue:null, loading:false, loadError:'',
      modelId:'', inputs:{}, payload:null, busy:false, error:'',
      similarText:'', topK:5, similarRows:[], similarBusy:false, similarError:''
    };
  },
  computed:{
    model(){ return this.catalogue ? this.catalogue.models.find(m=>m.id===this.modelId) || null : null; },
    result(){ return this.payload ? this.payload.result : null; },
    processTitle(){
      const kind=this.payload.process.kind;
      return kind==='regression' ? '5 折交叉验证 + 全量重训' : kind==='text' ? '朴素贝叶斯概率分解' : 'kNN 距离投票';
    },
    runnerUp(){
      const items=this.payload.process.probabilities;
      return items.length>1 ? items[1].label+'（'+this.percent(items[1].probability)+'）' : '—';
    },
    resultSummary(){
      const m=this.payload.metrics, model=this.model;
      if(!m) return [];
      if(model.task==='regression') return [
        {k:'决定系数 R²',v:m.r2}, {k:'平均绝对误差 MAE',v:m.mae+' '+model.unit},
        {k:'均方根误差 RMSE',v:m.rmse+' '+model.unit}, {k:'训练样本',v:this.payload.samples}
      ];
      return [{k:'准确率',v:this.percent(m.accuracy)},{k:'宏平均 F1',v:m.f1},{k:'训练样本',v:this.payload.samples}];
    }
  },
  watch:{
    payload(){ this.$nextTick(this.drawAll); },
    modelId(){ this.stopChart(); }
  },
  mounted(){ this.load(); window.addEventListener('housing-theme-change',this.drawAll); },
  beforeDestroy(){
    window.removeEventListener('housing-theme-change',this.drawAll);
    this.stopChart();
  },
  methods:{
    num(v){ return v===null||v===undefined ? '—' : Number(v).toLocaleString('zh-CN'); },
    percent(v){ return v===null||v===undefined ? '—' : (Number(v)*100).toFixed(1)+'%'; },
    label(task){ return task==='regression' ? '回归' : '分类'; },
    usable(m){ return !['insufficient','unavailable'].includes(m.metrics.status); },
    score(m){
      if(m.metrics.status==='unavailable') return '不可用';
      if(m.metrics.status==='insufficient') return '样本不足';
      return m.task==='regression' ? 'R² '+m.metrics.r2 : '准确率 '+this.percent(m.metrics.accuracy);
    },
    surface(m){
      if(m.metrics.status==='unavailable') return m.metrics.message;
      if(m.metrics.status==='insufficient') return m.metrics.message;
      if(m.task==='regression') return 'MAE '+m.metrics.mae+' · RMSE '+m.metrics.rmse+' '+m.unit;
      return '宏平均 F1 '+m.metrics.f1+' · 类别 '+Math.max(0,(m.metrics.labels||[]).length)+' 个';
    },
    async load(){
      this.loading=true; this.loadError='';
      try{ this.catalogue=await getModels(this.dataset); }
      catch(e){ this.loadError=apiError(e); this.catalogue=null; }
      finally{ this.loading=false; }
      const first=this.catalogue && this.catalogue.models.find(m=>this.usable(m));
      if(first) this.choose(first);
    },
    choose(m){
      if(!this.usable(m)) return;
      this.modelId=m.id; this.payload=null; this.error='';
      this.resetInputs();
      if(m.inputs.some(f=>f.key==='content') && !this.similarText) this.similarText='';
    },
    resetInputs(){
      if(!this.model) return;
      this.inputs=Object.fromEntries(this.model.inputs.map(f=>[f.key,f.default]));
      this.payload=null; this.error='';
    },
    async setDataset(name){
      if(this.dataset===name||this.loading) return;
      this.dataset=name; this.similarRows=[]; this.similarError='';
      await this.load();
    },
    async run(){
      if(!this.model||this.busy) return;
      this.busy=true; this.error=''; this.payload=null;
      try{
        this.payload=await runPrediction({dataset:this.dataset, modelId:this.modelId, inputs:this.inputs});
        if(this.modelId==='layout-nb') this.similarText=this.inputs.content||'';
      }catch(e){ this.error=apiError(e); }
      finally{ this.busy=false; }
    },
    async searchSimilar(){
      if(!this.similarText||this.similarBusy) return;
      this.similarBusy=true; this.similarError=''; this.similarRows=[];
      try{
        const data=await getSimilar(this.similarText,this.topK);
        this.similarRows=Array.isArray(data.items)?data.items:[];
        if(!this.similarRows.length) this.similarError='没有找到标题相近的房源，换个说法试试。';
      }catch(e){ this.similarError=apiError(e); }
      finally{ this.similarBusy=false; }
    },
    contribStyle(effect){
      const list=this.payload.process.contributions;
      const peak=Math.max(1,...list.map(item=>Math.abs(item.effect)));
      const width=Math.abs(effect)/peak*100;
      return {width:width+'%', background:effect>=0?'#7668df':'#d98a5f'};
    },
    evidenceWidth(item){
      const items=this.payload.process.evidence;
      const peak=Math.max(...items.map(row=>row.weight)) || 1;
      return Math.max(6,item.weight/peak*100)+'%';
    },
    cellColor(cell){
      const flat=(this.payload.metrics.confusionMatrix||[]).flat();
      const peak=Math.max(1,...flat);
      return 'rgba(118,104,223,'+(0.06+0.5*cell/peak)+')';
    },
    theme(){ return document.documentElement.getAttribute('data-theme')==='dark' ? '#d4cde8' : '#514b67'; },
    stopChart(){
      (this._charts||[]).forEach(chart=>chart.dispose());
      this._charts=[];
    },
    drawAll(){
      if(this._isDestroyed||!this.payload) return;
      const body=this.payload.process;
      this.stopChart();
      if(body.kind==='regression'){ this.drawParity(); this.drawCurve(); }
      else if(body.kind) this.drawProba();
    },
    mount(ref){
      const surface=this.$refs[ref];
      if(!surface||!surface.clientWidth) return null;
      const chart=echarts.init(surface,null,{renderer:'svg'});
      this._charts.push(chart);
      return chart;
    },
    drawParity(){
      const points=this.payload.process.scatter.map(row=>[row.actual,row.fitted]);
      const chart=this.mount('chartParity');
      if(!chart) return;
      const flat=points.flat();
      const low=Math.min(...flat)*0.95, high=Math.max(...flat)*1.05;
      chart.setOption({
        grid:{left:12,right:18,top:16,bottom:12,containLabel:true},
        tooltip:{trigger:'item',renderMode:'richText'},
        xAxis:{type:'value',name:'真实总价',min:low,max:high,axisLabel:{color:this.theme()}},
        yAxis:{type:'value',name:'预测总价',min:low,max:high,axisLabel:{color:this.theme()}},
        series:[
          {type:'scatter',data:points,symbolSize:5,itemStyle:{color:'#7668df',opacity:.55}},
          {type:'line',data:[[low,low],[high,high]],showSymbol:false,silent:true,
           lineStyle:{color:'#e08a5c',type:'dashed',width:1.4}}
        ]
      });
    },
    drawCurve(){
      const curve=this.payload.process.curve;
      const chart=this.mount('chartCurve');
      if(!chart) return;
      const area=Number(this.inputs.area);
      // 类目轴上标点要用点序号，直接用面积数值会落到错误的刻度
      const nearest=curve.reduce((best,row,i)=>
        Math.abs(row.area-area)<Math.abs(curve[best].area-area)?i:best, 0);
      chart.setOption({
        grid:{left:12,right:18,top:16,bottom:12,containLabel:true},
        tooltip:{trigger:'axis',renderMode:'richText'},
        xAxis:{type:'category',data:curve.map(row=>row.area),name:'面积（㎡）',axisLabel:{color:this.theme(),hideOverlap:true}},
        yAxis:{type:'value',name:'总价（万元）',axisLabel:{color:this.theme()}},
        series:[
          {type:'line',data:curve.map(row=>row.value),smooth:true,showSymbol:false,
           areaStyle:{opacity:.12},itemStyle:{color:'#7668df'}},
          {type:'scatter',data:[[nearest,this.result.value]],symbolSize:11,itemStyle:{color:'#e0655c'},silent:true,
           label:{show:true,position:'top',formatter:this.result.value+'',color:this.theme()}}
        ]
      });
    },
    drawProba(){
      const items=this.payload.process.probabilities.slice().reverse();
      const chart=this.mount('chartProba');
      if(!chart) return;
      chart.setOption({
        grid:{left:12,right:52,top:16,bottom:12,containLabel:true},
        tooltip:{trigger:'axis',renderMode:'richText'},
        xAxis:{type:'value',max:1,axisLabel:{color:this.theme()}},
        yAxis:{type:'category',data:items.map(row=>row.label),axisLabel:{color:this.theme()}},
        series:[{type:'bar',data:items.map(row=>row.probability),barMaxWidth:20,
          itemStyle:{color:'#7668df',borderRadius:[0,5,5,0]},
          label:{show:true,position:'right',formatter:value=>this.percent(value.value),color:this.theme()}}]
      });
    }
  }
};
</script>

<style scoped>
.dataset-bar{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:16px}
.dataset-switch{display:flex;gap:8px}
.dataset-switch .ui-btn[aria-pressed="true"]{background:#6656bd;color:#fff;border-color:#6656bd}
.dataset-meta{margin:0;font-size:12px;color:#8794ab;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.dataset-meta code{background:#f2f1fb;border-radius:4px;padding:2px 5px;color:#6556b9}
.dataset-hint{font-size:12.5px;color:#8b95a9;line-height:1.75;background:#f8f8fd;border-radius:8px;
  padding:10px 13px;margin:0 0 16px}

.model-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:12px;margin-bottom:18px}
.model-card{display:flex;flex-direction:column;gap:7px;text-align:left;padding:15px 16px;cursor:pointer;
  border:1px solid #e4e8f2;border-radius:11px;background:#fbfbfe;color:#54607a;font:inherit;transition:.15s}
.model-card:hover{border-color:#c8c0f0;transform:translateY(-1px)}
.model-card.chosen{border-color:#7668df;background:#f4f1ff;box-shadow:0 0 0 2px #7668df1f}
.model-card.off{opacity:.5;cursor:not-allowed}
.model-card strong{font-size:13.5px;color:#3c4560}
.model-card p{margin:0;font-size:11.5px;line-height:1.65;color:#8993a8}
.model-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.model-kind{font-size:10.5px;padding:2px 7px;border-radius:20px;background:#eae6ff;color:#6a5ccc}
.model-kind.classification{background:#e2f7f1;color:#158d73}
.model-score{font-size:12px;font-weight:700;color:#5b50b8}
.model-foot{font-size:11px;color:#a0a9bb}

.work-row{margin-bottom:18px}
.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:13px}
.form-grid .wide{grid-column:1/-1}
.form-grid input,.form-grid select,.form-grid textarea{box-sizing:border-box}
.form-grid textarea{min-height:110px}
.result-value{display:flex;align-items:baseline;gap:9px;margin:14px 0 6px}
.result-value strong{font-size:44px;letter-spacing:-1.5px;color:#5f52c0;line-height:1.1}
.result-value strong.text{font-size:30px}
.result-value small{color:#8b95a9;font-size:13px}
.result-range{font-size:12.5px;color:#7d8799;background:#f7f7fd;border-radius:8px;padding:10px 12px;margin-top:12px}
.result-range strong{color:#4f44ab}
.result-meta{display:grid;grid-template-columns:auto 1fr;gap:7px 14px;margin:16px 0 0;font-size:12.5px}
.result-meta dt{color:#939db0;margin:0}
.result-meta dd{margin:0;color:#48536c;font-weight:600}

.process-row{margin-bottom:18px}
.chart-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.chart-grid figure{margin:0;min-width:0}
.chart-grid figcaption{font-size:12.5px;color:#5f6a83;font-weight:650;margin-bottom:8px}
.chart{width:100%;height:250px}
.block{margin-top:20px}
.block h3{font-size:13px;color:#4c5670;margin:0 0 11px}
.block summary{cursor:pointer;font-size:13px;color:#4c5670;font-weight:650}
.contrib{list-style:none;padding:0;margin:0;display:grid;gap:8px}
.contrib li{display:grid;grid-template-columns:88px 1fr auto auto;gap:10px;align-items:center;font-size:12.5px}
.contrib-label{color:#6b7690;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.contrib-bar{height:9px;border-radius:5px;min-width:3px}
.contrib-value{font-weight:700;color:#4b5470;font-variant-numeric:tabular-nums}
.contrib small{color:#a3acbe;font-variant-numeric:tabular-nums}
.evidence,.neighbours{list-style:none;padding:0;margin:0;display:grid;gap:9px;font-size:12.5px}
.evidence li{display:flex;align-items:center;gap:10px}
.evidence code{background:#f2f1fb;color:#6154bf;border-radius:5px;padding:3px 8px;min-width:44px;text-align:center}
.evidence .bar{height:8px;border-radius:5px;background:#7668df;opacity:.7}
.neighbours li{display:grid;grid-template-columns:28px 1fr auto;gap:8px;align-items:center;padding:7px 0;border-bottom:1px solid #f0f2f8}
.neighbours span{color:#a6afc1}
.neighbours small{color:#97a1b4}
.similar-controls{display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap;margin-bottom:14px}
.similar-controls .field-stack{flex:1;min-width:220px}
.similar-controls .narrow{flex:0 0 118px;min-width:118px}

@media(max-width:1000px){.chart-grid{grid-template-columns:1fr}.form-grid{grid-template-columns:1fr}}
</style>
