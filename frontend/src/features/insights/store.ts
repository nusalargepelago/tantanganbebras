import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api, getErrorMessage } from '@/shared/api'
import { i18n } from '@/app/i18n'

export interface InsightRow {
  name: string
  questionCode: string
  category: string
  difficultyLevel: string
  attempts: number
  avgDwellMs: number | null
  avgDwellCorrectMs: number | null
  avgDwellWrongMs: number | null
  avgFirstAnswerMs: number | null
  avgDeliberationMs: number | null
  dwellP50Ms: number | null
  dwellP90Ms: number | null
  accuracyPct: number | null
  rapidGuessPct: number | null
  flipFlopPct: number | null
  dropOffPct: number | null
  avgScrollPct: number | null
  wordCount: number | null
  avgDwellPer100Words: number | null
  overload: boolean
  flags: string[]
}

export interface InsightDetail extends InsightRow {
  distractor: Record<string, number>
  dwellBuckets: Record<string, number>
  scrollDepthBuckets: Record<string, number>
  optionDwell: Record<string, number>
}

export interface EventInsightRow {
  name: string
  eventName: string
  category: string
  timeLimit: number
  eventDeadline: string | null
  attempts: number
  completionPct: number | null
  avgScore: number | null
  accuracyPct: number | null
  avgDwellMs: number | null
  rapidGuessPct: number | null
  overload: boolean
  flags: string[]
}

export interface EventInsightDetail extends EventInsightRow {
  questions: Array<{
    questionId: string
    questionCode: string
    accuracyPct: number | null
    avgDwellMs: number | null
  }>
  dropOffByPosition: Record<string, number>
}

export interface StudentInsightRow {
  userId: string
  name: string
  email: string
  schoolId: string
  schoolName: string | null
  category: string
  status: string
  attempts: number
  accuracyPct: number | null
  avgDwellMs: number | null
  overload: boolean
  flags: string[]
}

export interface StudentInsightDetail extends StudentInsightRow {
  questions: Array<{
    questionId: string
    questionCode: string
    accuracyPct: number | null
    avgDwellMs: number | null
  }>
  strugglingCount: number
  firstHalfAccuracyPct: number | null
  secondHalfAccuracyPct: number | null
  trend: string
}

export const useInsightsStore = defineStore('insights', () => {
  const items = ref<InsightRow[]>([])
  const total = ref(0)
  const page = ref(1)
  const perPage = ref(20)
  const loading = ref(false)
  const error = ref('')

  const detail = ref<InsightDetail | null>(null)
  const detailLoading = ref(false)
  const detailError = ref('')

  const events = ref<EventInsightRow[]>([])
  const eventsTotal = ref(0)
  const eventsPage = ref(1)
  const eventsPerPage = ref(20)
  const eventsLoading = ref(false)
  const eventsError = ref('')

  const eventDetail = ref<EventInsightDetail | null>(null)
  const eventDetailLoading = ref(false)
  const eventDetailError = ref('')

  const students = ref<StudentInsightRow[]>([])
  const studentsTotal = ref(0)
  const studentsPage = ref(1)
  const studentsPerPage = ref(20)
  const studentsLoading = ref(false)
  const studentsError = ref('')

  const studentDetail = ref<StudentInsightDetail | null>(null)
  const studentDetailLoading = ref(false)
  const studentDetailError = ref('')

  async function list(
    query: {
      q?: string
      category?: string
      difficultyLevel?: string
      sort?: string
      page?: number
      perPage?: number
    } = {},
  ): Promise<boolean> {
    loading.value = true
    error.value = ''
    try {
      const params: Record<string, string | number> = {
        page: query.page ?? page.value,
        per_page: query.perPage ?? perPage.value,
        sort: query.sort ?? 'attempts',
      }
      if (query.q) params.q = query.q
      if (query.category) params.category = query.category
      if (query.difficultyLevel) params.difficultyLevel = query.difficultyLevel
      const { data } = await api.get<{
        items: InsightRow[]
        total: number
        page: number
        perPage: number
      }>('/insights/questions', { params })
      items.value = data.items ?? []
      total.value = data.total ?? 0
      page.value = data.page ?? 1
      perPage.value = data.perPage ?? 20
      return true
    } catch (e: any) {
      error.value = getErrorMessage(e, i18n.global.t('insights.loadFailed'))
      return false
    } finally {
      loading.value = false
    }
  }

  async function fetchDetail(name: string): Promise<boolean> {
    detailLoading.value = true
    detailError.value = ''
    detail.value = null
    try {
      const { data } = await api.get<InsightDetail>(`/insights/questions/${name}`)
      detail.value = data
      return true
    } catch (e: any) {
      detailError.value = getErrorMessage(e, i18n.global.t('insights.loadFailed'))
      return false
    } finally {
      detailLoading.value = false
    }
  }

  async function listEvents(
    query: { q?: string; category?: string; sort?: string; page?: number; perPage?: number } = {},
  ): Promise<boolean> {
    eventsLoading.value = true
    eventsError.value = ''
    try {
      const params: Record<string, string | number> = {
        page: query.page ?? eventsPage.value,
        per_page: query.perPage ?? eventsPerPage.value,
        sort: query.sort ?? 'attempts',
      }
      if (query.q) params.q = query.q
      if (query.category) params.category = query.category
      const { data } = await api.get<{
        items: EventInsightRow[]
        total: number
        page: number
        perPage: number
      }>('/insights/events', { params })
      events.value = data.items ?? []
      eventsTotal.value = data.total ?? 0
      eventsPage.value = data.page ?? 1
      eventsPerPage.value = data.perPage ?? 20
      return true
    } catch (e: any) {
      eventsError.value = getErrorMessage(e, i18n.global.t('insights.loadFailed'))
      return false
    } finally {
      eventsLoading.value = false
    }
  }

  async function fetchEventDetail(name: string): Promise<boolean> {
    eventDetailLoading.value = true
    eventDetailError.value = ''
    eventDetail.value = null
    try {
      const { data } = await api.get<EventInsightDetail>(`/insights/events/${name}`)
      eventDetail.value = data
      return true
    } catch (e: any) {
      eventDetailError.value = getErrorMessage(e, i18n.global.t('insights.loadFailed'))
      return false
    } finally {
      eventDetailLoading.value = false
    }
  }

  async function listStudents(
    query: { q?: string; schoolId?: string; sort?: string; page?: number; perPage?: number } = {},
  ): Promise<boolean> {
    studentsLoading.value = true
    studentsError.value = ''
    try {
      const params: Record<string, string | number> = {
        page: query.page ?? studentsPage.value,
        per_page: query.perPage ?? studentsPerPage.value,
        sort: query.sort ?? 'attempts',
      }
      if (query.q) params.q = query.q
      if (query.schoolId) params.schoolId = query.schoolId
      const { data } = await api.get<{
        items: StudentInsightRow[]
        total: number
        page: number
        perPage: number
      }>('/insights/students', { params })
      students.value = data.items ?? []
      studentsTotal.value = data.total ?? 0
      studentsPage.value = data.page ?? 1
      studentsPerPage.value = data.perPage ?? 20
      return true
    } catch (e: any) {
      studentsError.value = getErrorMessage(e, i18n.global.t('insights.loadFailed'))
      return false
    } finally {
      studentsLoading.value = false
    }
  }

  async function fetchStudentDetail(userId: string): Promise<boolean> {
    studentDetailLoading.value = true
    studentDetailError.value = ''
    studentDetail.value = null
    try {
      const { data } = await api.get<StudentInsightDetail>(`/insights/students/${userId}`)
      studentDetail.value = data
      return true
    } catch (e: any) {
      studentDetailError.value = getErrorMessage(e, i18n.global.t('insights.loadFailed'))
      return false
    } finally {
      studentDetailLoading.value = false
    }
  }

  return {
    items,
    total,
    page,
    perPage,
    loading,
    error,
    detail,
    detailLoading,
    detailError,
    events,
    eventsTotal,
    eventsPage,
    eventsPerPage,
    eventsLoading,
    eventsError,
    eventDetail,
    eventDetailLoading,
    eventDetailError,
    students,
    studentsTotal,
    studentsPage,
    studentsPerPage,
    studentsLoading,
    studentsError,
    studentDetail,
    studentDetailLoading,
    studentDetailError,
    list,
    fetchDetail,
    listEvents,
    fetchEventDetail,
    listStudents,
    fetchStudentDetail,
  }
})
