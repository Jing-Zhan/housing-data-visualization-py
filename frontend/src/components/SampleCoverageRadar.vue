<template>
  <div>
    <p v-if="!rows.length" class="coverage-note">当前筛选无匹配房源</p>
    <template v-else>
      <p class="coverage-note">匹配 {{ rows.length }} 套 · 各轴为字段已记录的比例</p>
      <div ref="radar" class="coverage-chart" aria-hidden="true"></div>
      <ul class="coverage-values">
        <li v-for="field in fields" :key="field.name">
          {{ field.name }} <strong>{{ field.count }}/{{ rows.length }}</strong>
          {{ field.percent.toFixed(1) }}%
        </li>
      </ul>
    </template>
  </div>
</template>

<script>
import * as echarts from 'echarts';
import { houseNumber } from '../api/housing';
import { renovationLabel, UNDISCLOSED } from '../utils/housingFilters';

const dimensions = [
  ['面积', row => houseNumber(row.height) > 0],
  ['总价', row => houseNumber(row.weight) > 0],
  ['户型', row => /\d+\s*室/.test(String(row.type || ''))],
  ['装修', row => renovationLabel(row.gender) !== UNDISCLOSED],
  ['房龄', row => houseNumber(row.age) !== null && houseNumber(row.age) >= 0]
];

export default {
  name: 'SampleCoverageRadar',
  props: { rows: { type: Array, required: true } },
  computed: {
    fields() {
      return dimensions.map(([name, hasValue]) => {
        const count = this.rows.filter(hasValue).length;
        return { name, count, percent: this.rows.length ? count / this.rows.length * 100 : 0 };
      });
    }
  },
  watch: { fields() { this.$nextTick(this.renderChart); } },
  mounted() {
    this.observer = new ResizeObserver(() => {
      if (this.chart) this.chart.resize();
    });
    this.observer.observe(this.$el);
    this.renderChart();
  },
  beforeDestroy() {
    this.observer.disconnect();
    if (this.chart) this.chart.dispose();
  },
  methods: {
    renderChart() {
      if (!this.$refs.radar) {
        if (this.chart) this.chart.dispose();
        this.chart = null;
        return;
      }
      if (!this.chart) this.chart = echarts.init(this.$refs.radar, null, { renderer: 'svg' });
      this.chart.setOption({
        animation: false,
        radar: {
          indicator: this.fields.map(({ name }) => ({ name, max: 100 })),
          radius: '65%',
          splitNumber: 4,
          axisNameGap: 8,
          axisName: { color: '#8b80b9' },
          splitArea: { show: false }
        },
        series: [{
          type: 'radar',
          silent: true,
          symbolSize: 6,
          lineStyle: { color: '#8f77e4', width: 2 },
          itemStyle: { color: '#8f77e4' },
          areaStyle: { color: 'rgba(143,119,228,.32)' },
          data: [{ value: this.fields.map(field => field.percent) }]
        }]
      });
    }
  }
};
</script>

<style scoped>
.coverage-note {margin:8px 0;color:var(--shell-muted);font-size:12px;}
.coverage-chart {height:205px;width:100%;min-width:0;}
.coverage-values {display:grid;grid-template-columns:repeat(auto-fit,minmax(58px,1fr));gap:6px;list-style:none;margin:0;padding:0;text-align:center;font-size:11px;color:var(--shell-muted);}
.coverage-values li {display:grid;gap:3px;padding:6px 2px;border:1px solid var(--shell-line);border-radius:6px;}
.coverage-values strong {color:var(--shell-text);font-size:13px;}
</style>
