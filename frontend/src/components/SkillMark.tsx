import { SKILL_ICONS, skillOf } from '../lib/skills'

/** The coloured tile that identifies a skill. The name is always written beside it. */
export default function SkillMark({ kind, size = 'md' }: { kind: string; size?: 'sm' | 'md' }) {
  const skill = skillOf(kind)
  const Icon = SKILL_ICONS[skill]
  return (
    <span className={`skill-mark ${size}`} data-skill={skill} aria-hidden="true">
      <Icon size={size === 'sm' ? 14 : 18} />
    </span>
  )
}
