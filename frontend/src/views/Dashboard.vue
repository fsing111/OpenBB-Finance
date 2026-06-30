<template>
  <div class="dashboard-page">
    <el-card>
      <template #header>
        <span>🛡️ 风控仪表盘</span>
      </template>
      <el-empty description="风控模块将在第3周实现，敬请期待">
        <template #image>
          <el-icon :size="60" color="#E6A23C"><Odometer /></el-icon>
        </template>
      </el-empty>
      <div class="coming-features">
        <h4>即将支持：</h4>
        <div class="panel-grid">
          <div class="panel-item">
            <h5>📉 市场风险</h5>
            <ul>
              <li>VaR 在险价值</li>
              <li>波动率分析</li>
              <li>最大回撤</li>
              <li>相关性矩阵</li>
              <li>压力测试</li>
            </ul>
          </div>
          <div class="panel-item">
            <h5>💳 信用风险</h5>
            <ul>
              <li>Altman Z-Score</li>
              <li>负债率分析</li>
              <li>流动比率</li>
              <li>利息覆盖率</li>
              <li>Piotroski F-Score</li>
            </ul>
          </div>
          <div class="panel-item">
            <h5>⚠️ 操作风险</h5>
            <ul>
              <li>清洗质量监控</li>
              <li>数据异常检测</li>
              <li>脱敏合规检查</li>
              <li>审计追踪</li>
            </ul>
          </div>
          <div class="panel-item">
            <h5>📊 综合概览</h5>
            <ul>
              <li>风险热力图</li>
              <li>综合风险评分</li>
              <li>趋势预警</li>
              <li>处置建议</li>
            </ul>
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
</script>

<style scoped>
.dashboard-page {
  max-width: 1100px;
  margin: 0 auto;
}

.coming-features {
  padding: 20px;
  background: #f5f7fa;
  border-radius: 8px;
  margin-top: 16px;
}

.coming-features h4 {
  margin-bottom: 12px;
  color: #303133;
}

.panel-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}

.panel-item {
  background: #fff;
  border-radius: 8px;
  padding: 16px;
  border: 1px solid #e4e7ed;
}

.panel-item h5 {
  margin-bottom: 8px;
  color: #303133;
}

.panel-item ul {
  padding-left: 20px;
  margin: 0;
}

.panel-item li {
  margin-bottom: 2px;
  font-size: 13px;
  color: #606266;
}
</style>
