<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Badge, Button, ErrorMessage, Spinner } from 'frappe-ui'
import { BarChart } from 'frappe-ui/charts'

import AppPageHeader from '@/shared/shell/AppPageHeader.vue'
import {
  categoryLabel,
  difficultyLabel,
} from '@/shared/labels'
import { useInsightsStore } from '../store'
import { fmtDwellMs, fmtPctValue } from '../format'
import GlossaryDialog from '../GlossaryDialog.vue'
import MetricLabel from '../MetricLabel.vue'
import InsightsTabs from '../InsightsTabs.vue'

const route = useRoute()
const store = useInsightsStore()
const { t } = useI18n()

const name = computed(() => route.params.name as string)
const gateReady = ref(false)
const showGlossary = ref(false)
const data = computed(() => store.detail)
const hasData = computed(() => (data.value?.attempts ?? 0) > 0)
const flatChartOptions = { animation: false }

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
      labelKey: 'insights.avgDwellCorrect',
      helpKey: 'insights.help.avgDwellCorrect',
      value: fmtDwellMs(d.avgDwellCorrectMs),
    },
    {
      labelKey: 'insights.avgDwellWrong',
      helpKey: 'insights.help.avgDwellWrong',
      value: fmtDwellMs(d.avgDwellWrongMs),
    },
    {
      labelKey: 'insights.avgDeliberation',
      helpKey: 'insights.help.avgDeliberation',
      value: fmtDwellMs(d.avgDeliberationMs),
    },
    {
      labelKey: 'insights.dwellP50',
      helpKey: 'insights.help.dwellP50',
      value: fmtDwellMs(d.dwellP50Ms),
    },
    {
      labelKey: 'insights.dwellP90',
      helpKey: 'insights.help.dwellP90',
      value: fmtDwellMs(d.dwellP90Ms),
    },
    {
      labelKey: 'insights.avgFirstAnswer',
      helpKey: 'insights.help.avgFirstAnswer',
      value: fmtDwellMs(d.avgFirstAnswerMs),
    },
    {
      labelKey: 'insights.rapidGuess',
      helpKey: 'insights.help.rapidGuess',
      value: fmtPctValue(d.rapidGuessPct),
    },
    {
      labelKey: 'insights.flipFlop',
      helpKey: 'insights.help.flipFlop',
      value: fmtPctValue(d.flipFlopPct),
    },
    {
      labelKey: 'insights.dropOff',
      helpKey: 'insights.help.dropOff',
      value: fmtPctValue(d.dropOffPct),
    },
    {
      labelKey: 'insights.avgScroll',
      helpKey: 'insights.help.avgScroll',
      value: fmtPctValue(d.avgScrollPct),
    },
    {
      labelKey: 'insights.wordCount',
      helpKey: 'insights.help.wordCount',
      value: d.wordCount === null ? '—' : String(d.wordCount),
    },
    {
      labelKey: 'insights.dwellPer100Words',
      helpKey: 'insights.help.dwellPer100Words',
      value: fmtDwellMs(d.avgDwellPer100Words),
    },
  ]
})

const distractorRows = computed(() => {
  const counts = data.value?.distractor ?? {}
  return ['A', 'B', 'C', 'D'].map((option) => ({ option, count: counts[option] ?? 0 }))
})

const dwellRows = computed(() => {
  const buckets = data.value?.dwellBuckets ?? {}
  return [
    { bucket: t('insights.bucketLt5s'), count: buckets.lt5s ?? 0 },
    { bucket: t('insights.bucket5to15'), count: buckets.s5to15 ?? 0 },
    { bucket: t('insights.bucket15to30'), count: buckets.s15to30 ?? 0 },
    { bucket: t('insights.bucket30to60'), count: buckets.s30to60 ?? 0 },
    { bucket: t('insights.bucketGte60s'), count: buckets.gte60s ?? 0 },
  ]
})

const dwellOutcomeRows = computed(() => {
  const d = data.value
  if (!d || d.avgDwellCorrectMs == null || d.avgDwellWrongMs == null) return []
  return [
    {
      label: t('insights.avgDwell'),
      correct: d.avgDwellCorrectMs,
      wrong: d.avgDwellWrongMs,
    },
  ]
})

const hasDwellOutcome = computed(() => dwellOutcomeRows.value.length > 0)

const scrollRows = computed(() => {
  const buckets = data.value?.scrollDepthBuckets ?? {}
  const total = Object.values(buckets).reduce((sum, n) => sum + n, 0)
  const order = [
    { key: 'lt25', label: t('insights.scrollLt25') },
    { key: '25to50', label: t('insights.scroll25to50') },
    { key: '50to75', label: t('insights.scroll50to75') },
    { key: 'gte75', label: t('insights.scrollGte75') },
  ]
  return order.map((row) => {
    const count = buckets[row.key] ?? 0
    return { ...row, count, pct: total ? Math.round((count / total) * 100) : 0 }
  })
})

const hasScrollDepth = computed(() => scrollRows.value.some((row) => row.count > 0))

const optionDwellRows = computed(() => {
  const map = data.value?.optionDwell ?? {}
  const counts = data.value?.distractor ?? {}
  const values = ['A', 'B', 'C', 'D'].map((o) => map[o]).filter((v) => v != null) as number[]
  const max = values.length ? Math.max(...values) : 0
  return ['A', 'B', 'C', 'D'].map((option) => {
    const avg = map[option] ?? null
    return {
      option,
      avg,
      count: counts[option] ?? 0,
      pct: avg && max ? Math.round((avg / max) * 100) : 0,
    }
  })
})

const hasOptionDwell = computed(() => optionDwellRows.value.some((r) => r.avg !== null))

const flagItems = computed(() =>
  (data.value?.flags ?? []).map((key) => ({ key, label: t(`insights.flag_${key}`) })),
)

onMounted(async () => {
  await store.fetchDetail(name.value)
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

    <ErrorMessage v-if="store.detailError" :message="store.detailError" />

    <template v-else-if="data">
      <div class="space-y-1">
        <h1 class="text-2xl-semibold text-ink-gray-8">{{ data.questionCode }}</h1>
        <p class="truncate text-p-sm text-ink-gray-5">{{ data.name }}</p>
        <div class="flex flex-wrap items-center gap-1.5 pt-1">
          <Badge :label="categoryLabel(data.category)" variant="subtle" />
          <Badge :label="difficultyLabel(data.difficultyLevel)" variant="subtle" />
          <Badge
            v-for="flag in flagItems"
            :key="flag.key"
            :label="flag.label"
            theme="amber"
            variant="subtle"
          />
        </div>
      </div>

      <div
        v-if="data.overload"
        class="rounded-6 border border-outline-red-3 bg-surface-red-1 px-4 py-3"
      >
        <p class="text-p-sm-medium text-ink-red-6">{{ t('insights.overloadTitle') }}</p>
        <p class="mt-1 text-p-sm text-ink-gray-7">{{ t('insights.overloadBody') }}</p>
      </div>

      <div
        v-if="!hasData"
        class="flex flex-col items-center gap-2 rounded-6 border border-outline-gray-1 py-12 text-center"
      >
        <span class="lucide-scan-eye size-8 text-ink-gray-4" aria-hidden="true" />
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

        <div class="grid gap-4 md:grid-cols-2">
          <div class="h-56 rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4">
            <BarChart
              :title="t('insights.distractorTitle')"
              :data="distractorRows"
              x="option"
              y="count"
              :series-config="{ count: { label: t('insights.attempts') } }"
              :echart-options="flatChartOptions"
            />
          </div>
          <div class="h-56 rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4">
            <BarChart
              :title="t('insights.dwellTitle')"
              :data="dwellRows"
              x="bucket"
              y="count"
              :series-config="{ count: { label: t('insights.attempts') } }"
              :echart-options="flatChartOptions"
            />
          </div>
        </div>

        <div
          v-if="hasDwellOutcome"
          class="mt-4 h-56 rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4"
        >
          <BarChart
            :title="t('insights.dwellOutcomeTitle')"
            :data="dwellOutcomeRows"
            x="label"
            :y="['correct', 'wrong']"
            :series-config="{
              correct: { label: t('insights.avgDwellCorrect') },
              wrong: { label: t('insights.avgDwellWrong') },
            }"
            :y-axis="{ format: fmtDwellMs }"
            :echart-options="flatChartOptions"
          />
        </div>

        <div
          v-if="hasScrollDepth"
          class="rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4"
        >
          <h3 class="text-base-medium text-ink-gray-8">{{ t('insights.scrollDepthTitle') }}</h3>
          <p class="mt-1 text-p-xs text-ink-gray-5">{{ t('insights.scrollDepthBody') }}</p>
          <div class="mt-3 space-y-2">
            <div v-for="row in scrollRows" :key="row.key" class="flex items-center gap-3">
              <span class="w-28 shrink-0 text-p-xs text-ink-gray-6">{{ row.label }}</span>
              <div class="h-2 flex-1 overflow-hidden rounded-full bg-surface-gray-2">
                <div
                  class="h-full rounded-full bg-surface-gray-7"
                  :style="{ width: `${row.pct}%` }"
                ></div>
              </div>
              <span class="w-20 shrink-0 text-right text-p-xs text-ink-gray-5">
                {{ row.count }} ({{ row.pct }}%)
              </span>
            </div>
          </div>
        </div>

        <div
          v-if="hasOptionDwell"
          class="rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4"
        >
          <h3 class="text-base-medium text-ink-gray-8">{{ t('insights.optionDwellTitle') }}</h3>
          <p class="mt-1 text-p-xs text-ink-gray-5">{{ t('insights.optionDwellBody') }}</p>
          <div class="mt-3 space-y-2">
            <div v-for="row in optionDwellRows" :key="row.option" class="flex items-center gap-3">
              <span class="w-5 shrink-0 text-p-sm text-ink-gray-6">{{ row.option }}</span>
              <div class="h-2 flex-1 overflow-hidden rounded-full bg-surface-gray-2">
                <div
                  class="h-full rounded-full bg-surface-gray-7"
                  :style="{ width: `${row.pct}%` }"
                ></div>
              </div>
              <span class="w-28 shrink-0 text-right text-p-xs text-ink-gray-5">
                {{ row.avg === null ? '—' : fmtDwellMs(row.avg) }} (n={{ row.count }})
              </span>
            </div>
          </div>
        </div>

      </template>
    </template>
  </div>
</template>
