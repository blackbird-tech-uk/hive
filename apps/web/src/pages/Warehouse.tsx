import { useEffect, useState } from 'react'
import { useAuth } from '../app/AuthContext'
import { api, API_BASE_URL } from '../lib/api/client'
import { getDevices } from '../lib/api/devices'
import { getEvents } from '../lib/api/events'
import type { Device, Event } from '../lib/api/types'

type Reservation = {id: string; device_id: string; event_id: string; start_date: string; end_date: string; status: string}
export function WarehousePage() {
  const { activeOrganization } = useAuth()
  const [devices, setDevices] = useState<Device[]>([])
  const [events, setEvents] = useState<Event[]>([])
  const [rows, setRows] = useState<Reservation[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [draft, setDraft] = useState({device_id:'', event_id:'', start_date:'', end_date:''})
  const enabled = API_BASE_URL.startsWith('https://hive-dev-api-development.up.railway.app/') && ['livebuzz-uk-testing','livebuzz-us-testing'].includes(activeOrganization?.slug ?? '')
  const path = `/organizations/${activeOrganization?.id}/reservations`
  async function load() {
    const [d,e,r] = await Promise.all([getDevices(), getEvents(), api.get<Reservation[]>(path)])
    setDevices(d.filter(x=>x.asset_id.startsWith('TEST-') && x.serial_number === `SYNTHETIC-${x.asset_id}`))
    setEvents(e); setRows(r)
  }
  useEffect(()=>{ if(enabled) void load().catch(e=>setError(String(e))) }, [activeOrganization?.id, enabled])
  async function mutate(action: ()=>Promise<unknown>) {
    setBusy(true);setError('')
    try { await action(); await load() } catch(e) {setError(e instanceof Error ? e.message : String(e))}
    finally {setBusy(false)}
  }
  if(!enabled) return <section className="content-card"><h2>Warehouse pilot</h2><p>Select a UK or US testing organisation in Dev HIVE.</p></section>
  return <>
    <header className="page-header"><div><p className="eyebrow">{activeOrganization?.name}</p><h2>Warehouse reservations</h2><p>Reserve for future shows. Dispatch separately when the collection window starts.</p></div></header>
    {error && <p role="alert">{error}</p>}
    <section className="content-card"><h3>Reserve a scanner</h3><p>Collection and return dates include both days. Returned scanners stay blocked until inspection passes.</p>
      <form style={{display:'grid',gap:12,maxWidth:600}} onSubmit={e=>{e.preventDefault();void mutate(()=>api.post(path,draft))}}>
        <label>Event <select required value={draft.event_id} onChange={e=>{const event=events.find(x=>x.id===e.target.value);setDraft({...draft,event_id:e.target.value,start_date:event?.start_date??'',end_date:event?.end_date??''})}}><option value="">Select event</option>{events.map(e=><option key={e.id} value={e.id}>{e.name}</option>)}</select></label>
        <label>Scanner <select required value={draft.device_id} onChange={e=>setDraft({...draft,device_id:e.target.value})}><option value="">Select scanner</option>{devices.map(d=><option key={d.id} value={d.id} disabled={d.status!=='available'||d.condition==='poor'}>{d.asset_id} — {d.status}{d.condition==='poor'?' / damaged':''}</option>)}</select></label>
        <label>Collection date <input required type="date" value={draft.start_date} onChange={e=>setDraft({...draft,start_date:e.target.value})}/></label>
        <label>Return date <input required type="date" value={draft.end_date} min={draft.start_date} onChange={e=>setDraft({...draft,end_date:e.target.value})}/></label>
        <button className="primary-button" disabled={busy} type="submit">Reserve scanner</button>
      </form>
    </section>
    <section className="content-card"><h3>Reservations and returns</h3><div style={{overflowX:'auto'}}><table><thead><tr><th>Scanner</th><th>Event</th><th>Collection / return</th><th>Status</th><th>Actions</th></tr></thead><tbody>
      {rows.map(r=><tr key={r.id}><td>{devices.find(d=>d.id===r.device_id)?.asset_id??r.device_id}</td><td>{events.find(e=>e.id===r.event_id)?.name??r.event_id}</td><td>{r.start_date} / {r.end_date}</td><td>{r.status.replaceAll('_',' ')}</td><td>
        {(r.status==='reserved'?['dispatch','cancel']:r.status==='dispatched'?['return']:['awaiting_inspection','inspection_failed'].includes(r.status)?['pass','fail']:[]).map(action=><button key={action} disabled={busy} onClick={()=>void mutate(()=>api.post(`${path}/${r.id}/${action}`))}>{({dispatch:'Dispatch',cancel:'Cancel',return:'Receive return',pass:'Inspection passed',fail:'Inspection failed'} as Record<string,string>)[action]}</button>)}
      </td></tr>)}
    </tbody></table>{!rows.length&&<p>No reservations yet.</p>}</div></section>
  </>
}
