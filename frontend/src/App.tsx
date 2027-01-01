import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api, unwrap } from './api/client'
import { useProfile } from './api/hooks'
import type { ReviewCounts } from './api/types'
import {
  IconBook, IconCalendar, IconKeyboard, IconMap, IconMinimize2, IconMoon, IconMoreHorizontal,
  IconPenLine, IconRepeat, IconSearch, IconSettings, IconSun, IconX,
} from './components/Icons'
import QuickFind from './components/QuickFind'
import ShortcutHelp from './components/ShortcutHelp'
import PageSkeleton from './components/Skeleton'
import { ToastProvider } from './components/Toast'
import { FocusModeProvider, useFocusMode } from './lib/focusMode'
import { badgeFor, inSection, NAV, type NavItem } from './lib/nav'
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
import PracticeHub from './pages/PracticeHub'
import Progress from './pages/Progress'
import Review from './pages/Review'
import Settings from './pages/Settings'
import Today from './pages/Today'
import Vocab from './pages/Vocab'

function NavRow({ item, counts, onClick }: {
  item: NavItem; counts: ReviewCounts | undefined; onClick?: () => void
}) {
  const { to, label, Icon } = item
  const badge = badgeFor(to, counts)
  return (
    <NavLink to={to} end={to === '/' || to === '/practice'} onClick={onClick}>
      <span className="nav-item-label">
        <Icon size={15} />
        <span>{label}</span>
      </span>
      {badge && (
        <span className={badge.quiet ? 'nav-badge quiet' : 'nav-badge'} aria-label={`${badge.count} ${badge.label}`}>
          {badge.count}
        </span>
      )}
    </NavLink>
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
  const [finding, setFinding] = useState(false)

  const inSetup = SETUP_ROUTES.includes(location.pathname)
  const ready = Boolean(profile.data?.placement_done) && !inSetup
  const isFocusActive = focused && !inSetup

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'k' && ready) {
        e.preventDefault()
        setFinding((v) => !v)
        return
      }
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
      } else if (e.key === '/' && ready) {
        e.preventDefault()
        setFinding(true)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [ready])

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
  const at = location.pathname
  const openSection = (to: string) => NAV.some((s) => s.to === to && inSection(s, at))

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
              <button type="button" className="find-open" onClick={() => setFinding(true)}>
                <IconSearch size={15} />
                <span>Tìm nhanh</span>
                <kbd className="kbd">/</kbd>
              </button>
              {NAV.map((section) => {
                const open = Boolean(section.children) && inSection(section, at)
                return (
                  <div key={section.to} className={open ? 'nav-section open' : 'nav-section'}>
                    <NavRow item={section} counts={counts} />
                    {open && (
                      <div className="nav-children">
                        {section.children?.map((c) => <NavRow key={c.to} item={c} counts={counts} />)}
                      </div>
                    )}
                  </div>
                )
              })}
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
          {!inSetup && (
            <button type="button" className="find-open" aria-label="Tìm nhanh" onClick={() => setFinding(true)}>
              <IconSearch size={19} />
            </button>
          )}
          {inSetup && themeSwitch}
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
          <Route path="/practice" element={<PracticeHub />} />
          <Route path="/review" element={<Review />} />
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
            <NavLink to="/practice" className={openSection('/practice') ? 'active' : undefined} onClick={() => setDrawerOpen(false)}>
              <IconPenLine size={18} />
              <span>Luyện tập</span>
            </NavLink>
            <NavLink to="/review" className={openSection('/review') ? 'active' : undefined} onClick={() => setDrawerOpen(false)}>
              <span className="mobile-icon-wrap">
                <IconRepeat size={18} />
                {Boolean(badgeFor('/review', counts)) && <span className="mobile-dot" aria-hidden="true" />}
              </span>
              <span>Ôn lại</span>
            </NavLink>
            <NavLink to="/path" onClick={() => setDrawerOpen(false)}>
              <IconMap size={18} />
              <span>Lộ trình</span>
            </NavLink>
            <button
              type="button"
              className={drawerOpen ? 'mobile-more-btn active' : 'mobile-more-btn'}
              aria-expanded={drawerOpen}
              aria-controls="mobile-drawer"
              onClick={() => setDrawerOpen((v) => !v)}
            >
              <IconMoreHorizontal size={18} />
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
                  <div className="drawer-group">
                    <div className="drawer-grid">
                      {NAV.filter((n) => !n.children).map((n) => (
                        <NavRow key={n.to} item={n} counts={counts} onClick={() => setDrawerOpen(false)} />
                      ))}
                    </div>
                  </div>
                  {NAV.filter((n) => n.children).map((n) => (
                    <div key={n.to} className="drawer-group">
                      <p className="nav-label">{n.label}</p>
                      <div className="drawer-grid">
                        {n.children?.map((c) => (
                          <NavRow key={c.to} item={c} counts={counts} onClick={() => setDrawerOpen(false)} />
                        ))}
                      </div>
                    </div>
                  ))}
                  <div className="drawer-theme">
                    <span>Màu giao diện</span>
                    {themeSwitch}
                  </div>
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

      {finding && <QuickFind onClose={() => setFinding(false)} />}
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
