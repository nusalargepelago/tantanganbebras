<script setup lang="ts">
import { Tooltip } from 'frappe-ui'
import { useI18n } from 'vue-i18n'

const props = defineProps<{ labelKey: string; helpKey: string }>()
const { t } = useI18n()
</script>

<template>
  <span class="inline-flex items-center gap-1">
    <span>{{ t(props.labelKey) }}</span>
    <Tooltip :text="t(props.helpKey)" :hover-delay="150" side="bottom">
      <span
        class="lucide-circle-question-mark size-3.5 text-ink-gray-4"
        aria-hidden="true"
      />
    </Tooltip>
  </span>
</template>