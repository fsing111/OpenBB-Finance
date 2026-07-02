/**
 * 金融风控 API 客户端
 */
import apiClient from './index'
import type { AnomalyResult, CreditScoreResult, RiskAssessmentResponse } from '@/types/risk'

export const riskApi = {
  /** GET /risk/assess?symbol=AAPL&confidence=0.95 */
  assess(symbol: string, confidence = 0.95): Promise<RiskAssessmentResponse> {
    return apiClient.get('/risk/assess', {
      params: { symbol, confidence },
    }).then(r => r.data)
  },

  /** POST /risk/credit-score */
  getCreditScore(financials: Record<string, number>): Promise<CreditScoreResult> {
    return apiClient.post('/risk/credit-score', financials).then(r => r.data)
  },

  /** GET /risk/anomalies?symbol=AAPL&contamination=0.1 */
  getAnomalies(symbol: string, contamination = 0.1): Promise<AnomalyResult & { symbol: string }> {
    return apiClient.get('/risk/anomalies', {
      params: { symbol, contamination },
    }).then(r => r.data)
  },
}
