import { api } from './client'
import { getOrganizationId } from './session'
import type { Event, CreateEventPayload } from './types'

function eventPath(): string {
  const organizationId = getOrganizationId()
  if (!organizationId) throw new Error('Select an organization first.')
  return `/organizations/${encodeURIComponent(organizationId)}/events`
}

export async function getEvents(): Promise<Event[]> {
  return api.get<Event[]>(eventPath())
}

export async function createEvent(payload: CreateEventPayload): Promise<Event> {
  return api.post<Event>(eventPath(), payload)
}
