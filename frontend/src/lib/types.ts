export type Difficulty = 'easy' | 'medium' | 'hard';
export type PredictedClass = 'Fail' | 'Average' | 'Top';

export interface User {
  id: number;
  username: string;
  displayName: string | null;
  role: string;
  createdAt: string;
}

export interface AuthResponse {
  token: string;
  tokenType: string;
  expiresInSeconds: number;
  user: User;
}

export interface DifficultyMix {
  hard: number;
  medium: number;
  easy: number;
}

export interface PublicQuestion {
  questionId: string;
  difficulty: Difficulty;
  question: string;
  options: string[];
}

export interface QuizPublic {
  id: number;
  documentId: number;
  title: string;
  questionCount: number;
  difficultyMix: DifficultyMix;
  createdAt: string;
  questions: PublicQuestion[];
}

export interface QuizSummary {
  id: number;
  documentId: number;
  title: string;
  questionCount: number;
  difficultyMix: DifficultyMix;
  createdAt: string;
}

export interface StartAttemptResponse {
  attemptId: number;
  quizId: number;
  title: string;
  questionCount: number;
  startedAt: string;
  questions: PublicQuestion[];
}

export interface QuestionResult {
  questionId: string;
  difficulty: Difficulty;
  question: string;
  options: string[];
  correct: boolean;
  correctIndex: number;
  selectedIndex: number | null;
  answer: string;
  sourceText: string;
}

export interface AttemptFeatures {
  score_pct?: number;
  weighted_score?: number;
  easy_accuracy?: number;
  medium_accuracy?: number;
  hard_accuracy?: number;
  missed_easy?: number;
  avg_time_sec?: number;
  [key: string]: number | undefined;
}

export interface AttemptResult {
  attemptId: number;
  quizId: number;
  quizTitle: string;
  totalQuestions: number;
  correctCount: number;
  wrongCount: number;
  scorePct: number;
  weightedScore: number;
  avgTimeSec: number;
  features: AttemptFeatures;
  predictedClass: PredictedClass | string;
  probabilities?: Record<string, number>;
  durationSec: number;
  startedAt: string;
  submittedAt: string;
  results: QuestionResult[];
}

export interface AttemptSummary {
  attemptId: number;
  quizId: number;
  quizTitle: string;
  predictedClass: PredictedClass | string;
  scorePct: number;
  weightedScore: number;
  correctCount: number;
  wrongCount: number;
  submittedAt: string;
}

export interface SystemHealth {
  service: string;
  status: 'ok' | 'degraded' | string;
  ai_service_reachable: boolean;
  ai: Record<string, unknown>;
}

export interface ClassScore {
  precision: number;
  recall: number;
  'f1-score': number;
  support: number;
}

export interface MetricsReport {
  accuracy?: number;
  'macro avg'?: ClassScore;
  'weighted avg'?: ClassScore;
  [label: string]: ClassScore | number | undefined;
}

export interface ModelMetrics {
  accuracy?: number;
  macro_f1?: number;
  labels?: string[];
  confusion_matrix?: number[][];
  report?: MetricsReport;
}

export interface ModelArchitecture {
  input_units?: number;
  output_units?: number;
  hidden_layers?: number[];
  hidden_activation?: string;
  output_activation?: string;
  optimizer?: string;
  alpha?: number;
  max_iter?: number;
}

export interface ModelTraining {
  total_attempts?: number;
  train_size?: number;
  test_size?: number;
  features?: string[];
}

export interface CrossValidationFold {
  accuracy_mean?: number;
  accuracy_std?: number;
  macro_f1_mean?: number;
  macro_f1_std?: number;
  fold_accuracies?: number[];
  fold_macro_f1?: number[];
}

export interface CrossValidation {
  scheme?: string;
  results?: Record<string, CrossValidationFold>;
}

export interface AblationResult {
  features?: string[];
  accuracy?: number;
  macro_f1?: number;
}

export interface ModelInfo {
  model_loaded?: boolean;
  model_name?: string;
  model_file?: string;
  features?: string[];
  classes?: string[];
  hidden_layers?: number[];
  parameter_count?: number | null;
  architecture?: ModelArchitecture | null;
  training?: ModelTraining | null;
  class_counts?: Record<string, number> | null;
  test_metrics?: {
    selected_model?: string;
    results?: Record<string, ModelMetrics>;
  } | null;
  cross_validation?: CrossValidation | null;
  ablation?: Record<string, AblationResult> | null;
}

export interface FieldViolation {
  field?: string;
  message?: string;
  type?: string;
}

export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    path?: string;
    timestamp?: string;
    details?: FieldViolation[];
  };
}

export interface CareerNamedOption {
  name: string;
  description: string;
}

export interface CareerCategoryOption {
  name: string;
  category: string;
}

export interface CareerOptions {
  occupation_count: number;
  score_note: string;
  interests: CareerNamedOption[];
  skills: CareerCategoryOption[];
  abilities: CareerCategoryOption[];
  subjects: CareerNamedOption[];
  tech_areas: CareerNamedOption[];
  software_tools: string[];
}

export interface CareerRecommendation {
  occupation_code: string;
  title: string;
  score: number;
  description: string;
  explanation: string;
  matching_skills: string[];
  skills_to_improve: string[];
  relevant_abilities: string[];
  matching_abilities: string[];
  matching_interests: string[];
  matching_subjects: string[];
  related_software: string[];
}

export interface CareerRecommendationResponse {
  occupation_count: number;
  recommendations: CareerRecommendation[];
  score_note: string;
}

export interface CareerProfileInput {
  interests: string[];
  skills: string[];
  abilities: string[];
  subjects: string[];
  techAreas: string[];
  softwareTools: string[];
}
