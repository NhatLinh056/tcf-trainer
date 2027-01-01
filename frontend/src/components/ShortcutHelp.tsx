import { useEffect } from 'react'
import { IconKeyboard, IconX } from './Icons'

const GROUPS = [
  {
    title: 'Luyện câu hỏi',
    items: [
      { keys: '1–4 / A–D', desc: 'Chọn đáp án nhanh' },
      { keys: 'Enter', desc: 'Sang câu tiếp sau khi đã xem giải thích' },
      { keys: 'R', desc: 'Nghe lại đoạn âm thanh (phần Nghe)' },
    ],
  },
  {
    title: 'Chép chính tả & Điền khuyết',
    items: [
      { keys: 'Ctrl (nhấn đơn)', desc: 'Nghe lại câu hiện tại' },
      { keys: 'Enter', desc: 'Kiểm tra hoặc sang câu tiếp' },
      { keys: 'Tab', desc: 'Nhảy sang ô trống kế tiếp (Điền khuyết)' },
    ],
  },
  {
    title: 'Từ vựng',
    items: [
      { keys: 'Ctrl (nhấn đơn)', desc: 'Nghe lại từ (chế độ Nghe rồi gõ)' },
      { keys: 'Esc', desc: 'Đóng hộp tra từ điển' },
    ],
  },
  {
    title: 'Chung',
    items: [
      { keys: '/ hoặc Ctrl K', desc: 'Tìm nhanh trang, bài ngữ pháp, từ vựng' },
      { keys: '?', desc: 'Mở / đóng bảng phím tắt này' },
      { keys: 'Esc', desc: 'Đóng hộp thoại hoặc menu thêm' },
    ],
  },
]

export default function ShortcutHelp({ open, onClose }: { open: boolean; onClose: () => void }) {
  useEffect(() => {
    if (!open) return
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-label="Phím tắt"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-head">
          <h2 className="feedback-title">
            <IconKeyboard size={18} />
            <span>Phím tắt</span>
          </h2>
          <button type="button" className="icon-btn" aria-label="Đóng" onClick={onClose}>
            <IconX size={16} />
          </button>
        </div>
        <div className="shortcut-groups">
          {GROUPS.map((group) => (
            <section key={group.title} className="shortcut-group">
              <h3>{group.title}</h3>
              <ul>
                {group.items.map((item) => (
                  <li key={item.keys}>
                    <kbd className="kbd">{item.keys}</kbd>
                    <span>{item.desc}</span>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </div>
    </div>
  )
}
