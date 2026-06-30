<template>
  <div class="analysis-page">
    <el-card>
      <template #header>
        <span>📈 金融分析看板</span>
      </template>
      <el-empty description="金融分析模块将在第2周实现，敬请期待">
        <template #image>
          <el-icon :size="60" color="#409EFF"><TrendCharts /></el-icon>
        </template>
      </el-empty>
      <div class="coming-features">
        <h4>即将支持：</h4>
        <ul>
          <li>股票历史价格与财报分析</li>
          <li>技术分析指标（MA / MACD / RSI / 布林带）</li>
          <li>宏观经济指标对比</li>
          <li>ETF 持仓与流动性分析</li>
          <li>多源数据交叉验证</li>
        </ul>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
</script>

<style scoped>
.analysis-page {
  max-width: 900px;
  margin: 0 auto;
}

.coming-features {
  padding: 20px;
  background: #f5f7fa;
  border-radius: 8px;
  margin-top: 16px;
}

.coming-features h4 {
  margin-bottom: 8px;
  color: #303133;
}

.coming-features ul {
  padding-left: 20px;
}

.coming-features li {
  margin-bottom: 4px;
  color: #606266;
}
</style>
