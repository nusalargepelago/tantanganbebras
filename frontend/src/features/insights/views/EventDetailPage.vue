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

const name = computed(() => route.params.name as string)
const gateReady = ref(false)
const showGlossary = ref(false)
const data = computed(() => store.eventDetail)
const hasData = computed(() => (data.value?.attempts ?? 0) > 0)

const stats = computed(() => {
  const d = data.value
  if (!d) return []
  return [
    { labelKey: 'insights.attempts', helpKey: 'insights.help.attempts', value: String(d.attempts) },
    {
      labelKey: 'insights.completion',
      helpKey: 'insights.help.completion',
      value: fmtPctValue(d.completionPct),
    },
    {
      labelKey: 'insights.avgScore',
      helpKey: 'insights.help.avgScore',
      value: d.avgScore == null ? '—' : String(d.avgScore),
    },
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
      labelKey: 'insights.rapidGuess',
      helpKey: 'insights.help.rapidGuess',
      value: fmtPctValue(d.rapidGuessPct),
    },
  ]
})

const flags = computed(() =>
  (data.value?.flags ?? []).map((key) => ({ key, label: t(`insights.event_flag_${key}`) })),
)

const fatigueRows = computed(() => {
  const map = data.value?.dropOffByPosition ?? {}
  const entries = Object.entries(map).sort((a, b) => Number(a[0]) - Number(b[0]))
  const max = entries.reduce((m, [, n]) => Math.max(m, n), 0)
  return entries.map(([pos, count]) => ({
    position: Number(pos) + 1,
    count,
    pct: max ? Math.round((count / max) * 100) : 0,
  }))
})

const hasFatigue = computed(() => fatigueRows.value.length > 0)

onMounted(async () => {
  await store.fetchEventDetail(name.value)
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

    <ErrorMessage v-if="store.eventDetailError" :message="store.eventDetailError" />

    <template v-else-if="data">
      <div class="space-y-1">
        <h1 class="text-2xl-semibold text-ink-gray-8">{{ data.eventName }}</h1>
        <p class="truncate text-p-sm text-ink-gray-5">{{ data.name }}</p>
        <div class="flex flex-wrap items-center gap-1.5 pt-1">
          <Badge :label="categoryLabel(data.category)" variant="subtle" />
          <Badge :label="t('insights.timeLimitValue', { n: data.timeLimit })" variant="subtle" />
          <Badge
            v-for="flag in flags"
            :key="flag.key"
            :label="flag.label"
            theme="amber"
            variant="subtle"
          />
        </div>
      </div>

      <div
        v-if="!hasData"
        class="flex flex-col items-center gap-2 rounded-6 border border-outline-gray-1 py-12 text-center"
      >
        <span class="lucide-calendar size-8 text-ink-gray-4" aria-hidden="true" />
        <p class="text-base-medium text-ink-gray-8">{{ t('insights.noDataTitle') }}</p>
        <p class="max-w-md text-p-sm text-ink-gray-5">{{ t('insights.noDataBody') }}</p>
      </div>

      <template v-else>
        <div class="grid grid-cols-2 gap-3 sm:grid-cols-3">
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

        <div class="rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4">
          <h3 class="text-base-medium text-ink-gray-8">{{ t('insights.eventQuestionsTitle') }}</h3>
          <div class="mt-2 divide-y divide-outline-gray-1">
            <div
              v-for="q in data.questions"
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
        </div>

        <div
          v-if="hasFatigue"
          class="rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-4"
        >
          <h3 class="text-base-medium text-ink-gray-8">{{ t('insights.fatigueTitle') }}</h3>
          <p class="mt-1 text-p-xs text-ink-gray-5">{{ t('insights.fatigueBody') }}</p>
          <div class="mt-3 space-y-2">
            <div v-for="row in fatigueRows" :key="row.position" class="flex items-center gap-3">
              <span class="w-24 shrink-0 text-p-xs text-ink-gray-6">
                {{ t('insights.position', { n: row.position }) }}
              </span>
              <div class="h-2 flex-1 overflow-hidden rounded-full bg-surface-gray-2">
                <div
                  class="h-full rounded-full bg-surface-gray-7"
                  :style="{ width: `${row.pct}%` }"
                ></div>
              </div>
              <span class="w-16 shrink-0 text-right text-p-xs text-ink-gray-5">{{ row.count }}</span>
            </div>
          </div>
        </div>
      </template>
    </template>
  </div>
</template>