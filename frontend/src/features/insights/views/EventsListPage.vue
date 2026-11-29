<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Badge, Button, Select, Spinner } from 'frappe-ui'
import { List, ListCell, ListHeaderCell, ListRow, ListRows } from 'frappe-ui/list'

import AppPageHeader from '@/shared/shell/AppPageHeader.vue'
import ListFoot from '@/shared/components/ListFoot.vue'
import ListHead from '@/shared/components/ListHead.vue'
import ListState from '@/shared/components/ListState.vue'
import ListToolbar from '@/shared/components/ListToolbar.vue'
import { useListControls } from '@/shared/composables/useListControls'
import { categoryLabel, categoryOptions } from '@/shared/labels'
import { useAuthStore } from '@/features/auth/store'
import { useInsightsStore, type EventInsightRow } from '../store'
import { fmtPctValue } from '../format'
import GlossaryDialog from '../GlossaryDialog.vue'
import MetricLabel from '../MetricLabel.vue'
import InsightsTabs from '../InsightsTabs.vue'

const router = useRouter()
const store = useInsightsStore()
const auth = useAuthStore()
const { t } = useI18n()

const category = ref('')
const sort = ref('attempts')
const categoryFilter = computed(() => categoryOptions(true))
const sortOptions = computed(() => [
  { label: t('insights.sortAttempts'), value: 'attempts' },
  { label: t('insights.sortUpdated'), value: 'updated' },
  { label: t('insights.sortName'), value: 'name' },
])
const empty = computed(() => !store.eventsLoading && store.events.length === 0)
const gateReady = ref(false)
const showGlossary = ref(false)

function flagLabel(key: string) {
  return t(`insights.event_flag_${key}`)
}

const columns = {
  base: ['minmax(0,2fr)', '5rem', '6.5rem', '5.5rem'],
  md: ['minmax(0,2fr)', 'minmax(0,1fr)', '5rem', '6.5rem', '6rem', '5.5rem'],
  lg: ['minmax(0,2fr)', 'minmax(0,1fr)', '5rem', '6.5rem', '6rem', '6rem', '5.5rem'],
}

const { search, perPage, reload: refresh, goToPage } = useListControls({
  setPage: (page) => {
    store.eventsPage = page
  },
  fetch: (query) =>
    store.listEvents({
      q: query.search || undefined,
      category: category.value || undefined,
      sort: sort.value,
      page: store.eventsPage,
      perPage: query.perPage,
    }),
})

watch([category, sort], () => {
  store.eventsPage = 1
  refresh()
})

function openRow(item: EventInsightRow) {
  router.push({ name: 'EventInsightDetail', params: { name: item.name } })
}

const fmtPct = fmtPctValue

onMounted(async () => {
  await refresh()
  gateReady.value = true
})
</script>

<template>
  <AppPageHeader :title="t('insights.eventsTitle')">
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

  <div v-else class="mx-auto w-full max-w-6xl space-y-4 px-5 py-6" data-tour="insights-list">
    <InsightsTabs />

    <p v-if="auth.isTeacher" class="text-p-xs text-ink-gray-5">
      {{ t('insights.teacherScopeNote') }}
    </p>

    <ListToolbar
      v-model:search="search"
      v-model:per-page="perPage"
      :show-per-page="!empty"
      :placeholder="t('insights.searchEventsPlaceholder')"
    >
      <Select v-model="category" :options="categoryFilter" class="w-28 max-sm:flex-1" />
      <Select v-model="sort" :options="sortOptions" class="w-40 max-sm:flex-1" />
    </ListToolbar>

    <div>
      <ListState
        :loading="store.eventsLoading"
        :error="store.eventsError"
        :empty="empty"
        icon="lucide-calendar"
        :empty-message="t('insights.noDataBody')"
      >
        <List :row-height="48" :columns="columns" class="list-row-px-3">
          <ListHead>
            <ListHeaderCell>{{ t('insights.event') }}</ListHeaderCell>
            <ListHeaderCell class="max-md:hidden">{{ t('list.category') }}</ListHeaderCell>
            <ListHeaderCell>
              <MetricLabel label-key="insights.attempts" help-key="insights.help.attempts" />
            </ListHeaderCell>
            <ListHeaderCell>
              <MetricLabel
                label-key="insights.completion"
                help-key="insights.help.completion"
              />
            </ListHeaderCell>
            <ListHeaderCell class="max-md:hidden">
              <MetricLabel label-key="insights.accuracy" help-key="insights.help.accuracy" />
            </ListHeaderCell>
            <ListHeaderCell class="max-lg:hidden">
              <MetricLabel
                label-key="insights.rapidGuess"
                help-key="insights.help.rapidGuess"
              />
            </ListHeaderCell>
            <ListHeaderCell>
              <MetricLabel label-key="insights.flags" help-key="insights.help.eventFlags" />
            </ListHeaderCell>
          </ListHead>
          <ListRows :items="store.events" v-slot="{ item }">
            <ListRow :value="item.name" @click="openRow(item)">
              <ListCell>
                <div class="flex min-w-0 flex-col">
                  <span class="truncate text-base-medium text-ink-gray-8">{{ item.eventName }}</span>
                  <span class="truncate text-p-xs text-ink-gray-5">
                    {{ t('insights.attempts') }}: {{ item.attempts }}
                  </span>
                </div>
              </ListCell>
              <ListCell class="max-md:hidden">
                <span class="truncate text-p-sm text-ink-gray-8">{{ categoryLabel(item.category) }}</span>
              </ListCell>
              <ListCell>
                <span class="text-p-sm text-ink-gray-8">{{ item.attempts }}</span>
              </ListCell>
              <ListCell>
                <span class="text-p-sm text-ink-gray-8">{{ fmtPct(item.completionPct) }}</span>
              </ListCell>
              <ListCell class="max-md:hidden">
                <span class="text-p-sm text-ink-gray-8">{{ fmtPct(item.accuracyPct) }}</span>
              </ListCell>
              <ListCell class="max-lg:hidden">
                <span class="text-p-sm text-ink-gray-8">{{ fmtPct(item.rapidGuessPct) }}</span>
              </ListCell>
              <ListCell>
                <Badge
                  v-if="item.flags?.length"
                  :label="flagLabel(item.flags[0])"
                  theme="amber"
                  variant="subtle"
                />
                <span v-else class="text-p-sm text-ink-gray-4">—</span>
              </ListCell>
            </ListRow>
          </ListRows>
        </List>
      </ListState>

      <ListFoot
        v-if="!store.eventsLoading && !store.eventsError && !empty"
        :total="store.eventsTotal"
        :page="store.eventsPage"
        :per-page="store.eventsPerPage"
        @update:page="goToPage"
      />
    </div>
  </div>
</template>