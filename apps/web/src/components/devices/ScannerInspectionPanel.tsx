import { useEffect, useState } from 'react'
import { listScannerInspections, saveScannerInspection } from '../../lib/api/inspections'
import type { InspectionChecks, ScannerInspection } from '../../lib/api/inspections'

const checks = [
  ['hive_connection_ok', 'HIVE connection'],
  ['chrome_ok', 'Chrome working'],
  ['smartscan_ok', 'SmartScan working'],
  ['google_play_ok', 'Google Play signed in'],
  ['battery_charging_ok', 'Battery and charging'],
] as const

type CheckKey = typeof checks[number][0]

export function ScannerInspectionPanel(props: { organizationId: string; deviceId: string }) {
  return <InspectionForm key={props.organizationId + ':' + props.deviceId} {...props} />
}

function InspectionForm({ organizationId, deviceId }: { organizationId: string; deviceId: string }) {
  const [answers, setAnswers] = useState<Partial<Record<CheckKey, boolean>>>({})
  const [notes, setNotes] = useState('')
  const [history, setHistory] = useState<ScannerInspection[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    let active = true
    listScannerInspections(organizationId, deviceId)
      .then(rows => { if (active) setHistory(rows) })
      .catch(err => { if (active) setError(String(err.message ?? err)) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [organizationId, deviceId])

  const complete = checks.every(([key]) => typeof answers[key] === 'boolean')

  async function submit() {
    if (!complete || saving || loading) return
    setSaving(true)
    setError('')
    setSaved(false)
    try {
      const payload: InspectionChecks = {
        hive_connection_ok: answers.hive_connection_ok === true,
        chrome_ok: answers.chrome_ok === true,
        smartscan_ok: answers.smartscan_ok === true,
        google_play_ok: answers.google_play_ok === true,
        battery_charging_ok: answers.battery_charging_ok === true,
        notes: notes.trim() || null,
      }
      const record = await saveScannerInspection(organizationId, deviceId, payload)
      setHistory(previous => [record, ...previous])
      setAnswers({})
      setNotes('')
      setSaved(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Inspection could not be saved')
    } finally {
      setSaving(false)
    }
  }

  return <section>
    <h2>Pre-show inspection</h2>
    <p>Test each item physically. Do not enter passwords or authentication codes.</p>
    <form onSubmit={event => { event.preventDefault(); void submit() }}>
      <fieldset disabled={saving || loading}>
        {checks.map(([key, label]) => <fieldset key={key}>
          <legend>{label}</legend>
          {[true, false].map(value => <label key={String(value)}>
            <input type="radio" name={key} checked={answers[key] === value}
              onChange={() => { setAnswers(old => ({ ...old, [key]: value })); setSaved(false) }} />
            {value ? 'Pass' : 'Fail'}
          </label>)}
        </fieldset>)}
        <label>Inspection notes
          <textarea maxLength={2000} value={notes} onChange={event => setNotes(event.target.value)} />
        </label>
        <button type="submit" disabled={!complete || saving || loading}>{saving ? 'Saving…' : 'Save inspection'}</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
    {saved && <p role="status">Inspection saved.</p>}
    <h3>Inspection history</h3>
    {loading ? <p>Loading inspections…</p> : history.length === 0 ? <p>{error ? 'History unavailable' : 'No inspections recorded'}</p> :
      <ul>{history.map(record => <li key={record.id}>
        <strong>{checks.every(([key]) => record[key]) ? 'Passed' : 'Failed'}</strong>
        <p>{new Date(record.inspected_at).toLocaleString()}</p>
        <p>Inspected by: {record.inspector_name || 'Unknown staff member'}</p>
        {checks.filter(([key]) => !record[key]).map(([key, label]) => <p key={key}>Failed: {label}</p>)}
        {record.notes && <p>{record.notes}</p>}
      </li>)}</ul>}
  </section>
}
