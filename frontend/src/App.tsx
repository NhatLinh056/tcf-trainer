import { useQuery } from '@tanstack/react-query'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api, unwrap } from './api/client'
import { useProfile } from './api/hooks'
import {
  IconAlertCircle,
  IconBook,
  IconBookmark,
  IconBookOpen,
  IconCalendar,
  IconClipboardCheck,
  IconFileText,
  IconHeadphones,
  IconLayers,
  IconMap,
  IconMoon,
  IconPenLine,
  IconRepeat,
  IconSettings,
  IconSliders,
  IconSun,
  IconTrendingUp,
} from './components/Icons'
import PageSkeleton from './components/Skeleton'
import { useTheme } from './lib/theme'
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

const THEME_OPTIONS = [
  { id: 'light', label: 'Sáng', Icon: IconSun },
  { id: 'sepia', label: 'Ấm', Icon: IconBook },
  { id: 'dark', label: 'Tối', Icon: IconMoon },
] as const

const SETUP_ROUTES = ['/onboarding', '/placement']

export default function App() {
  const profile = useProfile()
  const location = useLocation()
  const [theme, setTheme] = useTheme()
  const inSetup = SETUP_ROUTES.includes(location.pathname)
  const ready = Boolean(profile.data?.placement_done) && !inSetup

  const dueVocab = useQuery({
    queryKey: ['vocab-review'],
    queryFn: () => unwrap(api.GET('/api/vocab/review')),
    enabled: ready,
    retry: false,
  })
  const mistakes = useQuery({
    queryKey: ['mistakes', 'all', false],
    queryFn: () => unwrap(api.GET('/api/practice/mistakes', { params: { query: { limit: 100 } } })),
    enabled: ready,
    retry: false,
  })
  const bookmarks = useQuery({
    queryKey: ['bookmarks', 'all', 'all'],
    queryFn: () => unwrap(api.GET('/api/bookmarks', { params: { query: { limit: 200 } } })),
    enabled: ready,
    retry: false,
  })
  const badges: Record<string, number> = {
    '/vocab': Array.isArray(dueVocab.data) ? dueVocab.data.length : 0,
    '/mistakes': Array.isArray(mistakes.data) ? mistakes.data.length : 0,
    '/bookmarks': Array.isArray(bookmarks.data) ? bookmarks.data.length : 0,
  }

  if (profile.isError) {
    return (
      <main id="main-content" className="main" tabIndex={-1}>
        <h1>Không kết nối được với máy chủ</h1>
        <p className="error">{profile.error.message}</p>
        <p>Kiểm tra Docker Desktop đang chạy, rồi mở lại app.</p>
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

  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">Chuyển tới nội dung chính</a>
      <aside className="sidebar">
        <div className="sidebar-top">
          <div className="brand"><span className="brand-mark">TCF</span> Trainer</div>
          <div className="theme-switch" role="group" aria-label="Chế độ màu">
            {THEME_OPTIONS.map(({ id, label, Icon }) => (
              <button
                key={id}
                type="button"
                className={theme === id ? 'active' : undefined}
                aria-pressed={theme === id}
                onClick={() => setTheme(id)}
              >
                <Icon size={13} />
                <span>{label}</span>
              </button>
            ))}
          </div>
        </div>
        {!inSetup && (
          <nav className="nav" aria-label="Chính">
            {NAV.map(({ group, items }) => (
              <div key={group} className="nav-group">
                <p className="nav-label">{group}</p>
                {items.map(({ to, label, Icon }) => {
                  const count = badges[to] ?? 0
                  return (
                    <NavLink key={to} to={to} end={to === '/'}>
                      <span className="nav-item-label">
                        <Icon size={15} />
                        <span>{label}</span>
                      </span>
                      {count > 0 && <span className="nav-badge" aria-label={`${count} mục cần ôn`}>{count}</span>}
                    </NavLink>
                  )
                })}
              </div>
            ))}
            <NavLink className="nav-settings" to="/settings">
              <span className="nav-item-label">
                <IconSettings size={15} />
                <span>Cài đặt</span>
              </span>
            </NavLink>
          </nav>
        )}
      </aside>
      <main id="main-content" className="main" tabIndex={-1}>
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
    </div>
  )
}
