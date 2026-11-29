export type Budget = 'low' | 'medium' | 'high'

export type Preferences = {
  location: string
  budget: Budget
  cuisine?: string
  min_rating: number
  top_k: number
  extras: string[]
}

export type Recommendation = {
  id: string
  name: string
  rank: number
  cuisine: string
  rating: number | null
  estimated_cost: string
  explanation: string
}

export type RecommendResponse = {
  request_id: string
  summary: string
  recommendations: Recommendation[]
  candidate_count: number
  matched_count: number
  model: string | null
  used_fallback: boolean
  message: string | null
}
