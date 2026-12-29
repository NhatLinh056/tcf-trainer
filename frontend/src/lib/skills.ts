import {
  IconBookOpen, IconFileText, IconHeadphones, IconLayers, IconPenLine, IconSliders,
} from '../components/Icons'

/** Each skill has one icon and one colour, like the coloured covers French pupils use per subject.
 *  The colour comes from `data-skill` in index.css, which sets `--skill`. */
export type Skill = 'lesson' | 'listening' | 'structures' | 'reading' | 'dictation' | 'vocab'

export const SKILL_ICONS: Record<Skill, typeof IconBookOpen> = {
  lesson: IconBookOpen,
  listening: IconHeadphones,
  structures: IconSliders,
  reading: IconFileText,
  dictation: IconPenLine,
  vocab: IconLayers,
}

export function skillOf(kind: string): Skill {
  if (kind.startsWith('vocab')) return 'vocab'
  return kind in SKILL_ICONS ? (kind as Skill) : 'lesson'
}

export const skillColor = (kind: string) => `var(--skill-${skillOf(kind)})`
