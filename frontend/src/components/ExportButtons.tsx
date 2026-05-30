'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Download, FileText, FileJson } from 'lucide-react'
import { getMarkdownExportUrl, getJsonExportUrl } from '@/lib/api'

interface ExportButtonsProps {
  videoId: string
}

export function ExportButtons({ videoId }: ExportButtonsProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Download className="h-5 w-5" />
          Export
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex flex-wrap gap-3">
          <Button
            variant="outline"
            onClick={() => window.open(getMarkdownExportUrl(videoId), '_blank')}
          >
            <FileText className="mr-2 h-4 w-4" />
            Export Markdown
          </Button>
          <Button
            variant="outline"
            onClick={() => window.open(getJsonExportUrl(videoId), '_blank')}
          >
            <FileJson className="mr-2 h-4 w-4" />
            Export JSON
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
