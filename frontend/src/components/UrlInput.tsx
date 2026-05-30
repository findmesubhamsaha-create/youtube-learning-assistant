'use client'

import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Loader2, Search, BookOpen } from 'lucide-react'

interface UrlInputProps {
  url: string
  onUrlChange: (url: string) => void
  onAnalyze: () => void
  onGenerate: () => void
  isAnalyzing: boolean
  isGenerating: boolean
  canGenerate: boolean
}

export function UrlInput({
  url,
  onUrlChange,
  onAnalyze,
  onGenerate,
  isAnalyzing,
  isGenerating,
  canGenerate,
}: UrlInputProps) {
  return (
    <Card>
      <CardContent className="p-6">
        <div className="space-y-4">
          <div className="space-y-2">
            <label className="text-sm font-medium leading-none">
              YouTube URL
            </label>
            <Input
              placeholder="https://www.youtube.com/watch?v=..."
              value={url}
              onChange={(e) => onUrlChange(e.target.value)}
              disabled={isAnalyzing || isGenerating}
            />
          </div>
          <div className="flex gap-2">
            <Button
              variant="default"
              onClick={onAnalyze}
              disabled={isAnalyzing || isGenerating || url.trim() === ''}
            >
              {isAnalyzing ? (
                <>
                  <Loader2 className="animate-spin" />
                  Analyzing...
                </>
              ) : (
                <>
                  <Search />
                  Analyze
                </>
              )}
            </Button>
            <Button
              variant="outline"
              onClick={onGenerate}
              disabled={!canGenerate || isGenerating || isAnalyzing}
            >
              {isGenerating ? (
                <>
                  <Loader2 className="animate-spin" />
                  Generating...
                </>
              ) : (
                <>
                  <BookOpen />
                  Generate Learning Material
                </>
              )}
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
