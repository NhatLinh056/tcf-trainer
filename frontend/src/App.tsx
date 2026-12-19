import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { useProfile } from './api/hooks'
import Dictation from './pages/Dictation'
import Onboarding from './pages/Onboarding'
import Placement from './pages/Placement'
import Practice from './pages/Practice'
import Settings from './pages/Settings'
import Today from './pages/Today'
import Vocab from './pages/Vocab'

const NAV = [
  { to: '/', label: 'Hôm nay' },
  { to: '/practice/listening', label: 'Nghe' },
  { to: '/dictation', label: 'Chép chính tả' },
  { to: '/practice/structures', label: 'Ngữ pháp' },
  { to: '/practice/reading', label: 'Đọc' },
  { to: '/vocab', label: 'Từ vựng' },
  { to: '/settings', label: 'Cài đặt' },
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
        <div className="brand">TCF <span>Trainer</span></div>
        {!inSetup && (
          <nav className="nav" aria-label="Chính">
            {NAV.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.to === '/'}>
                {item.label}
              </NavLink>
            ))}
          </nav>
        )}
      </aside>
      <main className="main">
        <Routes>
          <Route path="/" element={<Today />} />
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
