'use client';

import { useState } from 'react';
import { Header } from '@/components/Header';
import { UrlInput } from '@/components/UrlInput';
import { AnalysisCard } from '@/components/AnalysisCard';
import { LearningPackageCard } from '@/components/LearningPackageCard';
import { FlashcardsCard } from '@/components/FlashcardsCard';
import { QuizCard } from '@/components/QuizCard';
import { ExportButtons } from '@/components/ExportButtons';
import { ErrorCard } from '@/components/ErrorCard';
import { analyzeVideo, generateLearning } from '@/lib/api';
import { AnalysisResult, LearningPackage, ApiError } from '@/lib/types';

export default function Home() {
  const [url, setUrl] = useState('');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [learningPackage, setLearningPackage] = useState<LearningPackage | null>(null);
  const [videoId, setVideoId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retryAction, setRetryAction] = useState<(() => void) | null>(null);

  function getErrorMessage(err: unknown): string {
    if (err instanceof ApiError) {
      switch (err.code) {
        case 'INVALID_YOUTUBE_URL':
          return 'Please enter a valid YouTube URL.';
        case 'TRANSCRIPT_DISABLED':
          return 'Transcripts are disabled for this video.';
        case 'TRANSCRIPT_NOT_AVAILABLE':
        case 'VIDEO_NOT_FOUND':
          return 'Transcript is unavailable for this video.';
        case 'AI_AUTH_ERROR':
          return 'AI service authentication failed. Please check the API key.';
        case 'AI_RATE_LIMIT':
          return 'AI rate limit exceeded. Please try again in a moment.';
        case 'AI_SERVER_ERROR':
        case 'AI_ALL_MODELS_FAILED':
        case 'AI_RESPONSE_PARSE_ERROR':
          return 'Learning material generation failed. Please try again.';
        case 'NETWORK_ERROR':
          return 'Cannot connect to the server. Make sure the backend is running on http://localhost:8000.';
        default:
          return err.message;
      }
    }
    return 'An unexpected error occurred.';
  }

  async function handleAnalyze() {
    if (!url.trim()) return;
    setIsAnalyzing(true);
    setError(null);
    setAnalysis(null);
    setLearningPackage(null);
    setVideoId(null);
    setRetryAction(null);
    try {
      const result = await analyzeVideo(url);
      setAnalysis(result);
      setVideoId(result.video_id);
    } catch (err) {
      setError(getErrorMessage(err));
      setRetryAction(() => handleAnalyze);
    } finally {
      setIsAnalyzing(false);
    }
  }

  async function handleGenerate() {
    if (!analysis || !url.trim()) return;
    setIsGenerating(true);
    setError(null);
    setRetryAction(null);
    try {
      const pkg = await generateLearning(url);
      setLearningPackage(pkg);
    } catch (err) {
      setError(getErrorMessage(err));
      setRetryAction(() => handleGenerate);
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <main className="min-h-screen bg-background">
      <div className="container mx-auto max-w-4xl px-4 py-8 space-y-6">
        <Header />
        <UrlInput
          url={url}
          onUrlChange={setUrl}
          onAnalyze={handleAnalyze}
          onGenerate={handleGenerate}
          isAnalyzing={isAnalyzing}
          isGenerating={isGenerating}
          canGenerate={!!analysis && !isAnalyzing && !isGenerating}
        />
        {error && <ErrorCard message={error} onRetry={retryAction ?? undefined} />}
        {analysis && <AnalysisCard analysis={analysis} />}
        {learningPackage && (
          <>
            <LearningPackageCard learningPackage={learningPackage} />
            <FlashcardsCard flashcards={learningPackage.flashcards} />
            <QuizCard quiz={learningPackage.quiz} />
            <ExportButtons videoId={videoId!} />
          </>
        )}
      </div>
    </main>
  );
}
