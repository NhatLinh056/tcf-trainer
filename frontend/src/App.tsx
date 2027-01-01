import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api, unwrap } from './api/client'
import { useProfile } from './api/hooks'
import type { ReviewCounts } from './api/types'
import {
  IconAlertCircle,
  IconBook,
  IconBookmark,
  IconBookOpen,
  IconCalendar,
  IconClipboardCheck,
  IconFileText,
  IconHeadphones,
  IconKeyboard,
  IconLayers,
  IconMap,
  IconMinimize2,
  IconMoon,
  IconMoreHorizontal,
  IconPenLine,
  IconRepeat,
  IconSettings,
  IconSliders,
  IconSun,
  IconTrendingUp,
  IconX,
} from './components/Icons'
import ShortcutHelp from './components/ShortcutHelp'
import PageSkeleton from './components/Skeleton'
import { ToastProvider } from './components/Toast'
import { FocusModeProvider, useFocusMode } from './lib/focusMode'
import { useTheme } from './lib/theme'
import { localDay } from './lib/today'
import { useIsMobile } from './lib/useMediaQuery'
import Bookmarks from './pages/Bookmarks'
import Checkpoint from './pages/Checkpoint'
import Conjugation from './pages/Conjugation'
import Dictation from './pages/Dictation'
import Exam from './pages/Exam'
import Knowledge from './pages/Knowledge'
import Lesson from './pages/Lesson'
import Mistakes from './pages/Mistakes'
import Onboarding from './pages/Onboarding'
import Path from './pages/Path'
import Placement from './pages/Placement'
import Practice from './pages/Practice'
import Progress from './pages/Progress'
import Settings from './pages/Settings'
import Today from './pages/Today'
import Vocab from './pages/Vocab'

const NAV = [
  { group: 'Học', items: [
    { to: '/', label: 'Hôm nay', Icon: IconCalendar },
    { to: '/path', label: 'Lộ trình', Icon: IconMap },
    { to: '/knowledge', label: 'Kiến thức', Icon: IconBookOpen },
  ] },
  { group: 'Luyện', items: [
    { to: '/practice/listening', label: 'Nghe', Icon: IconHeadphones },
    { to: '/dictation', label: 'Chép chính tả', Icon: IconPenLine },
    { to: '/practice/structures', label: 'Ngữ pháp', Icon: IconSliders },
    { to: '/practice/reading', label: 'Đọc', Icon: IconFileText },
    { to: '/vocab', label: 'Từ vựng', Icon: IconLayers },
    { to: '/conjugation', label: 'Chia động từ', Icon: IconRepeat },
    { to: '/mistakes', label: 'Sổ lỗi sai', Icon: IconAlertCircle },
    { to: '/bookmarks', label: 'Câu đã lưu', Icon: IconBookmark },
  ] },
  { group: 'Thi', items: [
    { to: '/exam', label: 'Thi thử', Icon: IconClipboardCheck },
    { to: '/progress', label: 'Tiến độ', Icon: IconTrendingUp },
  ] },
]

/** Red means "something to review". Saved questions are only a collection, so theirs is grey. */
const BADGES: Record<string, { key: keyof ReviewCounts; label: string; quiet?: boolean }> = {
  '/vocab': { key: 'vocab', label: 'thẻ đến hạn' },
  '/mistakes': { key: 'mistakes', label: 'câu cần ôn' },
  '/bookmarks': { key: 'bookmarks', label: 'câu đã lưu', quiet: true },
}

function NavBadge({ to, counts }: { to: string; counts: ReviewCounts | undefined }) {
  const badge = BADGES[to]
  const count = badge && counts ? counts[badge.key] : 0
  if (!badge || !count) return null
  return (
    <span className={badge.quiet ? 'nav-badge quiet' : 'nav-badge'} aria-label={`${count} ${badge.label}`}>
      {count}
    </span>
  )
}

const THEME_OPTIONS = [
  { id: 'light', label: 'Sáng', Icon: IconSun },
  { id: 'sepia', label: 'Ấm', Icon: IconBook },
  { id: 'dark', label: 'Tối', Icon: IconMoon },
] as const

const SETUP_ROUTES = ['/onboarding', '/placement']

function AppShell() {
  const profile = useProfile()
  const location = useLocation()
  const [theme, setTheme] = useTheme()
  const isMobile = useIsMobile()
  const { focused, setFocused } = useFocusMode()
  const [shortcutsOpen, setShortcutsOpen] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(false)

  const inSetup = SETUP_ROUTES.includes(location.pathname)
  const ready = Boolean(profile.data?.placement_done) && !inSetup
  const isFocusActive = focused && !inSetup

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.metaKey || e.ctrlKey || e.altKey) return
      const target = e.target as HTMLElement | null
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return
      }
      if (e.key === '?') {
        e.preventDefault()
        setShortcutsOpen((v) => !v)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  useEffect(() => {
    if (!drawerOpen) return
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') setDrawerOpen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [drawerOpen])

  const counts = useQuery({
    queryKey: ['review-counts'],
    queryFn: () => unwrap(api.GET('/api/review-counts', { params: { query: { day: localDay() } } })),
    enabled: ready,
    retry: false,
    refetchOnWindowFocus: true, // cards fall due while the app sits in the background
  }).data
  const inPractice = location.pathname.startsWith('/practice')

  if (profile.isError) {
    return (
      <main id="main-content" className="main" tabIndex={-1}>
        <h1>Không kết nối được với máy chủ</h1>
        <p className="error">{profile.error.message}</p>
        <p>Kiểm tra Docker Desktop đang chạy, rồi thử lại.</p>
        <button
          type="button"
          disabled={profile.isFetching}
          aria-busy={profile.isFetching}
          onClick={() => void profile.refetch()}
        >
          Thử lại
        </button>
      </main>
    )
  }
  if (!profile.data) {
    return (
      <main id="main-content" className="main" tabIndex={-1}>
        <PageSkeleton lines={5} />
      </main>
    )
  }

  if (!profile.data.placement_done && !inSetup) return <Navigate to="/onboarding" replace />

  const themeSwitch = (
    <div className="theme-switch" role="group" aria-label="Chế độ màu">
      {THEME_OPTIONS.map(({ id, label, Icon }) => (
        <button
          key={id}
          type="button"
          className={theme === id ? 'active' : undefined}
          aria-pressed={theme === id}
          title={label}
          onClick={() => setTheme(id)}
        >
          <Icon size={15} />
          <span className="sr-only">{label}</span>
        </button>
      ))}
    </div>
  )

  return (
    <div className={`shell${isFocusActive ? ' shell-focus' : ''}${isMobile && !inSetup && !isFocusActive ? ' shell-mobile-nav' : ''}`}>
      <a className="skip-link" href="#main-content">Chuyển tới nội dung chính</a>

      {!isMobile && !isFocusActive && (
        <aside className="sidebar">
          <div className="sidebar-top">
            <div className="cover-label">
              <span className="brand">TCF Trainer</span>
              {!inSetup && <span className="cover-goal">Mục tiêu {profile.data.target_level}</span>}
            </div>
          </div>
          {!inSetup && (
            <nav className="nav" aria-label="Chính">
              {NAV.map(({ group, items }) => (
                <div key={group} className="nav-group">
                  <p className="nav-label">{group}</p>
                  {items.map(({ to, label, Icon }) => (
                    <NavLink key={to} to={to} end={to === '/'}>
                      <span className="nav-item-label">
                        <Icon size={15} />
                        <span>{label}</span>
                      </span>
                      <NavBadge to={to} counts={counts} />
                    </NavLink>
                  ))}
                </div>
              ))}
              <div className="nav-footer">
                <NavLink className="nav-settings" to="/settings">
                  <span className="nav-item-label">
                    <IconSettings size={15} />
                    <span>Cài đặt</span>
                  </span>
                </NavLink>
                <button
                  type="button"
                  className="nav-shortcut-btn"
                  onClick={() => setShortcutsOpen(true)}
                >
                  <span className="nav-item-label">
                    <IconKeyboard size={15} />
                    <span>Phím tắt</span>
                  </span>
                  <kbd className="kbd">?</kbd>
                </button>
              </div>
            </nav>
          )}
          {themeSwitch}
        </aside>
      )}

      {isMobile && !isFocusActive && (
        <header className="mobile-header">
          <span className="brand">TCF Trainer</span>
          {themeSwitch}
        </header>
      )}

      <main id="main-content" className="main" tabIndex={-1}>
        {isFocusActive && (
          <div className="focus-exit-bar">
            <button
              type="button"
              className="secondary small button-icon"
              onClick={() => setFocused(false)}
            >
              <IconMinimize2 size={14} />
              <span>Thoát tập trung</span>
            </button>
          </div>
        )}
        <Routes>
          <Route path="/" element={<Today />} />
          <Route path="/path" element={<Path />} />
          <Route path="/path/:unitId/checkpoint" element={<Checkpoint />} />
          <Route path="/knowledge" element={<Knowledge />} />
          <Route path="/exam" element={<Exam />} />
          <Route path="/progress" element={<Progress />} />
          <Route path="/knowledge/:noteId" element={<Lesson />} />
          <Route path="/onboarding" element={<Onboarding />} />
          <Route path="/placement" element={<Placement />} />
          <Route path="/practice/:section" element={<Practice />} />
          <Route path="/dictation" element={<Dictation />} />
          <Route path="/vocab" element={<Vocab />} />
          <Route path="/conjugation" element={<Conjugation />} />
          <Route path="/mistakes" element={<Mistakes />} />
          <Route path="/bookmarks" element={<Bookmarks />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>

      {isMobile && !inSetup && !isFocusActive && (
        <>
          <nav className="mobile-bottom-nav" aria-label="Chính">
            <NavLink to="/" end onClick={() => setDrawerOpen(false)}>
              <IconCalendar size={18} />
              <span>Hôm nay</span>
            </NavLink>
            <NavLink
              to="/practice/listening"
              className={inPractice ? 'active' : undefined}
              onClick={() => setDrawerOpen(false)}
            >
              <IconHeadphones size={18} />
              <span>Luyện</span>
            </NavLink>
            <NavLink to="/vocab" onClick={() => setDrawerOpen(false)}>
              <span className="mobile-icon-wrap">
                <IconLayers size={18} />
                {Boolean(counts?.vocab) && <span className="mobile-dot" aria-hidden="true" />}
              </span>
              <span>Từ vựng</span>
            </NavLink>
            <NavLink to="/exam" onClick={() => setDrawerOpen(false)}>
              <IconClipboardCheck size={18} />
              <span>Thi thử</span>
            </NavLink>
            <button
              type="button"
              className={drawerOpen ? 'mobile-more-btn active' : 'mobile-more-btn'}
              aria-expanded={drawerOpen}
              aria-controls="mobile-drawer"
              onClick={() => setDrawerOpen((v) => !v)}
            >
              <span className="mobile-icon-wrap">
                <IconMoreHorizontal size={18} />
                {Boolean(counts?.mistakes) && <span className="mobile-dot" aria-hidden="true" />}
              </span>
              <span>Thêm</span>
            </button>
          </nav>

          {drawerOpen && (
            <div className="drawer-backdrop" onClick={() => setDrawerOpen(false)}>
              <div
                id="mobile-drawer"
                className="mobile-drawer"
                role="dialog"
                aria-modal="true"
                aria-label="Danh mục học tập"
                onClick={(e) => e.stopPropagation()}
              >
                <div className="drawer-head">
                  <strong>Danh mục</strong>
                  <button
                    type="button"
                    className="icon-btn"
                    aria-label="Đóng menu"
                    onClick={() => setDrawerOpen(false)}
                  >
                    <IconX size={16} />
                  </button>
                </div>
                <div className="drawer-body">
                  {NAV.map(({ group, items }) => (
                    <div key={group} className="drawer-group">
                      <p className="nav-label">{group}</p>
                      <div className="drawer-grid">
                        {items.map(({ to, label, Icon }) => (
                          <NavLink key={to} to={to} end={to === '/'} onClick={() => setDrawerOpen(false)}>
                            <span className="nav-item-label">
                              <Icon size={15} />
                              <span>{label}</span>
                            </span>
                            <NavBadge to={to} counts={counts} />
                          </NavLink>
                        ))}
                      </div>
                    </div>
                  ))}
                  <div className="drawer-footer">
                    <NavLink to="/settings" onClick={() => setDrawerOpen(false)}>
                      <span className="nav-item-label">
                        <IconSettings size={15} />
                        <span>Cài đặt</span>
                      </span>
                    </NavLink>
                    <button
                      type="button"
                      className="secondary small button-icon"
                      onClick={() => {
                        setDrawerOpen(false)
                        setShortcutsOpen(true)
                      }}
                    >
                      <IconKeyboard size={14} />
                      <span>Phím tắt</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}

      <ShortcutHelp open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} />
    </div>
  )
}

export default function App() {
  return (
    <ToastProvider>
      <FocusModeProvider>
        <AppShell />
      </FocusModeProvider>
    </ToastProvider>
  )
}
