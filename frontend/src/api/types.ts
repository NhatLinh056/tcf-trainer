import type { components } from './schema'

type S = components['schemas']
export type Profile = S['ProfileOut']
export type ProfileIn = S['ProfileIn']
export type Question = S['QuestionOut']
export type AttemptResult = S['AttemptOut']
export type VocabEntry = S['EntryOut']
export type VocabCard = S['CardOut']
export type DictationDetail = S['DictationDetail']
export type DictationSummary = S['DictationSummary']
export type CheckResult = S['CheckOut']
export type TokenResult = S['TokenResult']
export type Mark = S['Mark']
export type GrammarNote = S['GrammarNoteOut']

export type Section = 'listening' | 'structures' | 'reading'
export type TaskKind = 'lesson' | 'vocab_review' | 'vocab_new' | Section | 'dictation'

export interface PlanTask {
  kind: TaskKind
  title_vi: string
  planned: number
  done: number
  item_ids: string[]
  remaining_ids?: string[]
}

export interface Today {
  day: string
  days_left: number | null
  streak: number
  tasks: PlanTask[]
  thin_sections: string[]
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

/** Vietnamese names of the content themes (the YAML packs use the French words). */
export const THEME_NAMES: Record<string, string> = {
  transports: 'Đi lại', logement: 'Nhà ở', travail: 'Công việc', santé: 'Sức khỏe',
  études: 'Học tập', loisirs: 'Giải trí', alimentation: 'Ăn uống', consommation: 'Mua sắm',
  environnement: 'Môi trường', médias: 'Truyền thông', administration: 'Thủ tục hành chính',
  relations: 'Gia đình, bạn bè', voyage: 'Du lịch', technologie: 'Công nghệ',
  société: 'Xã hội', quotidien: 'Đời sống hằng ngày', ville: 'Thành phố', personnel: 'Cá nhân',
}

export const themeName = (theme: string): string => THEME_NAMES[theme] ?? theme
