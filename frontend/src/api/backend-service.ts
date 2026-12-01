import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult } from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// ── 样瓶取证：手机端取证夹 ──

export type EvidencePhoto = {
  id: number
  登记编号: string
  拍摄角度: string
  角度类别: string | null
  拍摄时间: string
  来源: string
  巡护签认: string
  可供审核: boolean
  已审核: boolean
  审核人: string
  签阅回执: string
}

export type ReshootTask = {
  task_id: string
  angles: string[]
  delivered: Record<string, number>
  status: string
  指派人员: string
}

export type EvidenceReceipt = {
  回执编号: string
  类型: string
  样瓶编号: string
  签阅照片: string[]
  签阅照片id: number[]
  签阅人: string
  签阅时间: string
  关联回执: string
}

export type EvidenceFolder = {
  form: Record<string, string | number>
  photos: EvidencePhoto[]
  missing_angles: string[]
  outstanding_angles: string[]
  reshoot_tasks: ReshootTask[]
  pending_review: number[]
  viewed: number[]
  receipts: EvidenceReceipt[]
}

export async function getEvidenceFolder(formId: number): Promise<EvidenceFolder> {
  const response = await request(`/api/cross/evidence/${formId}/folder`)
  if (!response.ok) throw new Error('取证夹读取失败')
  return await response.json()
}

export async function issueReshoot(
  formId: number, angles: string[], assignee: string,
): Promise<ActionResult> {
  const query = new URLSearchParams({ angles: angles.join(','), assignee })
  const response = await request(`/api/cross/evidence/${formId}/reshoot?${query}`, { method: 'POST' })
  return await response.json()
}

export async function deliverReshoot(
  formId: number, taskId: string, photoId: number,
): Promise<ActionResult> {
  const query = new URLSearchParams({ photo_id: String(photoId) })
  const response = await request(
    `/api/cross/evidence/${formId}/reshoot/${encodeURIComponent(taskId)}/deliver?${query}`,
    { method: 'POST' },
  )
  return await response.json()
}

export async function endorseEvidencePhoto(
  formId: number, photoId: number, patrol: string,
): Promise<ActionResult> {
  const query = new URLSearchParams({ photo_id: String(photoId), patrol })
  const response = await request(`/api/cross/evidence/${formId}/endorse?${query}`, { method: 'POST' })
  return await response.json()
}

export async function submitEvidenceReview(
  formId: number, photoIds: number[], reviewer: string,
): Promise<ActionResult> {
  const response = await request(`/api/cross/evidence/${formId}/review`, {
    method: 'POST',
    body: JSON.stringify({ photo_ids: photoIds, reviewer }),
  })
  return await response.json()
}
