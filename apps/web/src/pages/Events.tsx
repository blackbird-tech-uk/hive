import { useEffect, useState } from "react";

import { getAssignments } from "../lib/api/assignments";
import { createEvent, getEvents } from "../lib/api/events";
import type { Event, Assignment } from "../lib/api/types";

function formatDateRange(startDate: string, endDate: string) {
  const formatter = new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

  const start = formatter.format(new Date(`${startDate}T00:00:00`));
  const end = formatter.format(new Date(`${endDate}T00:00:00`));

  return startDate === endDate ? start : `${start} - ${end}`;
}

function formatStatus(status: string) {
  return status.charAt(0).toUpperCase() + status.slice(1).toLowerCase();
}

export function EventsPage() {
  const [events, setEvents] = useState<Event[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [assignments, setAssignments] = useState<Assignment[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [creating, setCreating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [draft, setDraft] = useState({name:"", venue:"", start_date:"", end_date:"", notes:""});

  async function saveEvent() {
    if (saving) return;
    setFormError(null);
    if (!draft.name.trim() || !draft.venue.trim() || !draft.start_date || !draft.end_date || draft.end_date < draft.start_date) {
      setFormError("Enter a name, venue and valid show dates.");
      return;
    }
    setSaving(true);
    try {
      const event = await createEvent({...draft, name:draft.name.trim(), venue:draft.venue.trim(), status:"planned"});
      setEvents(previous => [...previous, event]);
      setCreating(false);
      setDraft({name:"", venue:"", start_date:"", end_date:"", notes:""});
      setFilter("all");
      setSearch("");
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Unable to create event.");
    } finally { setSaving(false); }
  }

  useEffect(() => {
    async function loadEvents() {
      try {
        setIsLoading(true);
        setError(null);

        const loadedEvents = await getEvents();
        setEvents(loadedEvents);
      } catch (caughtError) {
        setError(
          caughtError instanceof Error
            ? caughtError.message
            : "Unable to load events.",
        );
      } finally {
        setIsLoading(false);
      }
    }

    void loadEvents();
    let active = true;
    getAssignments().then(rows => { if (active) setAssignments(rows); }).catch(() => { if (active) setAssignments(null); });
    return () => { active = false; };
  }, []);

  const visible = events.filter(event => (filter === "all" || event.status.toLowerCase() === filter) && `${event.name} ${event.venue}`.toLowerCase().includes(search.toLowerCase()));

  return (
    <>
      <header className="page-header">
        <div>
          <p className="eyebrow">OPERATIONS</p>
          <h2>Events</h2>
          <p>Plan shows and manage device allocations.</p>
        </div>

        <button className="primary-button" disabled={isLoading || !!error || creating} onClick={()=>{setFormError(null);setCreating(true);}} type="button">Create event</button>
      </header>

      {creating && <section className="content-card">
        <h3>Create event</h3>
        <form onSubmit={e=>{e.preventDefault();void saveEvent();}} style={{display:"grid",gap:12,maxWidth:600}}>
          {(["name","venue","start_date","end_date","notes"] as const).map(key=><label key={key} style={{display:"grid",gap:6}}>
            {{name:"Event name",venue:"Venue",start_date:"Show start date",end_date:"Show end date",notes:"Notes (optional)"}[key]}
            <input style={{background:"#101923",color:"#e5e7eb",border:"1px solid #334155",borderRadius:8,padding:10,colorScheme:"dark"}} type={key.endsWith("_date")?"date":"text"} required={key!=="notes"} maxLength={key==="name"||key==="venue"?150:undefined} disabled={saving} value={draft[key]} onChange={e=>setDraft(previous=>({...previous,[key]:e.target.value}))}/>
          </label>)}
          {formError && <p role="alert">{formError}</p>}
          <div style={{display:"flex",gap:12}}><button className="primary-button" disabled={saving} type="submit">{saving?"Saving…":"Save event"}</button><button type="button" disabled={saving} onClick={()=>setCreating(false)}>Cancel</button></div>
        </form>
      </section>}
      <section className="content-card">
        <div style={{display:"flex",gap:16,flexWrap:"wrap"}}>
          {["planned","active","completed"].map(status => <div key={status} style={{flex:1,minWidth:100,padding:16,border:"1px solid #334155",borderRadius:8}}><p>{formatStatus(status)}</p><h2>{isLoading || error ? "—" : events.filter(event=>event.status.toLowerCase()===status).length}</h2></div>)}
        </div>
        <div style={{display:"flex",gap:12,flexWrap:"wrap",margin:"16px 0"}}>
          <input style={{background:"#101923",color:"#e5e7eb",border:"1px solid #334155",borderRadius:8,padding:"10px 12px",fontSize:14,colorScheme:"dark"}} aria-label="Search events" placeholder="Search show or venue" value={search} onChange={e=>setSearch(e.target.value)} />
          <select style={{background:"#101923",color:"#e5e7eb",border:"1px solid #334155",borderRadius:8,padding:"10px 12px",fontSize:14,colorScheme:"dark"}} aria-label="Event status" value={filter} onChange={e=>setFilter(e.target.value)}>{["all","draft","planned","active","completed","cancelled","archived"].map(status=><option key={status} value={status}>{formatStatus(status)}</option>)}</select>
        </div>
        {isLoading && <p>Loading events...</p>}

        {!isLoading && error && (
          <div>
            <h3>Events could not be loaded</h3>
            <p>{error === "Not Found" ? "The connected API does not expose the new Events endpoint yet. Development backend validation is required." : error}</p>
          </div>
        )}

        {!isLoading && !error && events.length === 0 && (
          <div>
            <h3>No events yet</h3>
            <p>Create your first event to begin planning device allocations.</p>
          </div>
        )}

        {!isLoading && !error && events.length > 0 && (
          <div className="event-list">
            {visible.map((event) => (
              <article className="event-card" key={event.id}>
                <div>
                  <p className="eyebrow">{event.venue}</p>
                  <h3>{event.name}</h3>
                  <p>{formatDateRange(event.start_date, event.end_date)}</p>
                  <p>{assignments === null ? "Allocation count unavailable" : `${assignments.filter(row=>row.event_id===event.id && row.status==="assigned").length} scanners allocated`}</p>
                </div>

                <span
                  className={`status-badge status-${event.status.toLowerCase()}`}
                >
                  {formatStatus(event.status)}
                </span>
              </article>
            ))}
          </div>
        )}
      </section>

      <p>Development preview. Build and breakdown dates and reservations are not enabled yet.</p>
    </>
  );
}