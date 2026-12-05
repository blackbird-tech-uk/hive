import { api } from './client'
import { getOrganizationId } from './session'

function assignmentPath(): string {
  const id = getOrganizationId()
  if (!id) throw new Error('Select an organization first.')
  return `/organizations/${encodeURIComponent(id)}/assignments`
}
import type { Assignment, CreateAssignmentPayload } from './types'

export async function getAssignments(): Promise<Assignment[]> {
  return api.get<Assignment[]>(assignmentPath())
}

export async function createAssignment(payload: CreateAssignmentPayload): Promise<Assignment> {
  return api.post<Assignment>(assignmentPath(), payload)
}
