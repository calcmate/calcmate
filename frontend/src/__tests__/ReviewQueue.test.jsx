import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import ReviewQueue from '../pages/ReviewQueue.jsx'
import * as apiClient from '../api/client.js'

// CQ-16: 사람 검토·승인 큐 화면 — HOLD·후보·불일치 목록 표시와 승인/거부 결정 호출.

const ITEMS = [
  {
    id: 'hold:hold-calc', kind: 'hold', slug: 'hold-calc', status: 'pending',
    title: 'hold-calc — HOLD (법적 검증 대기)', detail: 'REVIEW', overwrite_approved: false,
  },
  {
    id: 'regression:calc-ok:1.0.0-candidate', kind: 'candidate', slug: 'calc-ok', status: 'pending',
    title: 'calc-ok — 새 버전 후보 1.0.0-candidate', detail: 'MATCH', overwrite_approved: false,
    approved_version: '1.0.0', candidate_version: '1.0.0-candidate',
  },
  {
    id: 'regression:calc-bad:2.0.0-candidate', kind: 'mismatch', slug: 'calc-bad', status: 'approved',
    title: 'calc-bad — 회귀 불일치', detail: 'MISMATCH', overwrite_approved: false,
    decision: { decision: 'approve', actor_id: 'admin-1' },
  },
]

function queueResponse(items = ITEMS) {
  const counts = { pending: 2, approved: 1, rejected: 0 }
  return { success: true, data: { items, counts }, error: null, request_id: 'q1' }
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ReviewQueue (CQ-16)', () => {
  it('renders the title, items and counts', async () => {
    vi.spyOn(apiClient, 'getReviewQueue').mockResolvedValue(queueResponse())
    render(<ReviewQueue />)
    await waitFor(() => expect(screen.getByText('🧾 사람 검토·승인 큐')).toBeInTheDocument())
    expect(screen.getByText(/hold-calc — HOLD/)).toBeInTheDocument()
    expect(screen.getByText(/calc-ok — 새 버전 후보/)).toBeInTheDocument()
    expect(screen.getByText(/calc-bad — 회귀 불일치/)).toBeInTheDocument()
    expect(screen.getByText(/검토 대기 2 · 승인 1 · 거부 0/)).toBeInTheDocument()
  })

  it('shows only pending items with approve/reject buttons', async () => {
    vi.spyOn(apiClient, 'getReviewQueue').mockResolvedValue(queueResponse())
    render(<ReviewQueue />)
    await waitFor(() => expect(screen.getByText(/calc-ok — 새 버전 후보/)).toBeInTheDocument())
    // 2 pending items × 2 buttons each = 4 buttons (refresh button not a 승인/거부 button)
    expect(screen.getAllByRole('button', { name: '승인' }).length).toBe(2)
    expect(screen.getAllByRole('button', { name: '거부' }).length).toBe(2)
    expect(screen.getByText(/승인됨/)).toBeInTheDocument()
  })

  it('calls the decision API on approve and reloads', async () => {
    vi.spyOn(apiClient, 'getReviewQueue').mockResolvedValue(queueResponse())
    const decideSpy = vi.spyOn(apiClient, 'postReviewQueueDecision').mockResolvedValue({
      success: true, data: { ok: true, overwrite_approved: false, approved_version_unchanged: true },
      error: null, request_id: 'q2',
    })
    render(<ReviewQueue />)
    await waitFor(() => expect(screen.getAllByRole('button', { name: '승인' }).length).toBe(2))
    fireEvent.click(screen.getAllByRole('button', { name: '승인' })[0])
    await waitFor(() => expect(decideSpy).toHaveBeenCalledWith('hold:hold-calc', 'approve'))
    await waitFor(() => expect(apiClient.getReviewQueue).toHaveBeenCalledTimes(2))
    expect(screen.getByText(/승인 결정을 기록했습니다/)).toBeInTheDocument()
  })

  it('shows an empty state when there are no items', async () => {
    vi.spyOn(apiClient, 'getReviewQueue').mockResolvedValue({
      success: true, data: { items: [], counts: { pending: 0, approved: 0, rejected: 0 } },
      error: null, request_id: 'q3',
    })
    render(<ReviewQueue />)
    await waitFor(() => expect(screen.getByText('검토할 항목이 없습니다.')).toBeInTheDocument())
  })

  it('shows the error UI on API failure', async () => {
    vi.spyOn(apiClient, 'getReviewQueue').mockResolvedValue({
      success: false, data: null, error: { code: 'NETWORK_ERROR', message: 'boom' }, request_id: null,
    })
    render(<ReviewQueue />)
    await waitFor(() => expect(screen.getByText('⚠ API 연결 실패')).toBeInTheDocument())
  })
})
