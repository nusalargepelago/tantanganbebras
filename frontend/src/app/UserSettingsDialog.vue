<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  Avatar,
  Button,
  FormControl,
  SettingsBody,
  SettingsContent,
  SettingsDialog,
  SettingsHeader,
  SettingsNavGroup,
  SettingsNavItem,
  SettingsPanel,
  Select,
  SettingsRow,
  SettingsSidebar,
  Switch,
  Tree,
  toast,
} from 'frappe-ui'
import type { DropInfo, MoveContext, TreeNode } from 'frappe-ui'

import { useAuthStore } from '@/features/auth/store'
import { openCatalog } from '@/app/tour/store'
import BrandLogo from '@/shared/components/BrandLogo.vue'
import { languageOptions } from '@/app/i18n'
import { brand, type BrandMeta } from '@/shared/brand'
import LogoCropper from './LogoCropper.vue'
import { useBrandStore } from './brandStore'
import { useMenuStore } from './menuStore'
import ThemeSwitcher from './ThemeSwitcher.vue'

const open = defineModel<boolean>('open', { default: false })
const activeTab = defineModel<string>('tab', { default: 'profile' })

const emit = defineEmits<{ logout: [] }>()

const { t, locale } = useI18n()
const auth = useAuthStore()
const menu = useMenuStore()
const brandStore = useBrandStore()

const user = computed(() => auth.user)
const displayName = computed(() => user.value?.fullName || user.value?.email || '')
const isAdmin = computed(() => user.value?.appRole === 'admin')

const language = computed({
  get: () => locale.value,
  set: (value: string | number | null) => {
    if (typeof value === 'string') locale.value = value
  },
})

function onLogout() {
  open.value = false
  emit('logout')
}

function openGuide() {
  open.value = false
  openCatalog()
}

const memberSince = computed(() => {
  const created = user.value?.createdOn
  if (!created) return '—'
  return new Intl.DateTimeFormat(locale.value, { dateStyle: 'medium' }).format(
    new Date(created),
  )
})

const menuBusy = computed(() => menu.saving || !menu.loaded)

const menuNodes = computed<TreeNode[]>(() =>
  menu.allItems.map((item) => ({
    key: item.key,
    label: t(item.labelKey),
    icon: item.icon,
  })),
)

function isHidden(key: unknown): boolean {
  return typeof key === 'string' && menu.hidden.includes(key)
}

function canMove({ position }: MoveContext): boolean {
  return position !== 'inside'
}

async function onDragEnd(info: DropInfo | null) {
  if (!info || info.position === 'inside') return
  const saved = await menu.move(info.oldIndex, info.newIndex)
  if (!saved && menu.error) toast.error(menu.error)
}

async function onVisibility(key: unknown, visible: boolean) {
  if (typeof key !== 'string') return
  const saved = await menu.setVisible(key, visible)
  if (!saved && menu.error) toast.error(menu.error)
}

const ALLOWED_LOGO_TYPES = ['image/png', 'image/jpeg', 'image/webp', 'image/gif']
const ALLOWED_LOGO_EXTS = ['png', 'jpg', 'jpeg', 'webp', 'gif']
const MAX_LOGO_BYTES = 5 * 1024 * 1024

const logoInput = ref<HTMLInputElement | null>(null)
const pendingLogoFile = shallowRef<File | null>(null)
const uploadingLogo = computed(() => brandStore.uploading)
const removingLogo = computed(() => brandStore.removing)
const logoBusy = computed(() => brandStore.busy)
const savingMeta = computed(() => brandStore.savingMeta)

function brandMetaFromBrand(): BrandMeta {
  return {
    name: brand.name,
    tagline: brand.tagline,
    description: brand.description,
    siteUrl: brand.siteUrl,
  }
}

const brandForm = ref<BrandMeta>(brandMetaFromBrand())

async function saveBrandMeta() {
  const saved = await brandStore.saveMeta({ ...brandForm.value })
  if (saved) {
    brandForm.value = brandMetaFromBrand()
    toast.success(t('settings.brand.details.saved'))
  } else {
    toast.error(brandStore.error)
  }
}

function pickLogo() {
  if (logoBusy.value || pendingLogoFile.value) return
  logoInput.value?.click()
}

function isSupportedLogo(file: File): boolean {
  if (ALLOWED_LOGO_TYPES.includes(file.type)) return true
  if (file.type) return false
  const ext = file.name.split('.').pop()?.toLowerCase() ?? ''
  return ALLOWED_LOGO_EXTS.includes(ext)
}

function onLogoSelected(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || logoBusy.value || pendingLogoFile.value) return

  if (!isSupportedLogo(file)) {
    toast.error(t('settings.brand.invalidType'))
    return
  }
  if (file.size > MAX_LOGO_BYTES) {
    toast.error(t('settings.brand.tooLarge'))
    return
  }

  pendingLogoFile.value = file
}

function onCropCancel() {
  if (uploadingLogo.value) return
  pendingLogoFile.value = null
}

function onCropError() {
  toast.error(t('settings.brand.updateFailed'))
}

async function onCropApply(blob: Blob) {
  if (brandStore.uploading) return
  if (blob.size > MAX_LOGO_BYTES) {
    toast.error(t('settings.brand.tooLarge'))
    return
  }

  const ok = await brandStore.uploadLogo(
    new File([blob], 'logo.png', { type: 'image/png' }),
  )
  if (ok) {
    pendingLogoFile.value = null
    toast.success(t('settings.brand.updated'))
  } else {
    toast.error(brandStore.error)
  }
}

async function removeLogo() {
  if (logoBusy.value || pendingLogoFile.value) return

  const ok = await brandStore.removeLogo()
  if (ok) {
    toast.success(t('settings.brand.removed'))
  } else {
    toast.error(brandStore.error)
  }
}

watch([open, activeTab], ([isOpen, tab]) => {
  if (!isOpen || tab !== 'brand') {
    pendingLogoFile.value = null
    return
  }
  brandForm.value = brandMetaFromBrand()
})
</script>

<template>
  <SettingsDialog v-model:open="open" v-model:tab="activeTab">
    <template #title>{{ t('settings.title') }}</template>

    <SettingsSidebar>
      <SettingsNavGroup :label="t('settings.nav.user')">
        <SettingsNavItem value="profile">
          <template #prefix>
            <Avatar size="xs" :label="displayName" />
          </template>
          {{ t('settings.profile.title') }}
        </SettingsNavItem>
        <SettingsNavItem value="preferences">
          <template #prefix>
            <span class="lucide-sliders-horizontal size-4 text-ink-gray-6" />
          </template>
          {{ t('settings.preferences.title') }}
        </SettingsNavItem>
        <SettingsNavItem value="menu">
          <template #prefix>
            <span class="lucide-list size-4 text-ink-gray-6" />
          </template>
          {{ t('settings.menu.title') }}
        </SettingsNavItem>
      </SettingsNavGroup>

      <SettingsNavGroup v-if="isAdmin" :label="t('settings.nav.app')">
        <SettingsNavItem value="brand">
          <template #prefix>
            <span class="lucide-image size-4 text-ink-gray-6" />
          </template>
          {{ t('settings.brand.title') }}
        </SettingsNavItem>
      </SettingsNavGroup>
    </SettingsSidebar>

    <SettingsContent class="settings-content">
      <SettingsPanel value="profile">
        <SettingsHeader class="settings-header" :title="t('settings.profile.title')">
          <template #actions>
            <Button
              variant="ghost"
              icon-left="lucide-x"
              :label="t('shared.close')"
              class="sm:hidden"
              @click="open = false"
            />
          </template>
        </SettingsHeader>
        <SettingsBody class="settings-body">
          <div class="flex items-center gap-4 pt-6">
            <Avatar size="xl" :label="displayName" />
            <div class="min-w-0">
              <div class="truncate text-base-medium text-ink-gray-8">
                {{ displayName }}
              </div>
              <p class="truncate text-p-sm text-ink-gray-5">{{ user?.email }}</p>
            </div>
          </div>

          <div class="mt-8 divide-y divide-outline-gray-1">
            <SettingsRow :title="t('settings.profile.fullName')">
              <span class="text-base text-ink-gray-6">{{ user?.fullName || '—' }}</span>
            </SettingsRow>
            <SettingsRow :title="t('settings.profile.email')">
              <span class="text-base text-ink-gray-6">{{ user?.email || '—' }}</span>
            </SettingsRow>
            <SettingsRow :title="t('settings.profile.username')">
              <span class="text-base text-ink-gray-6">{{ user?.username || '—' }}</span>
            </SettingsRow>
            <SettingsRow :title="t('settings.profile.role')">
              <span class="text-base capitalize text-ink-gray-6">
                {{ user?.appRole || '—' }}
              </span>
            </SettingsRow>
            <SettingsRow :title="t('settings.profile.memberSince')">
              <span class="text-base text-ink-gray-6">{{ memberSince }}</span>
            </SettingsRow>
          </div>

          <div
            class="mt-8 flex flex-col gap-2 border-t border-outline-gray-1 pt-4 sm:hidden"
          >
            <Button
              variant="outline"
              theme="gray"
              icon-left="lucide-compass"
              :label="t('tour.menu')"
              @click="openGuide"
            />
            <Button
              :label="t('menu.logout')"
              icon-left="lucide-log-out"
              theme="red"
              variant="subtle"
              @click="onLogout"
            />
          </div>
        </SettingsBody>
      </SettingsPanel>

      <SettingsPanel value="preferences">
        <SettingsHeader class="settings-header" :title="t('settings.preferences.title')">
          <template #actions>
            <Button
              variant="ghost"
              icon-left="lucide-x"
              :label="t('shared.close')"
              class="sm:hidden"
              @click="open = false"
            />
          </template>
        </SettingsHeader>
        <SettingsBody class="settings-body">
          <div class="mt-8 divide-y divide-outline-gray-1">
            <div class="flex flex-col gap-3 py-3.5 sm:flex-row sm:items-center sm:gap-8">
              <div class="min-w-0 flex-1">
                <div class="text-base-medium leading-tighter text-ink-gray-8">
                  {{ t('settings.preferences.theme') }}
                </div>
                <div class="mt-1 text-base leading-5 text-ink-gray-6">
                  {{ t('settings.preferences.themeDescription') }}
                </div>
              </div>
              <div class="sm:shrink-0">
                <ThemeSwitcher />
              </div>
            </div>

            <div class="flex flex-col gap-3 py-3.5 sm:flex-row sm:items-center sm:gap-8">
              <div class="min-w-0 flex-1">
                <div class="text-base-medium leading-tighter text-ink-gray-8">
                  {{ t('settings.preferences.language') }}
                </div>
                <div class="mt-1 text-base leading-5 text-ink-gray-6">
                  {{ t('settings.preferences.languageDescription') }}
                </div>
              </div>
              <div class="sm:shrink-0">
                <Select
                  v-model="language"
                  :options="languageOptions"
                  :aria-label="t('settings.preferences.language')"
                  class="w-full sm:w-44"
                />
              </div>
            </div>
          </div>
        </SettingsBody>
      </SettingsPanel>

      <SettingsPanel value="menu">
        <SettingsHeader class="settings-header" :title="t('settings.menu.title')">
          <template #actions>
            <Button
              variant="ghost"
              icon-left="lucide-x"
              :label="t('shared.close')"
              class="sm:hidden"
              @click="open = false"
            />
          </template>
        </SettingsHeader>
        <SettingsBody class="settings-body">
          <p class="mt-6 text-p-sm leading-5 text-ink-gray-5">
            {{ t('settings.menu.description') }}
          </p>

          <div class="mt-4 rounded-6 border border-outline-gray-1 p-1">
            <Tree
              :nodes="menuNodes"
              node-key="key"
              draggable
              guides="none"
              :disabled="menuBusy"
              :move="canMove"
              @drag-end="onDragEnd"
            >
              <template #item="{ node }">
                <div class="flex w-full items-center gap-2.5 py-2">
                  <span
                    class="lucide-grip-vertical size-4 shrink-0 text-ink-gray-4"
                    aria-hidden="true"
                  />
                  <span
                    :class="node.icon"
                    class="size-4 shrink-0 text-ink-gray-6"
                    aria-hidden="true"
                  />
                  <span
                    class="min-w-0 flex-1 truncate text-base leading-tighter"
                    :class="isHidden(node.key) ? 'text-ink-gray-5' : 'text-ink-gray-8'"
                  >
                    {{ node.label }}
                  </span>
                  <Switch
                    :model-value="!isHidden(node.key)"
                    :disabled="menuBusy"
                    :aria-label="t('settings.menu.show', { name: node.label })"
                    @update:model-value="
                      (visible: boolean) => onVisibility(node.key, visible)
                    "
                  />
                </div>
              </template>
            </Tree>
          </div>
        </SettingsBody>
      </SettingsPanel>

      <SettingsPanel v-if="isAdmin" value="brand">
        <SettingsHeader class="settings-header" :title="t('settings.brand.title')">
          <template #actions>
            <Button
              variant="ghost"
              icon-left="lucide-x"
              :label="t('shared.close')"
              class="sm:hidden"
              @click="open = false"
            />
          </template>
        </SettingsHeader>
        <SettingsBody class="settings-body">
          <form class="mt-6 space-y-4" @submit.prevent="saveBrandMeta">
            <p class="text-p-sm leading-5 text-ink-gray-5">
              {{ t('settings.brand.details.help') }}
            </p>
            <FormControl
              v-model="brandForm.name"
              :label="t('settings.brand.details.name')"
              :placeholder="t('settings.brand.details.namePlaceholder')"
              maxlength="64"
              required
            />
            <FormControl
              v-model="brandForm.tagline"
              :label="t('settings.brand.details.tagline')"
              :placeholder="t('settings.brand.details.taglinePlaceholder')"
              maxlength="120"
            />
            <FormControl
              v-model="brandForm.description"
              type="textarea"
              :label="t('settings.brand.details.description')"
              :placeholder="t('settings.brand.details.descriptionPlaceholder')"
              maxlength="300"
            />
            <FormControl
              v-model="brandForm.siteUrl"
              type="url"
              :label="t('settings.brand.details.siteUrl')"
              :placeholder="t('settings.brand.details.siteUrlPlaceholder')"
              maxlength="512"
            />
            <Button
              type="submit"
              variant="solid"
              theme="gray"
              :label="t('settings.brand.details.save')"
              :loading="savingMeta"
              :disabled="logoBusy"
            />
          </form>

          <div class="mt-8 border-t border-outline-gray-1 pt-6">
            <p class="text-p-sm leading-5 text-ink-gray-5">
              {{ t('settings.brand.description') }}
            </p>

            <template v-if="!pendingLogoFile">
              <div class="mt-6 flex items-center gap-4">
                <BrandLogo size="lg" class="shrink-0 border border-outline-gray-1">
                  <div class="flex h-full w-full items-center justify-center text-ink-gray-5">
                    <span class="lucide-image size-5" aria-hidden="true" />
                  </div>
                </BrandLogo>
                <div class="min-w-0 flex-1">
                  <div class="text-base-medium leading-tighter text-ink-gray-8">
                    {{ t('settings.brand.logo') }}
                  </div>
                  <p class="mt-1 text-p-sm leading-5 text-ink-gray-5">
                    {{ t('settings.brand.logoDescription') }}
                  </p>
                </div>
              </div>

              <div class="mt-4 flex flex-wrap gap-2">
                <Button
                  variant="solid"
                  theme="gray"
                  icon-left="lucide-upload"
                  :label="
                    brand.logoUrl
                      ? t('settings.brand.replace')
                      : t('settings.brand.upload')
                  "
                  :loading="uploadingLogo"
                  :disabled="removingLogo"
                  @click="pickLogo"
                />
                <Button
                  v-if="brand.logoUrl"
                  variant="subtle"
                  theme="red"
                  icon-left="lucide-trash-2"
                  :label="t('settings.brand.remove')"
                  :loading="removingLogo"
                  :disabled="uploadingLogo"
                  @click="removeLogo"
                />
              </div>
            </template>
            <LogoCropper
              v-else
              :file="pendingLogoFile"
              :busy="uploadingLogo"
              @cancel="onCropCancel"
              @apply="onCropApply"
              @error="onCropError"
            />

            <input
              ref="logoInput"
              type="file"
              accept="image/png,image/jpeg,image/webp,image/gif,.png,.jpg,.jpeg,.webp,.gif"
              class="hidden"
              @change="onLogoSelected"
            />
          </div>
        </SettingsBody>
      </SettingsPanel>
    </SettingsContent>
  </SettingsDialog>
</template>

<style scoped>
/*
 * frappe-ui paints the settings tab shell at 100vw inside a card the dialog
 * insets by 1rem a side, and hardcodes a 4.4rem panel inset meant for desktop.
 * On a phone that leaves ~250px of content and clips the panel's right edge, so
 * below sm the panel is clamped to the card and the inset becomes 1.25rem.
 */
@media (max-width: 639px) {
  .settings-content {
    width: calc(100vw - 2rem);
  }

  .settings-header {
    padding-inline: 1.25rem;
    padding-top: 1.5rem;
  }

  .settings-body :deep([data-slot='scroll-area-viewport']) {
    padding-inline: 1.25rem;
  }
}
</style>
