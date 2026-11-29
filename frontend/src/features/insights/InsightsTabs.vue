<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'

const route = useRoute()
const { t } = useI18n()

const tabs = [
  { name: 'InsightsList', label: 'insights.tabQuestions', icon: 'lucide-scan-eye' },
  { name: 'EventInsightList', label: 'insights.tabEvents', icon: 'lucide-calendar' },
  { name: 'StudentInsightList', label: 'insights.tabStudents', icon: 'lucide-users' },
]

function isActive(name: string): boolean {
  const current = String(route.name ?? '')
  if (name === 'InsightsList') {
    return current === 'InsightsList' || current === 'InsightDetail'
  }
  if (name === 'EventInsightList') {
    return current === 'EventInsightList' || current === 'EventInsightDetail'
  }
  return current === 'StudentInsightList' || current === 'StudentInsightDetail'
}

const activeClass = 'bg-surface-elevation-2 text-ink-gray-8'
const idleClass = 'text-ink-gray-6 hover:text-ink-gray-8'
</script>

<template>
  <div class="flex justify-center">
    <div
      class="inline-flex max-w-full items-center gap-1 overflow-x-auto rounded-6 border border-outline-gray-1 bg-surface-gray-1 p-1"
    >
      <router-link
        v-for="tab in tabs"
        :key="tab.name"
        :to="{ name: tab.name }"
        class="flex shrink-0 items-center gap-1.5 rounded-4 px-3 py-1.5 text-p-sm transition-colors"
        :class="isActive(tab.name) ? activeClass : idleClass"
      >
        <span :class="[tab.icon, 'size-4']" aria-hidden="true" />
        {{ t(tab.label) }}
      </router-link>
    </div>
  </div>
</template>