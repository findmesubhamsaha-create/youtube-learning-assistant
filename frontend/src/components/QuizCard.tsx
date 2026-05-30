'use client'

import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Trophy, CheckCircle2, Circle, ChevronDown, ChevronUp } from 'lucide-react'
import { QuizQuestion } from '@/lib/types'

interface QuizCardProps {
  quiz: QuizQuestion[]
}

export function QuizCard({ quiz }: QuizCardProps) {
  const [revealedAnswers, setRevealedAnswers] = useState<Set<number>>(new Set())

  function toggleAnswer(index: number) {
    setRevealedAnswers((prev) => {
      const next = new Set(prev)
      if (next.has(index)) {
        next.delete(index)
      } else {
        next.add(index)
      }
      return next
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Trophy className="h-5 w-5" />
          Quiz
          <Badge variant="secondary">
            {quiz.length} {quiz.length === 1 ? 'question' : 'questions'}
          </Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        {quiz.map((item, index) => {
          const isRevealed = revealedAnswers.has(index)
          return (
            <div key={index} className="border rounded-lg p-4 space-y-3">
              <div className="flex items-start gap-2">
                <Badge variant="outline" className="shrink-0 mt-0.5">
                  {index + 1}
                </Badge>
                <p className="font-bold">{item.question}</p>
              </div>
              <ul className="space-y-1 pl-2">
                {item.options.map((option, optIndex) => {
                  const isCorrect = isRevealed && option === item.correct_answer
                  return (
                    <li key={optIndex} className="flex items-center gap-2">
                      {isRevealed ? (
                        isCorrect ? (
                          <CheckCircle2 className="h-4 w-4 text-green-500 shrink-0" />
                        ) : (
                          <Circle className="h-4 w-4 text-muted-foreground shrink-0" />
                        )
                      ) : (
                        <Circle className="h-4 w-4 text-muted-foreground shrink-0" />
                      )}
                      <span className={isCorrect ? 'font-bold' : undefined}>{option}</span>
                    </li>
                  )
                })}
              </ul>
              <Button
                variant="outline"
                size="sm"
                onClick={() => toggleAnswer(index)}
                className="flex items-center gap-1"
              >
                {isRevealed ? (
                  <>
                    <ChevronUp className="h-4 w-4" />
                    Hide Answer
                  </>
                ) : (
                  <>
                    <ChevronDown className="h-4 w-4" />
                    Show Answer
                  </>
                )}
              </Button>
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
