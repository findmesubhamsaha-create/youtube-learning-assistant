'use client'

import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Zap, ChevronDown, ChevronUp } from 'lucide-react'
import { Flashcard } from '@/lib/types'

interface FlashcardsCardProps {
  flashcards: Flashcard[]
}

export function FlashcardsCard({ flashcards }: FlashcardsCardProps) {
  const [revealedCards, setRevealedCards] = useState<Set<number>>(new Set())

  function toggleCard(index: number): void {
    setRevealedCards((prev) => {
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
          <Zap className="h-5 w-5" />
          Flashcards
          <Badge variant="secondary">{flashcards.length} cards</Badge>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {flashcards.map((flashcard, index) => {
            const isRevealed = revealedCards.has(index)
            return (
              <div
                key={index}
                className="border rounded-lg p-4 space-y-3 hover:shadow-md transition-shadow"
              >
                <div>
                  <span className="text-sm text-muted-foreground font-semibold">Q:</span>{' '}
                  <span className="font-medium">{flashcard.question}</span>
                </div>
                {isRevealed ? (
                  <div className="space-y-2">
                    <div className="bg-muted rounded p-2">
                      <span className="text-sm text-muted-foreground font-semibold">A:</span>{' '}
                      <span>{flashcard.answer}</span>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => toggleCard(index)}
                      className="flex items-center gap-1"
                    >
                      <ChevronUp className="h-4 w-4" />
                      Hide Answer
                    </Button>
                  </div>
                ) : (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => toggleCard(index)}
                    className="flex items-center gap-1"
                  >
                    <ChevronDown className="h-4 w-4" />
                    Show Answer
                  </Button>
                )}
              </div>
            )
          })}
        </div>
      </CardContent>
    </Card>
  )
}
