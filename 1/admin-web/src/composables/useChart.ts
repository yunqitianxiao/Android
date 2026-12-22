/**
 * ECharts 组合式封装：init / setOption / resize / dispose
 */
import { onMounted, onBeforeUnmount, type Ref } from 'vue'
import * as echarts from 'echarts'

export function useChart(
  elRef: Ref<HTMLElement | null>,
  getOption: () => echarts.EChartsOption,
) {
  let chart: echarts.ECharts | null = null

  const render = () => {
    if (!elRef.value) return
    if (!chart) {
      chart = echarts.init(elRef.value)
    }
    chart.setOption(getOption())
  }

  const resize = () => chart?.resize()

  onMounted(() => {
    render()
    window.addEventListener('resize', resize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', resize)
    chart?.dispose()
    chart = null
  })

  return { render, resize, getChart: () => chart }
}
