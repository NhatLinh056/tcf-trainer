import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import QuickFind from './QuickFind'

function Where() {
  const { pathname, search } = useLocation()
  return <p>{decodeURIComponent(pathname + search)}</p>
}

function open() {
  const onClose = vi.fn()
  mockApi({
    'GET /api/grammar-notes': () => [
      { id: 'gn-neg', title: 'La négation', level: 'A2', body_md: 'ne pas', kind: 'grammar' },
    ],
    'GET /api/vocab/entries': () => ({ total: 1, items: [{ id: 'v1', fr: 'le loyer', vi: 'tiền thuê nhà' }] }),
  })
  renderWithProviders(<Routes><Route path="*" element={<><Where /><QuickFind onClose={onClose} /></>} /></Routes>, '/')
  return onClose
}

it('finds a page without accents and opens it with Enter', async () => {
  const onClose = open()
  await userEvent.type(screen.getByRole('combobox'), 'so loi')
  expect(screen.getByRole('option', { name: /Sổ lỗi sai/ })).toHaveAttribute('aria-selected', 'true')
  await userEvent.keyboard('{Enter}')
  expect(onClose).toHaveBeenCalled()
  expect(screen.getByText('/mistakes')).toBeInTheDocument()
})

it('finds lessons and words, and the arrow keys move between them', async () => {
  open()
  await userEvent.type(screen.getByRole('combobox'), 'neg')
  expect(await screen.findByRole('option', { name: /La négation/ })).toBeInTheDocument()
  const word = await screen.findByRole('option', { name: /le loyer/ })
  await userEvent.keyboard('{ArrowUp}')
  expect(word).toHaveAttribute('aria-selected', 'true')
  await userEvent.keyboard('{Enter}')
  expect(screen.getByText('/vocab?tab=book&q=le loyer')).toBeInTheDocument()
})
