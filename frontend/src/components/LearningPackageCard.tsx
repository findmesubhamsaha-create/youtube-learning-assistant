'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { BookOpen, ListChecks, CheckCircle2, BookMarked } from 'lucide-react'
import { LearningPackage } from '@/lib/types'

interface LearningPackageCardProps {
  learningPackage: LearningPackage
}

export function LearningPackageCard({ learningPackage }: LearningPackageCardProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <BookOpen className="h-5 w-5" />
          Learning Package
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        <div>
          <h3 className="font-semibold mb-2">Executive Summary</h3>
          <p className="text-muted-foreground">{learningPackage.executive_summary}</p>
        </div>

        <Separator />

        <div>
          <h3 className="font-semibold mb-2 flex items-center gap-2">
            <ListChecks className="h-5 w-5" />
            Key Takeaways
          </h3>
          <ul className="space-y-2">
            {learningPackage.key_takeaways.map((item, index) => (
              <li key={index} className="flex items-start gap-2">
                <CheckCircle2 className="h-4 w-4 text-green-500 mt-0.5 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <Separator />

        <div>
          <h3 className="font-semibold mb-2 flex items-center gap-2">
            <BookMarked className="h-5 w-5" />
            Study Notes
          </h3>
          <ul className="space-y-2">
            {learningPackage.study_notes.map((note, index) => (
              <li key={index} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-foreground shrink-0" />
                <span>{note}</span>
              </li>
            ))}
          </ul>
        </div>
      </CardContent>
    </Card>
  )
}
