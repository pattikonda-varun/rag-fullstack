
export default function ConfidenceBadge({ confidence }) {
  if (!confidence) return null

  const toPercent = (value) => Math.round(value * 100)

  return (
    <div className="confidence-panel">
      <div className="confidence-number">{toPercent(confidence.composite_score)}%</div>

      <div className="confidence-sub-scores">
        <SubScoreRow label="Retrieval" value={confidence.retrieval_confidence} />
        <SubScoreRow label="Citations" value={confidence.citation_coverage} />
      </div>
    </div>
  )
}

function SubScoreRow({ label, value }) {
  const percent = Math.round(value * 100)
  return (
    <div className="sub-score-row">
      <span className="sub-score-label">{label}</span>
      <div className="sub-score-track">
        <div className="sub-score-fill" style={{ width: `${percent}%` }} />
      </div>
      <span>{percent}%</span>
    </div>
  )
}
