<script setup lang="ts">
import { Dialog } from 'frappe-ui'
import { useI18n } from 'vue-i18n'

import { INSIGHT_FLAGS, INSIGHT_METRICS } from './metrics'

const open = defineModel<boolean>('open', { default: false })
const { t } = useI18n()
</script>

<template>
  <Dialog
    v-model:open="open"
    :title="t('insights.glossaryTitle')"
    size="lg"
    :show-close-button="true"
  >
    <div class="space-y-5">
      <p class="text-p-sm text-ink-gray-6">{{ t('insights.glossaryIntro') }}</p>

      <div class="grid gap-2 sm:grid-cols-3">
        <div class="rounded-6 border border-outline-gray-1 p-3">
          <p class="text-base-medium text-ink-gray-8">{{ t('insights.loadIntrinsic') }}</p>
          <p class="mt-1 text-p-sm text-ink-gray-5">{{ t('insights.loadIntrinsicBody') }}</p>
        </div>
        <div class="rounded-6 border border-outline-gray-1 p-3">
          <p class="text-base-medium text-ink-gray-8">{{ t('insights.loadExtraneous') }}</p>
          <p class="mt-1 text-p-sm text-ink-gray-5">{{ t('insights.loadExtraneousBody') }}</p>
        </div>
        <div class="rounded-6 border border-outline-gray-1 p-3">
          <p class="text-base-medium text-ink-gray-8">{{ t('insights.loadGermane') }}</p>
          <p class="mt-1 text-p-sm text-ink-gray-5">{{ t('insights.loadGermaneBody') }}</p>
        </div>
      </div>

      <div>
        <h3 class="text-base-medium text-ink-gray-8">{{ t('insights.glossaryMetricsTitle') }}</h3>
        <dl class="mt-2 space-y-2">
          <div
            v-for="metric in INSIGHT_METRICS"
            :key="metric.key"
            class="grid gap-0.5 sm:grid-cols-[11rem,1fr] sm:gap-3"
          >
            <dt class="text-p-sm-medium text-ink-gray-8">{{ t(metric.label) }}</dt>
            <dd class="text-p-sm text-ink-gray-5">{{ t(metric.help) }}</dd>
          </div>
        </dl>
      </div>

      <div>
        <h3 class="text-base-medium text-ink-gray-8">{{ t('insights.glossaryFlagsTitle') }}</h3>
        <dl class="mt-2 space-y-2">
          <div
            v-for="flag in INSIGHT_FLAGS"
            :key="flag.key"
            class="grid gap-0.5 sm:grid-cols-[11rem,1fr] sm:gap-3"
          >
            <dt class="text-p-sm-medium text-ink-gray-8">{{ t(flag.label) }}</dt>
            <dd class="text-p-sm text-ink-gray-5">{{ t(flag.help) }}</dd>
          </div>
        </dl>
      </div>
    </div>
  </Dialog>
</template>