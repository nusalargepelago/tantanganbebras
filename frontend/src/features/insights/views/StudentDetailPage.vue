<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Badge, Button, ErrorMessage, Spinner } from 'frappe-ui'

import AppPageHeader from '@/shared/shell/AppPageHeader.vue'
import { categoryLabel } from '@/shared/labels'
import { useInsightsStore } from '../store'
import { fmtDwellMs, fmtPctValue } from '../format'
import GlossaryDialog from '../GlossaryDialog.vue'
import MetricLabel from '../MetricLabel.vue'
import InsightsTabs from '../InsightsTabs.vue'

const route = useRoute()
const store = useInsightsStore()
const { t } = useI18n()

const userId = computed(() => route.params.userId as string)
const gateReady = ref(false)
const showGlossary = ref(false)
const data = computed(() => store.studentDetail)
const hasData = computed(() => (data.value?.attempts ?? 0) > 0)

const stats = computed(() => {
  const d = data.value
  if (!d) return []
  return [
    { labelKey: 'insights.attempts', helpKey: 'insights.help.attempts', value: String(d.attempts) },
    {
      labelKey: 'insights.accuracy',
      helpKey: 'insights.help.accuracy',
      value: fmtPctValue(d.accuracyPct),
    },
    {
      labelKey: 'insights.avgDwell',
      helpKey: 'insights.help.avgDwell',
      value: fmtDwellMs(d.avgDwellMs),
    },
    {
      labelKey: 'insights.strugglingCount',
      helpKey: 'insights.help.strugglingCount',
      value: String(d.strugglingCount),
    },
  ]
})

const trendLabel = computed(() => {
  const trend = data.value?.trend ?? 'stable'
  return t(`insights.trend_${trend}`)
})

const trendTheme = computed(() => {
  const trend = data.value?.trend ?? 'stable'
  if (trend === 'improving') return 'green'
  if (trend === 'declining') return 'red'
  return 'gray'
})

const questions = computed(() => data.value?.questions ?? [])

onMounted(async () => {
  await store.fetchStudentDetail(userId.value)
  gateReady.value = true
})
</script>

<template>
  <AppPageHeader>
    <template #actions>
      <span data-tour="insights-help">
        <Button
          variant="ghost"
          icon="lucide-circle-question-mark"
          :label="t('insights.glossaryTitle')"
          @click="showGlossary = true"
        />
      </span>
    </template>
  </AppPageHeader>

  <GlossaryDialog v-model:open="showGlossary" />

  <div v-if="!gateReady" class="flex justify-center py-10">
    <Spinner />
  </div>

  <div v-else class="mx-auto w-full max-w-4xl space-y-4 px-5 py-6" data-tour="insights-detail">
    <InsightsTabs />

    <ErrorMessage v-if="store.studentDetailError" :message="store.studentDetailError" />

    <template v-else-if="data">
      <div class="space-y-1">
        <h1 class="text-2xl-semibold text-ink-gray-8">{{ data.name }}</h1>
        <p class="truncate text-p-sm text-ink-gray-5">{{ data.email }}</p>
        <div class="flex flex-wrap items-center gap-1.5 pt-1">
          <Badge :label="categoryLabel(data.category)" variant="subtle" />
          <Badge :label="data.schoolName ?? '—'" variant="subtle" />
          <Badge :label="data.status" variant="subtle" />
          <Badge :label="trendLabel" :theme="trendTheme" variant="subtle" />
          <Badge
            v-for="flag in data.flags"
            :key="flag"
            :label="t(`insights.student_flag_${flag}`)"
            theme="amber"
            variant="subtle"
          />
        </div>
      </div>

      <div
        v-if="!hasData"
        class="flex flex-col items-center gap-2 rounded-6 border border-outline-gray-1 py-12 text-center"
      >
        <span class="lucide-users size-8 text-ink-gray-4" aria-hidden="true" />
        <p class="text-base-medium text-ink-gray-8">{{ t('insights.noDataTitle') }}</p>
        <p class="max-w-md text-p-sm text-ink-gray-5">{{ t('insights.noDataBody') }}</p>
      </div>

      <template v-else>
        <div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div
            v-for="stat in stats"
            :key="stat.labelKey"
            class="rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-3"
          >
            <p class="text-p-xs text-ink-gray-5">
              <MetricLabel :label-key="stat.labelKey" :help-key="stat.helpKey" />
            </p>
            <p class="mt-1 text-xl-semibold text-ink-gray-8">{{ stat.value }}</p>
          </div>
        </div>

        <div
          v-if="data.firstHalfAccuracyPct != null || data.secondHalfAccuracyPct != null"
          class="rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4"
        >
          <h3 class="text-base-medium text-ink-gray-8">{{ t('insights.trendTitle') }}</h3>
          <div class="mt-2 grid grid-cols-2 gap-3">
            <div>
              <p class="text-p-xs text-ink-gray-5">{{ t('insights.firstHalf') }}</p>
              <p class="text-xl-semibold text-ink-gray-8">
                {{ fmtPctValue(data.firstHalfAccuracyPct) }}
              </p>
            </div>
            <div>
              <p class="text-p-xs text-ink-gray-5">{{ t('insights.secondHalf') }}</p>
              <p class="text-xl-semibold text-ink-gray-8">
                {{ fmtPctValue(data.secondHalfAccuracyPct) }}
              </p>
            </div>
          </div>
        </div>

        <div class="rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4">
          <h3 class="text-base-medium text-ink-gray-8">{{ t('insights.strugglingTitle') }}</h3>
          <p class="mt-1 text-p-xs text-ink-gray-5">{{ t('insights.strugglingBody') }}</p>
          <div v-if="questions.length" class="mt-2 divide-y divide-outline-gray-1">
            <div
              v-for="q in questions"
              :key="q.questionId"
              class="flex items-center justify-between gap-3 py-2"
            >
              <span class="truncate text-p-sm text-ink-gray-8">{{ q.questionCode }}</span>
              <div class="flex shrink-0 items-center gap-4 text-p-sm text-ink-gray-5">
                <span>{{ t('insights.accuracy') }}: {{ fmtPctValue(q.accuracyPct) }}</span>
                <span>{{ t('insights.avgDwell') }}: {{ fmtDwellMs(q.avgDwellMs) }}</span>
              </div>
            </div>
          </div>
          <p v-else class="mt-2 text-p-sm text-ink-gray-5">{{ t('insights.noQuestions') }}</p>
        </div>
      </template>
    </template>
  </div>
</template>