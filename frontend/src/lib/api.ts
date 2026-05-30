import { AnalysisResult, LearningPackage, BackendError, ApiError } from "./types"

// Empty string = relative URLs (e.g. /api/v1/analyze).
// Next.js rewrites in next.config.ts forward /api/* to the FastAPI backend.
// Set NEXT_PUBLIC_API_URL to override (e.g. for direct backend access without the proxy).
const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? ""

async function handleResponse<T>(response: Response): Promise<T> {
  if (response.ok) {
    return response.json() as Promise<T>
  }

  let backendError: BackendError
  try {
    backendError = await response.json() as BackendError
  } catch {
    throw new ApiError(
      "Service temporarily unavailable. Please try again later.",
      "UNKNOWN",
      response.status,
    )
  }

  const code = backendError.error?.code ?? "UNKNOWN"
  const message = backendError.error?.message ?? "An unexpected error occurred."
  throw new ApiError(message, code, response.status)
}

export async function analyzeVideo(youtubeUrl: string): Promise<AnalysisResult> {
  try {
    const response = await fetch(`${BASE_URL}/api/v1/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ youtube_url: youtubeUrl }),
    })
    return handleResponse<AnalysisResult>(response)
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError(
      "Cannot connect to the server. Make sure the backend is running.",
      "NETWORK_ERROR",
      0,
    )
  }
}

export async function generateLearning(youtubeUrl: string): Promise<LearningPackage> {
  try {
    const response = await fetch(`${BASE_URL}/api/v1/learn`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ youtube_url: youtubeUrl }),
    })
    return handleResponse<LearningPackage>(response)
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError(
      "Cannot connect to the server. Make sure the backend is running.",
      "NETWORK_ERROR",
      0,
    )
  }
}

export function getMarkdownExportUrl(videoId: string): string {
  return `${BASE_URL}/api/v1/export/markdown/${videoId}`
}

export function getJsonExportUrl(videoId: string): string {
  return `${BASE_URL}/api/v1/export/json/${videoId}`
}
