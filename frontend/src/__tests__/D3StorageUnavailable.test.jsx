import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Calculators, { GenerateCalculatorPanel } from '../pages/Calculators.jsx'
import CurrentSiteCard from '../components/CurrentSiteCard.jsx'
import * as apiClient from '../api/client.js'

// D3 P0: 저장소 조회 실패(HTTP 503 + STORAGE_UNAVAILABLE)를 정상 빈 목록·"계산기 없음"과 구분하고,
// 저장 완료 후 Build 저장소 장애는 저장 결과와 분리해 표시한다.
const ADMIN = { success: true, data: { id: 'dev-admin', role: 'admin' }, error: null, request_id: 'u1' }
const ok = (data) => ({ success: true, data, error: null, request_id: 'r' })
const STORAGE_FAIL = {
  success: false, data: null, request_id: 'r',
  error: { code: 'STORAGE_UNAVAILABLE', message: '저장소를 읽을 수 없습니다. 변경된 것은 없습니다. 잠시 후 다시 시도하세요.' },
}
const BUILD_STORAGE = {
  ok: false, stage: 'storage_unavailable', snapshot_dir: null,
  message: '계산기는 저장되었지만 Build 대상을 저장소에서 확인하지 못했습니다. 다시 생성하거나 저장하지 말고, 새로고침해 상태를 확인한 뒤 Build를 다시 실행하세요.',
}

afterEach(() => {
  vi.restoreAllMocks()
})

function renderList() {
  return render(
    <MemoryRouter initialEntries={['/calculators']}>
      <Calculators />
    </MemoryRouter>
  )
}

describe('Calculators list — 저장소 장애 vs 정상 빈 목록', () => {
  it('정상 빈 목록은 0개로 표시하고 오류를 표시하지 않는다', async () => {
    vi.spyOn(apiClient, 'getCalculators').mockResolvedValue(ok({ calculators: [] }))
    renderList()
    expect(await screen.findByText(/총 0개 중 0개 표시/)).toBeInTheDocument()
    expect(screen.queryByText(/저장소를 읽을 수 없어/)).not.toBeInTheDocument()
  })

  it('STORAGE_UNAVAILABLE은 오류로 표시하고 빈 목록(0개)으로 보이지 않는다', async () => {
    vi.spyOn(apiClient, 'getCalculators').mockResolvedValue(STORAGE_FAIL)
    renderList()
    expect(await screen.findByText(/저장소를 읽을 수 없어 계산기 목록을 확인하지 못했습니다/)).toBeInTheDocument()
    expect(screen.getByText(/계산기가 없다는 뜻이 아닙니다/)).toBeInTheDocument()
    expect(screen.queryByText(/총 0개/)).not.toBeInTheDocument()
    expect(screen.queryByText(/API 연결 실패/)).not.toBeInTheDocument()
  })

  it('다른 실패는 기존 문구(API 연결 실패)를 유지한다', async () => {
    vi.spyOn(apiClient, 'getCalculators').mockResolvedValue({ success: false, data: null, error: { code: 'NETWORK_ERROR', message: 'boom' }, request_id: null })
    renderList()
    expect(await screen.findByText(/API 연결 실패/)).toBeInTheDocument()
  })
})

function mockSiteCard(calcRes) {
  vi.spyOn(apiClient, 'getGeneralSettings').mockResolvedValue(ok({ WORDPRESS_URL: 'https://wp.test' }))
  vi.spyOn(apiClient, 'getOperationsSettings').mockResolvedValue(ok({}))
  vi.spyOn(apiClient, 'getCalculators').mockResolvedValue(calcRes)
  render(<CurrentSiteCard sites={[]} currentSite={null} currentSiteId={null} onChange={() => {}} error={null} />)
}

describe('CurrentSiteCard — 조회 실패를 "계산기 없음"으로 표시하지 않음', () => {
  it('조회 실패 → Calculator (확인 불가)', async () => {
    mockSiteCard(STORAGE_FAIL)
    expect(await screen.findByText(/Calculator \(확인 불가\)/)).toBeInTheDocument()
  })

  it('정상 빈 목록 → Calculator 표시 없음(확인 불가 아님)', async () => {
    mockSiteCard(ok({ calculators: [] }))
    expect(await screen.findByText(/Platform: WordPress$/)).toBeInTheDocument()
    expect(screen.queryByText(/확인 불가/)).not.toBeInTheDocument()
  })

  it('계산기 있음 → Calculator', async () => {
    mockSiteCard(ok({ calculators: [{ slug: 'x' }] }))
    expect(await screen.findByText(/Platform: WordPress\s+\+\s+Calculator$/)).toBeInTheDocument()
  })
})

function jobRes(overrides) {
  return ok({ job_id: 'job-1', status: 'running', slug_or_name: 'P0', created_at: 't0', started_at: 't0',
              finished_at: null, error: null, result: null, ...overrides })
}

describe('저장 완료 후 Build 저장소 장애 — 저장 결과와 Build 결과 분리 표시', () => {
  it('Mode A 생성: 생성 완료와 Build 확인 불가를 함께(분리) 표시', async () => {
    vi.spyOn(apiClient, 'getCurrentUser').mockResolvedValue(ADMIN)
    vi.spyOn(apiClient, 'postCalculatorGenerate').mockResolvedValue({
      status: 200, body: ok({ job_id: 'job-1', status: 'queued' }) })
    vi.spyOn(apiClient, 'getCalculatorGenerationJob').mockResolvedValue(jobRes({
      status: 'succeeded',
      result: { slug: 'p0-calc', name: 'P0', saved: true, build: BUILD_STORAGE,
                message: '저장 완료 | 🧮 Build 미완료(storage_unavailable)' },
    }))
    render(<GenerateCalculatorPanel initialMode="A" pollIntervalMs={5} pollMaxAttempts={5} />)
    fireEvent.change(await screen.findByLabelText('계산기명 *'), { target: { value: 'P0' } })
    fireEvent.click(screen.getByRole('button', { name: /생성 시작/ }))
    expect(await screen.findByText('✅ 생성 완료')).toBeInTheDocument()
    const warn = await screen.findByTestId('build-storage-unavailable')
    expect(warn).toHaveTextContent(/저장은 완료 · Build 확인 불가/)
    expect(warn).toHaveTextContent(/다시 생성하거나 저장하지 말고/)
  })

  it('Mode A 생성: Build 성공이면 경고를 표시하지 않는다', async () => {
    vi.spyOn(apiClient, 'getCurrentUser').mockResolvedValue(ADMIN)
    vi.spyOn(apiClient, 'postCalculatorGenerate').mockResolvedValue({
      status: 200, body: ok({ job_id: 'job-1', status: 'queued' }) })
    vi.spyOn(apiClient, 'getCalculatorGenerationJob').mockResolvedValue(jobRes({
      status: 'succeeded',
      result: { slug: 'p0-calc', name: 'P0', saved: true, message: '저장 완료 | 🧮 Build 완료',
                build: { ok: true, stage: null, message: 'ok', snapshot_dir: 'x' } },
    }))
    render(<GenerateCalculatorPanel initialMode="A" pollIntervalMs={5} pollMaxAttempts={5} />)
    fireEvent.change(await screen.findByLabelText('계산기명 *'), { target: { value: 'P0' } })
    fireEvent.click(screen.getByRole('button', { name: /생성 시작/ }))
    expect(await screen.findByText('✅ 생성 완료')).toBeInTheDocument()
    expect(screen.queryByTestId('build-storage-unavailable')).not.toBeInTheDocument()
  })

  it('생성 후 검토·저장: 저장 완료 메시지와 Build 확인 불가를 분리 표시', async () => {
    const PREVIEW = {
      mode: 'A_preview', saved: false, name: 'P0', tier: 2, suggested_slug: 'p0-calc',
      formula_valid: true, formula_msg: '', html_complete: true, html_msg: '', tokens: 1,
      calculator_type: 'simple', formula: null, seo_title: 'P0', input_schema: {}, output_schema: {},
      faq: [], blog_draft: '', html: '<html><body>calc</body></html>', html_length: 30,
    }
    vi.spyOn(apiClient, 'getCurrentUser').mockResolvedValue(ADMIN)
    vi.spyOn(apiClient, 'postCalculatorPreviewGenerate').mockResolvedValue({
      status: 200, body: ok({ job_id: 'pv-1', status: 'queued', slug_or_name: 'preview:P0' }) })
    vi.spyOn(apiClient, 'getCalculatorGenerationJob').mockResolvedValue(
      ok({ job_id: 'pv-1', status: 'succeeded', slug_or_name: 'preview:P0', result: PREVIEW, error: null }))
    vi.spyOn(apiClient, 'postContractSlugCheck').mockResolvedValue(ok({ slug: 'p0-calc', conflict: false, message: 'OK' }))
    vi.spyOn(apiClient, 'postCalculatorPreviewSave').mockResolvedValue(ok({
      ok: true, saved: true, slug: 'p0-calc', blocked_reason: null, build: BUILD_STORAGE,
      message: '저장 완료 | 🧮 Build 미완료(storage_unavailable)' }))
    render(<GenerateCalculatorPanel pollIntervalMs={5} pollMaxAttempts={5} />)
    fireEvent.click(await screen.findByLabelText(/생성 후 검토·저장/))
    fireEvent.change(await screen.findByLabelText('계산기명 *'), { target: { value: 'P0' } })
    fireEvent.click(screen.getByRole('button', { name: /미리보기 생성/ }))
    await screen.findByTestId('mode-a-preview')
    await screen.findByText(/슬러그 사용 가능/)
    const save = screen.getByRole('button', { name: /app_templates 저장/ })
    await waitFor(() => expect(save).toBeEnabled())
    fireEvent.click(save)
    expect(await screen.findByText(/저장 완료 \| 🧮 Build 미완료\(storage_unavailable\)/)).toBeInTheDocument()
    const warn = await screen.findByTestId('preview-build-storage-unavailable')
    expect(warn).toHaveTextContent(/저장은 완료 · Build 확인 불가/)
  })
})
