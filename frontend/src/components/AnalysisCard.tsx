'use client';

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { CheckCircle2, AlertTriangle, ShieldAlert } from 'lucide-react';
import { AnalysisResult } from '@/lib/types';
import { cn } from '@/lib/utils';

interface AnalysisCardProps {
  analysis: AnalysisResult;
}

const difficultyColor: Record<AnalysisResult['difficulty'], string> = {
  beginner: 'bg-green-100 text-green-800 hover:bg-green-100',
  intermediate: 'bg-yellow-100 text-yellow-800 hover:bg-yellow-100',
  advanced: 'bg-red-100 text-red-800 hover:bg-red-100',
};

export function AnalysisCard({ analysis }: AnalysisCardProps) {
  const { title, category, subcategory, difficulty, topics, summary, safety } = analysis;

  const activeSafetyFlags = Object.entries(safety)
    .filter(([key, value]) => key !== 'warning_required' && value === true)
    .map(([key]) => key.replace('_', ' '));

  const hasSafetyFlag = activeSafetyFlags.length > 0 || safety.warning_required;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <CheckCircle2 className="text-green-500" />
          Content Analysis
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-lg font-semibold">{title}</p>

        <div className="flex flex-wrap gap-2">
          <Badge variant="secondary">{category}</Badge>
          <Badge variant="secondary">{subcategory}</Badge>
          <Badge
            variant="secondary"
            className={cn(difficultyColor[difficulty])}
          >
            {difficulty}
          </Badge>
        </div>

        {topics.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {topics.map((topic) => (
              <Badge key={topic} variant="outline" className="text-xs">
                {topic}
              </Badge>
            ))}
          </div>
        )}

        <p className="text-muted-foreground">{summary}</p>

        {hasSafetyFlag && (
          <Alert variant={safety.warning_required ? 'destructive' : 'default'}>
            <AlertDescription className="flex items-start gap-2">
              {safety.warning_required ? (
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              ) : (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              )}
              <span>
                {activeSafetyFlags.length > 0
                  ? `This content has been flagged for: ${activeSafetyFlags.join(', ')}.`
                  : 'This content requires a viewer warning.'}
                {safety.warning_required && activeSafetyFlags.length > 0
                  ? ' Viewer discretion is advised.'
                  : ''}
              </span>
            </AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}
