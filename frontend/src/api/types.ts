import type { components } from './schema'

type S = components['schemas']
export type Profile = S['ProfileOut']
export type ProfileIn = S['ProfileIn']
export type CurrentLevel = S['LevelIn']['level']
export type Question = S['QuestionOut']
export type AttemptResult = S['AttemptOut']
export type VocabEntry = S['EntryOut']
export type VocabCard = S['CardOut']
export type LexiconInfo = S['LexiconInfoOut']
export type Mistake = S['MistakeOut']
export type ConjugationDrill = S['ConjugationDrillOut']
export type EloPoint = S['EloPoint']
export type ExamReadiness = S['ExamReadiness']
export type ActiveExam = S['ActiveExamOut']
export type FormatCount = S['FormatCount']
export type FlaggedQuestion = S['FlaggedQuestionOut']
export type ExamReviewItem = S['ExamReviewItemOut']
export type Bookmark = S['BookmarkOut']
export type ReviewCounts = S['ReviewCountsOut']
export type FilterBucket = S['FilterBucket']
export type PracticeFilters = S['PracticeFiltersOut']
export type ClozePart = S['ClozePart']
export type ClozePrompt = S['ClozePromptOut']
export type ClozeBlankResult = S['ClozeBlankResult']
export type ClozeCheckResult = S['ClozeCheckOut']

export const FORMAT_NAMES: Record<string, string> = {
  dialogue: 'Hội thoại',
  announcement: 'Thông báo',
  voicemail: 'Thư thoại',
  interview: 'Phỏng vấn',
  news: 'Bản tin',
  notice: 'Bảng thông báo',
  email: 'Email',
  ad: 'Quảng cáo',
  article: 'Bài báo',
  letter: 'Thư',
  quick_check: 'Kiểm tra nhanh',
}
export type DictationDetail = S['DictationDetail']
export type DictationSummary = S['DictationSummary']
export type CheckResult = S['CheckOut']
export type TokenResult = S['TokenResult']
export type Mark = S['Mark']
export type GrammarNote = S['GrammarNoteOut']
export type GrammarNoteSummary = S['GrammarNoteSummary']
export type RelatedQuestion = S['RelatedQuestionOut']
export type Refresher = S['RefresherOut']
export type VerbTable = S['VerbTableOut']

export type Section = 'listening' | 'structures' | 'reading'
export type TaskKind = 'lesson' | 'vocab_review' | 'vocab_new' | Section | 'dictation'
  | 'mistakes' | 'checkpoint'

export interface PlanTask {
  kind: TaskKind
  title_vi: string
  planned: number
  done: number
  /** Estimated minutes for what is left. */
  minutes?: number
  item_ids: string[]
  remaining_ids?: string[]
}

export interface Today {
  day: string
  days_left: number | null
  streak: number
  tasks: PlanTask[]
  thin_sections: string[]
  external_listening_minutes?: number
  /** The mock exam it is time to take, if any. */
  exam_suggestion?: string | null
}

export interface SectionStats {
  rating: number
  level: string
  attempts_14d: number
  accuracy_14d: number | null
}

export type StatsSummary = Record<Section, SectionStats>

export const SECTION_NAMES: Record<string, string> = {
  listening: 'Nghe', structures: 'Ngữ pháp', reading: 'Đọc', dictation: 'Chép chính tả',
}

/** Two mock exams are drawn at random from the practice questions; the others are written ones. */
export const formName = (form: string) =>
  ({ MIX: 'Đề trộn', MINI: 'Đề ngắn' })[form] ?? `Đề ${form}`

/** Vietnamese names of the content themes (the YAML packs use the French words). */
export const THEME_NAMES: Record<string, string> = {
  transports: 'Đi lại', logement: 'Nhà ở', travail: 'Công việc', santé: 'Sức khỏe',
  études: 'Học tập', loisirs: 'Giải trí', alimentation: 'Ăn uống', consommation: 'Mua sắm',
  environnement: 'Môi trường', médias: 'Truyền thông', administration: 'Thủ tục hành chính',
  relations: 'Gia đình, bạn bè', voyage: 'Du lịch', technologie: 'Công nghệ',
  société: 'Xã hội', quotidien: 'Đời sống hằng ngày', ville: 'Thành phố', personnel: 'Cá nhân',
  sciences: 'Khoa học', culture: 'Văn hóa',
}

export const themeName = (theme: string): string => THEME_NAMES[theme] ?? theme
