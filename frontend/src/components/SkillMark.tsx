import { SKILL_ICONS, skillOf } from '../lib/skills'
import { IconClipboardCheck, IconRepeat } from './Icons'

/** Tasks of the day that are not one skill keep the colour of lessons, with an icon of their own. */
const TASK_ICONS: Record<string, typeof IconRepeat> = { mistakes: IconRepeat, checkpoint: IconClipboardCheck }

/** The coloured tile that identifies a skill. The name is always written beside it. */
export default function SkillMark({ kind, size = 'md' }: { kind: string; size?: 'sm' | 'md' }) {
  const skill = skillOf(kind)
  const Icon = TASK_ICONS[kind] ?? SKILL_ICONS[skill]
  return (
    <span className={`skill-mark ${size}`} data-skill={skill} aria-hidden="true">
      <Icon size={size === 'sm' ? 14 : 18} />
    </span>
  )
}
