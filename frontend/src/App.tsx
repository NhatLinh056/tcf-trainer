import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { useProfile } from './api/hooks'
import Checkpoint from './pages/Checkpoint'
import Dictation from './pages/Dictation'
import Exam from './pages/Exam'
import Knowledge from './pages/Knowledge'
import Lesson from './pages/Lesson'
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

  const inSetup = SETUP_ROUTES.includes(location.pathname)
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
                {items.map((item) => (
                  <NavLink key={item.to} to={item.to} end={item.to === '/'}>
                    {item.label}
                  </NavLink>
                ))}
              </div>
            ))}
            <NavLink className="nav-settings" to="/settings">Cài đặt</NavLink>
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
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  )
}
