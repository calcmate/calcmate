import { useCallback, useEffect, useState } from 'react'
import { getReviewQueue, postReviewQueueDecision } from '../api/client.js'

// CQ-16: 사람 검토·승인 큐 — HOLD 계산기, CQ-15 회귀 후보, 회귀 불일치 항목을
// 한 화면에서 검토한다. 승인은 검토 결정 기록일 뿐이며 Registry/승인 버전/배포를
// 변경하지 않는다(서버가 강제).
const KIND_LABEL = {
  hold: 'HOLD',
  candidate: '새 버전 후보',
  mismatch: '불일치',
}

const STATUS_LABEL = {
  pending: '검토 대기',
  approved: '승인됨',
  rejected: '거부됨',
}

export default function ReviewQueue() {
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState(null)
  const [message, setMessage] = useState(null)

  const load = useCallback(() => {
    setLoading(true)
    getReviewQueue().then((res) => {
      setResult(res)
      setLoading(false)
    })
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const decide = useCallback(async (itemId, decision) => {
    setBusyId(itemId)
    setMessage(null)
    const res = await postReviewQueueDecision(itemId, decision)
    if (res?.success && res.data?.ok) {
      const label = decision === 'approve' ? '승인' : '거부'
      setMessage(`✅ ${label} 결정을 기록했습니다. (승인 버전·Registry 변경 없음)`)
      load()
    } else {
      setMessage(`⚠ 결정을 기록하지 못했습니다: ${res?.error?.message || '알 수 없는 오류'}`)
    }
    setBusyId(null)
  }, [load])

  const failed = !loading && !result?.success
  const items = result?.data?.items
  const counts = result?.data?.counts

  return (
    <div className="page">
      <div className="page__header">
        <h1>🧾 사람 검토·승인 큐</h1>
        <button type="button" className="refresh-btn" onClick={load}>
          새로고침
        </button>
      </div>
      <p className="status-card__hint">
        HOLD 계산기, 새 버전 후보, 회귀 불일치 항목을 사람이 검토합니다. 승인은 검토 기록만 남기고 승인 버전을 덮어쓰지 않습니다.
      </p>

      {counts && (
        <p className="status-card__hint">
          검토 대기 {counts.pending ?? 0} · 승인 {counts.approved ?? 0} · 거부 {counts.rejected ?? 0}
        </p>
      )}
      {message && <p className="status-card__hint">{message}</p>}

      {loading && <p className="status-card__hint">불러오는 중...</p>}
      {failed && <p className="status-card__error">⚠ API 연결 실패</p>}

      {!loading && !failed && items && (
        items.length === 0 ? (
          <p className="status-card__hint">검토할 항목이 없습니다.</p>
        ) : (
          <ul className="log-list">
            {items.map((it) => (
              <li key={it.id} className="log-list__item" data-testid={`queue-item-${it.id}`}>
                <strong>[{KIND_LABEL[it.kind] || it.kind}]</strong> {it.title}{' '}
                <span>({STATUS_LABEL[it.status] || it.status})</span>
                {it.detail && <div className="status-card__hint">사유: {it.detail}</div>}
                {it.status === 'pending' && (
                  <div>
                    <button
                      type="button"
                      disabled={busyId === it.id}
                      onClick={() => decide(it.id, 'approve')}
                    >
                      승인
                    </button>{' '}
                    <button
                      type="button"
                      disabled={busyId === it.id}
                      onClick={() => decide(it.id, 'reject')}
                    >
                      거부
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )
      )}
    </div>
  )
}
