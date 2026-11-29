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
import { useAuthStore } from '@/features/auth/store'
import { fetchSchools, schoolOptions } from '@/shared/masters'
import { useInsightsStore, type StudentInsightRow } from '../store'
import { fmtDwellMs, fmtPctValue } from '../format'
import GlossaryDialog from '../GlossaryDialog.vue'
import MetricLabel from '../MetricLabel.vue'
import InsightsTabs from '../InsightsTabs.vue'

const router = useRouter()
const store = useInsightsStore()
const auth = useAuthStore()
const { t } = useI18n()

const empty = computed(() => !store.studentsLoading && store.students.length === 0)
const gateReady = ref(false)
const showGlossary = ref(false)
const sort = ref('attempts')
const sortOptions = computed(() => [
  { label: t('insights.sortAttempts'), value: 'attempts' },
  { label: t('insights.sortUpdated'), value: 'updated' },
  { label: t('insights.sortName'), value: 'name' },
])
const school = ref('')
const schoolOptionsList = ref<{ label: string; value: string }[]>([])
const schoolFilterOptions = computed(() => [
  { label: t('list.all'), value: '' },
  ...schoolOptionsList.value,
])

async function loadSchoolOptions() {
  try {
    schoolOptionsList.value = schoolOptions(await fetchSchools())
  } catch {
  }
}

function flagLabel(key: string) {
  return t(`insights.student_flag_${key}`)
}

const columns = {
  base: ['minmax(0,1.9fr)', '5rem', '6rem', '5.5rem'],
  md: ['minmax(0,1.9fr)', 'minmax(0,1.25fr)', '5rem', '6rem', '6.5rem', '5.5rem'],
  lg: ['minmax(0,1.9fr)', 'minmax(0,1.25fr)', '5rem', '6rem', '6.5rem', '5.5rem'],
}

const { search, perPage, reload: refresh, goToPage } = useListControls({
  setPage: (page) => {
    store.studentsPage = page
  },
  fetch: (query) =>
    store.listStudents({
      q: query.search || undefined,
      schoolId: school.value || undefined,
      sort: sort.value,
      page: store.studentsPage,
      perPage: query.perPage,
    }),
})

function openRow(item: StudentInsightRow) {
  router.push({ name: 'StudentInsightDetail', params: { userId: item.userId } })
}

watch([school, sort], () => {
  store.studentsPage = 1
  refresh()
})

const fmtDwell = fmtDwellMs
const fmtPct = fmtPctValue

onMounted(async () => {
  await Promise.all([refresh(), loadSchoolOptions()])
  gateReady.value = true
})
</script>

<template>
  <AppPageHeader :title="t('insights.studentsTitle')">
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
      :placeholder="t('insights.searchStudentsPlaceholder')"
    >
      <Select v-if="!auth.isTeacher" v-model="school" :options="schoolFilterOptions" class="w-44 max-sm:flex-1" />
      <Select v-model="sort" :options="sortOptions" class="w-40 max-sm:flex-1" />
    </ListToolbar>

    <div>
      <ListState
        :loading="store.studentsLoading"
        :error="store.studentsError"
        :empty="empty"
        icon="lucide-users"
        :empty-message="t('insights.noDataBody')"
      >
        <List :row-height="48" :columns="columns" class="list-row-px-3">
          <ListHead>
            <ListHeaderCell>{{ t('insights.student') }}</ListHeaderCell>
            <ListHeaderCell class="max-md:hidden">{{ t('list.school') }}</ListHeaderCell>
            <ListHeaderCell>
              <MetricLabel label-key="insights.attempts" help-key="insights.help.attempts" />
            </ListHeaderCell>
            <ListHeaderCell>
              <MetricLabel label-key="insights.accuracy" help-key="insights.help.accuracy" />
            </ListHeaderCell>
            <ListHeaderCell class="max-md:hidden">
              <MetricLabel label-key="insights.avgDwell" help-key="insights.help.avgDwell" />
            </ListHeaderCell>
            <ListHeaderCell>
              <MetricLabel label-key="insights.flags" help-key="insights.help.studentFlags" />
            </ListHeaderCell>
          </ListHead>
          <ListRows :items="store.students" v-slot="{ item }">
            <ListRow :value="item.userId" @click="openRow(item)">
              <ListCell>
                <div class="flex min-w-0 flex-col">
                  <span class="truncate text-base-medium text-ink-gray-8">{{ item.name }}</span>
                  <span class="truncate text-p-xs text-ink-gray-5">{{ item.email }}</span>
                </div>
              </ListCell>
              <ListCell class="max-md:hidden">
                <span class="truncate text-p-sm text-ink-gray-8">
                  {{ item.schoolName ?? '—' }}
                </span>
              </ListCell>
              <ListCell>
                <span class="text-p-sm text-ink-gray-8">{{ item.attempts }}</span>
              </ListCell>
              <ListCell>
                <span class="text-p-sm text-ink-gray-8">{{ fmtPct(item.accuracyPct) }}</span>
              </ListCell>
              <ListCell class="max-md:hidden">
                <span class="text-p-sm text-ink-gray-8">{{ fmtDwell(item.avgDwellMs) }}</span>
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
        v-if="!store.studentsLoading && !store.studentsError && !empty"
        :total="store.studentsTotal"
        :page="store.studentsPage"
        :per-page="store.studentsPerPage"
        @update:page="goToPage"
      />
    </div>
  </div>
</template>