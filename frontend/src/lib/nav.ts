import type { ReviewCounts } from '../api/types'
import {
  IconAlertCircle, IconBookmark, IconBookOpen, IconCalendar, IconClipboardCheck, IconFileText,
  IconHeadphones, IconLayers, IconMap, IconPenLine, IconRepeat, IconSliders, IconTrendingUp,
} from '../components/Icons'

export interface NavItem {
  to: string
  label: string
  Icon: typeof IconCalendar
}
export interface NavSection extends NavItem {
  children?: NavItem[]
}

/** Seven places to go. The pages inside "Luyện tập" and "Ôn lại" open under them in the menu. */
export const NAV: NavSection[] = [
  { to: '/', label: 'Hôm nay', Icon: IconCalendar },
  { to: '/path', label: 'Lộ trình', Icon: IconMap },
  { to: '/practice', label: 'Luyện tập', Icon: IconPenLine, children: [
    { to: '/practice/listening', label: 'Nghe', Icon: IconHeadphones },
    { to: '/practice/structures', label: 'Ngữ pháp', Icon: IconSliders },
    { to: '/practice/reading', label: 'Đọc', Icon: IconFileText },
    { to: '/dictation', label: 'Chép chính tả', Icon: IconPenLine },
    { to: '/conjugation', label: 'Chia động từ', Icon: IconRepeat },
  ] },
  { to: '/review', label: 'Ôn lại', Icon: IconRepeat, children: [
    { to: '/vocab', label: 'Từ vựng', Icon: IconLayers },
    { to: '/mistakes', label: 'Sổ lỗi sai', Icon: IconAlertCircle },
    { to: '/bookmarks', label: 'Câu đã lưu', Icon: IconBookmark },
  ] },
  { to: '/knowledge', label: 'Kiến thức', Icon: IconBookOpen },
  { to: '/exam', label: 'Thi thử', Icon: IconClipboardCheck },
  { to: '/progress', label: 'Tiến độ', Icon: IconTrendingUp },
]

const within = (to: string, path: string) => path === to || (to !== '/' && path.startsWith(to + '/'))

export const inSection = (section: NavSection, path: string): boolean =>
  within(section.to, path) || Boolean(section.children?.some((c) => within(c.to, path)))

/** Red means "something to review". Saved questions are only a collection, so theirs is grey. */
export function badgeFor(to: string, counts: ReviewCounts | undefined) {
  if (!counts) return null
  const badge = {
    '/review': { count: counts.vocab + counts.mistakes, label: 'mục cần ôn lại' },
    '/vocab': { count: counts.vocab, label: 'thẻ đến hạn' },
    '/mistakes': { count: counts.mistakes, label: 'câu cần ôn' },
    '/bookmarks': { count: counts.bookmarks, label: 'câu đã lưu', quiet: true },
  }[to]
  return badge && badge.count > 0 ? badge : null
}
