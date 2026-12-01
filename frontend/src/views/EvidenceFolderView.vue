<template>
  <section class="page evidence-folder" v-if="folder">
    <header class="page-head">
      <div>
        <h2>样瓶取证夹 · {{ folder.form['样瓶编号'] }}</h2>
        <p class="page-desc">
          采样点 {{ folder.form['采样点'] }} · 采样日期 {{ folder.form['采样日期'] }} ·
          证据单 {{ folder.form['登记编号'] }} · 状态 {{ folder.form['status'] }}
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="reload" type="button" @click="reload">刷新</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>
    <p v-if="notice" class="ok-text">{{ notice }}</p>

    <section class="panel">
      <h3>还需补拍的角度</h3>
      <p v-if="!folder.outstanding_angles.length" class="ok-text">角度已齐，暂无待补拍</p>
      <p v-else class="chip-row">
        <span v-for="angle in folder.outstanding_angles" :key="angle" class="chip warn">{{ angle }}</span>
      </p>
      <ul v-if="folder.reshoot_tasks.length" class="task-list">
        <li v-for="task in folder.reshoot_tasks" :key="task.task_id" :data-status="task.status">
          <strong>{{ task.task_id }}</strong>
          （{{ task.angles.join('、') }}）— {{ task.status }}，指派 {{ task.指派人员 }}
        </li>
      </ul>
      <form class="inline-form" @submit.prevent="doIssueReshoot">
        <input v-model="reshootAngles" data-testid="reshoot-angles" placeholder="补拍角度，如：采样点 或 瓶签,采样点" />
        <input v-model="reshootAssignee" data-testid="reshoot-assignee" placeholder="指派人员" />
        <button class="btn" data-testid="issue-reshoot" type="submit">签发补拍任务</button>
      </form>
    </section>

    <section class="panel">
      <h3>已有照片（{{ folder.photos.length }}）· 待核 {{ folder.pending_review.length }} · 已阅 {{ folder.viewed.length }}</h3>
      <div class="table-scroll"><table class="data-table">
        <thead>
          <tr>
            <th>登记编号</th><th>角度</th><th>类别</th><th>来源</th>
            <th>巡护签认</th><th>是否已审核</th><th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="photo in folder.photos" :key="photo.id" :data-testid="`photo-${photo.id}`">
            <td>{{ photo.登记编号 }}</td>
            <td>{{ photo.拍摄角度 }}</td>
            <td>{{ photo.角度类别 }}</td>
            <td>{{ photo.来源 }}</td>
            <td>{{ photo.巡护签认 || '未签认' }}</td>
            <td>
              <span v-if="photo.已审核" class="chip ok">已审核 · {{ photo.审核人 }}</span>
              <span v-else-if="photo.可供审核" class="chip warn">待核</span>
              <span v-else class="chip">不可审</span>
            </td>
            <td class="row-actions">
              <button
                v-if="!photo.巡护签认"
                class="link"
                type="button"
                :data-testid="`endorse-${photo.id}`"
                @click="doEndorse(photo.id)"
              >巡护签认</button>
              <label v-if="photo.可供审核 && !photo.已审核" class="pick">
                <input v-model="selectedIds" type="checkbox" :value="photo.id" :data-testid="`pick-${photo.id}`" />
                选入签阅
              </label>
            </td>
          </tr>
          <tr v-if="!folder.photos.length">
            <td colspan="7" class="empty-state">暂无照片，等待现场影像回传</td>
          </tr>
        </tbody>
      </table></div>
      <form class="inline-form" @submit.prevent="doReview">
        <input v-model="patrol" data-testid="patrol" placeholder="巡护员姓名" />
        <input v-model="reviewer" data-testid="reviewer" placeholder="审核员姓名" />
        <button class="btn primary" data-testid="submit-review" type="submit" :disabled="!selectedIds.length">
          签阅选中照片并出具回执（{{ selectedIds.length }}）
        </button>
      </form>
    </section>

    <section class="panel">
      <h3>回传补拍照片</h3>
      <form class="inline-form" @submit.prevent="doDeliver">
        <input v-model="deliverTaskId" data-testid="deliver-task" placeholder="任务号，如 RT-0001-1" />
        <input v-model="deliverPhotoId" data-testid="deliver-photo" placeholder="影像ID" />
        <button class="btn" data-testid="deliver" type="submit">关联到本瓶任务</button>
      </form>
    </section>

    <section class="panel">
      <h3>审核回执</h3>
      <div class="table-scroll"><table class="data-table">
        <thead>
          <tr>
            <th>回执编号</th><th>类型</th><th>签阅照片</th>
            <th>签阅人</th><th>签阅时间</th><th>关联回执</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="receipt in folder.receipts" :key="receipt.回执编号" :data-testid="`receipt-${receipt.回执编号}`">
            <td>{{ receipt.回执编号 }}</td>
            <td>{{ receipt.类型 }}</td>
            <td>{{ receipt.签阅照片.join('、') }}</td>
            <td>{{ receipt.签阅人 }}</td>
            <td>{{ receipt.签阅时间 }}</td>
            <td>{{ receipt.关联回执 || '—' }}</td>
          </tr>
          <tr v-if="!folder.receipts.length">
            <td colspan="6" class="empty-state">尚无审核回执</td>
          </tr>
        </tbody>
      </table></div>
    </section>
  </section>
  <section v-else class="page">
    <p class="error-text">{{ errorMessage || '取证夹加载中…' }}</p>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import {
  deliverReshoot,
  endorseEvidencePhoto,
  getEvidenceFolder,
  issueReshoot,
  submitEvidenceReview,
  type EvidenceFolder,
} from '@/api/backend-service'

const props = defineProps<{ formId: string }>()
const formId = Number(props.formId)

const folder = ref<EvidenceFolder | null>(null)
const errorMessage = ref('')
const notice = ref('')
const reshootAngles = ref('采样点')
const reshootAssignee = ref('现场影像组')
const patrol = ref('赵巡护')
const reviewer = ref('')
const selectedIds = ref<number[]>([])
const deliverTaskId = ref('')
const deliverPhotoId = ref('')

async function reload() {
  errorMessage.value = ''
  try {
    folder.value = await getEvidenceFolder(formId)
    selectedIds.value = []
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '取证夹读取失败'
  }
}

async function run(action: () => Promise<{ ok: boolean; message: string }>) {
  errorMessage.value = ''
  notice.value = ''
  try {
    const result = await action()
    if (!result.ok) {
      errorMessage.value = result.message
      return
    }
    notice.value = result.message
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

function doIssueReshoot() {
  const angles = reshootAngles.value.split(/[,，]/).map((item) => item.trim()).filter(Boolean)
  return run(() => issueReshoot(formId, angles, reshootAssignee.value.trim()))
}

function doEndorse(photoId: number) {
  return run(() => endorseEvidencePhoto(formId, photoId, patrol.value.trim()))
}

function doReview() {
  return run(() => submitEvidenceReview(formId, [...selectedIds.value], reviewer.value.trim()))
}

function doDeliver() {
  const photoId = Number(deliverPhotoId.value)
  return run(() => deliverReshoot(formId, deliverTaskId.value.trim(), photoId))
}

onMounted(reload)
</script>
