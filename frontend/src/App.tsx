import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api, unwrap } from './api/client'
import { useProfile } from './api/hooks'
import { applyTheme, getSavedTheme, type Theme } from './lib/theme'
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
    { to: '/', label: 'Hôm nay' },
    { to: '/path', label: 'Lộ trình' },
    { to: '/knowledge', label: 'Kiến thức' },
  ] },
  { group: 'Luyện', items: [
    { to: '/practice/listening', label: 'Nghe' },
    { to: '/dictation', label: 'Chép chính tả' },
    { to: '/practice/structures', label: 'Ngữ pháp' },
    { to: '/practice/reading', label: 'Đọc' },
    { to: '/vocab', label: 'Từ vựng' },
    { to: '/conjugation', label: 'Chia động từ' },
    { to: '/mistakes', label: 'Sổ lỗi sai' },
    { to: '/bookmarks', label: 'Câu đã lưu' },
  ] },
  { group: 'Thi', items: [
    { to: '/exam', label: 'Thi thử' },
    { to: '/progress', label: 'Tiến độ' },
  ] },
]

const SETUP_ROUTES = ['/onboarding', '/placement']

export default function App() {
  const profile = useProfile()
  const location = useLocation()
  const [theme, setTheme] = useState<Theme>(() => getSavedTheme())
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
      <main className="main">
        <h1>Không kết nối được với máy chủ</h1>
        <p className="error">{profile.error.message}</p>
        <p>Kiểm tra Docker Desktop đang chạy, rồi mở lại app.</p>
      </main>
    )
  }
  if (!profile.data) return <main className="main muted">Đang tải…</main>

  if (!profile.data.placement_done && !inSetup) return <Navigate to="/onboarding" replace />

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">TCF</span> Trainer</div>
        {!inSetup && (
          <nav className="nav" aria-label="Chính">
            {NAV.map(({ group, items }) => (
              <div key={group} className="nav-group">
                <p className="nav-label">{group}</p>
                {items.map((item) => {
                  const count = badges[item.to] ?? 0
                  return (
                    <NavLink key={item.to} to={item.to} end={item.to === '/'}>
                      <span>{item.label}</span>
                      {count > 0 && <span className="nav-badge" aria-label={`${count} mục cần ôn`}>{count}</span>}
                    </NavLink>
                  )
                })}
              </div>
            ))}
            <NavLink className="nav-settings" to="/settings">Cài đặt</NavLink>
            <div className="theme-switch" role="group" aria-label="Chế độ màu">
              {([
                { id: 'light', label: 'Sáng' },
                { id: 'sepia', label: 'Ấm' },
                { id: 'dark', label: 'Tối' },
              ] as const).map((t) => (
                <button
                  key={t.id}
                  type="button"
                  className={theme === t.id ? 'active' : undefined}
                  aria-pressed={theme === t.id}
                  onClick={() => { applyTheme(t.id); setTheme(t.id) }}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </nav>
        )}
      </aside>
      <main className="main">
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
