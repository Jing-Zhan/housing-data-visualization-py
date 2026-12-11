<template>
  <figure class="agent-chart">
    <figcaption>{{chart.title}}</figcaption>
    <div ref="plot" class="plot" aria-hidden="true"></div>
    <details>
      <summary>查看图表数据</summary>
      <dl><template v-for="item in chart.items">
        <dt :key="item.name + '-label'">{{item.name}}</dt>
        <dd :key="item.name + '-value'">{{item.value}}</dd>
      </template></dl>
    </details>
  </figure>
</template>

<script>
import * as echarts from 'echarts';

export default {
  props: {chart: {type: Object, required: true}},
  mounted() {
    const {type, items} = this.chart;
    const pie = type === 'pie';
    this.plot = echarts.init(this.$refs.plot);
    this.plot.setOption({
      animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      animationDuration: 220,
      tooltip: {trigger: pie ? 'item' : 'axis', renderMode: 'richText'},
      grid: {left: 12, right: 12, top: 12, bottom: 12, containLabel: true},
      ...(pie ? {} : {
        xAxis: {type: 'category', data: items.map(item => item.name), axisLabel: {rotate: items.length > 5 ? 30 : 0}},
        yAxis: {type: 'value'}
      }),
      series: [{type, data: pie ? items : items.map(item => item.value)}]
    });
    this.observer = new ResizeObserver(() => this.plot.resize());
    this.observer.observe(this.$refs.plot);
  },
  beforeDestroy() {
    this.observer.disconnect();
    this.plot.dispose();
  }
};
</script>

<style scoped>
.agent-chart { margin: 12px 0 0; }
.agent-chart figcaption { font-weight: 600; }
.plot { width: 100%; height: 220px; }
dl { display: grid; grid-template-columns: 1fr auto; gap: 4px 12px; }
dd { margin: 0; }
</style>
