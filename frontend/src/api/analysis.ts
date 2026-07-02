/**
 * 金融分析 API 客户端
 */
import apiClient from './index'
import type { FullAnalysisResponse, IndicatorsResponse, PricesResponse } from '@/types/analysis'

export const analysisApi = {
  /** GET /analysis/prices?symbol=AAPL&start_date=...&end_date=... */
  getPrices(symbol: string, startDate?: string, endDate?: string): Promise<PricesResponse> {
    const params: Record<string, string> = { symbol }
    if (startDate) params.start_date = startDate
    if (endDate) params.end_date = endDate
    return apiClient.get('/analysis/prices', { params }).then(r => r.data)
  },

  /** GET /analysis/indicators?symbol=AAPL */
  getIndicators(symbol: string): Promise<IndicatorsResponse> {
    return apiClient.get('/analysis/indicators', { params: { symbol } }).then(r => r.data)
  },

  /** GET /analysis/full?symbol=AAPL */
  getFullAnalysis(symbol: string, startDate?: string, endDate?: string): Promise<FullAnalysisResponse> {
    const params: Record<string, string> = { symbol }
    if (startDate) params.start_date = startDate
    if (endDate) params.end_date = endDate
    return apiClient.get('/analysis/full', { params }).then(r => r.data)
  },
}
