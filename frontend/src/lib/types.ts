export interface SafetyFlags {
  adult: boolean;
  violence: boolean;
  self_harm: boolean;
  warning_required: boolean;
}

export interface AnalysisResult {
  video_id: string;
  title: string;
  category: string;
  subcategory: string;
  difficulty: "beginner" | "intermediate" | "advanced";
  topics: string[];
  summary: string;
  safety: SafetyFlags;
}

export interface Flashcard {
  question: string;
  answer: string;
}

export interface QuizQuestion {
  question: string;
  options: string[];
  correct_answer: string;
}

export interface LearningPackage {
  video_id: string;
  executive_summary: string;
  key_takeaways: string[];
  study_notes: string[];
  flashcards: Flashcard[];
  quiz: QuizQuestion[];
}

export interface BackendError {
  error: {
    code: string;
    message: string;
    detail: string | null;
  };
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly code: string,
    public readonly statusCode: number
  ) {
    super(message);
    this.name = "ApiError";
  }
}
