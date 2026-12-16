<template>
  <div class="org-settings-page">
    <div class="page-header">
      <div class="header-left">
        <router-link v-if="isSuperAdmin" to="/cafes" class="back-link">
          <i class="fas fa-arrow-left"></i>
          <span>К списку заведений</span>
        </router-link>
        <h1 class="page-heading">
          Настройки заведения
          <span v-if="cafe?.name" class="cafe-name-accent">— {{ cafe.name }}</span>
        </h1>
        <p class="page-subtitle">
          Управление банкетными залами, их цветами в календарях, привязкой столов iiko и расписанием автоматической выгрузки.
        </p>
      </div>

      <div class="header-badges">
        <a
          v-if="cafe?.public_calendar && cafe?.public_url"
          :href="cafe.public_url"
          target="_blank"
          class="header-action-pill"
        >
          <i class="fas fa-external-link-alt"></i>
          <span>Публичный календарь</span>
        </a>
        <div :class="['status-pill', schedule.is_enabled ? 'active' : 'muted']">
          <i class="fas fa-plug"></i>
          <span>iikoCloud: {{ schedule.is_enabled ? 'включён' : 'выключен' }}</span>
        </div>
      </div>
    </div>

    <!-- Табы -->
    <div class="settings-tabs">
      <button
        type="button"
        :class="['tab-btn', { active: activeTab === 'halls' }]"
        @click="activeTab = 'halls'"
      >
        <i class="fas fa-door-open"></i>
        <span>Залы и привязка iiko</span>
        <span class="tab-count">{{ halls.length }}</span>
      </button>

      <button
        v-if="iikoModuleAvailable"
        type="button"
        :class="['tab-btn', { active: activeTab === 'schedule' }]"
        @click="activeTab = 'schedule'"
      >
        <i class="fas fa-clock"></i>
        <span>Выгрузка iiko и расписание</span>
      </button>

      <button
        v-if="isSuperAdmin && iikoModuleAvailable"
        type="button"
        :class="['tab-btn', { active: activeTab === 'connection' }]"
        @click="activeTab = 'connection'"
      >
        <i class="fas fa-key"></i>
        <span>Подключение iikoCloud (API)</span>
      </button>
    </div>

    <div v-if="loading" class="state-card">
      <i class="fas fa-spinner fa-spin"></i>
      <span>Загрузка настроек заведения...</span>
    </div>

    <div v-else-if="loadError" class="alert-box error">
      <i class="fas fa-exclamation-triangle"></i>
      <span>{{ loadError }}</span>
    </div>

    <!-- ==================== TAB 1: HALLS ==================== -->
    <div v-else-if="activeTab === 'halls'" class="tab-content">
      <div class="settings-card">
        <div class="card-header">
          <div>
            <h2>Банкетные залы и привязка столов iiko</h2>
            <p class="card-desc">
              Выберите доступный зал (секцию) и стол из iiko и присвойте им название зала в системе Mevent и цвет метки для календарей.
            </p>
          </div>
          <div class="header-btn-group">
            <button
              v-if="schedule.is_enabled"
              type="button"
              class="btn-outline"
              :disabled="refreshingSections"
              @click="handleRefreshSections"
            >
              <i :class="refreshingSections ? 'fas fa-spinner fa-spin' : 'fas fa-sync-alt'"></i>
              <span>{{ refreshingSections ? 'Загрузка...' : 'Загрузить залы и столы из iiko' }}</span>
            </button>
            <button type="button" class="btn-primary" @click="openCreateHall">
              <i class="fas fa-plus"></i>
              <span>Добавить зал</span>
            </button>
          </div>
        </div>

        <div v-if="hallMessage" class="alert-box success">
          <i class="fas fa-check-circle"></i>
          <span>{{ hallMessage }}</span>
        </div>
        <div v-if="hallError" class="alert-box error">
          <i class="fas fa-exclamation-circle"></i>
          <span>{{ hallError }}</span>
        </div>

        <div v-if="schedule.is_enabled && !iikoSections.length" class="hint-banner">
          <i class="fas fa-info-circle"></i>
          <span>
            Список доступных залов и столов из iiko ещё не загружен. Нажмите <strong>«Загрузить залы и столы из iiko»</strong> выше
            <template v-if="isSuperAdmin">
              или выполните проверку подключения во вкладке <strong>«Подключение iikoCloud (API)»</strong>.
            </template>
            <template v-else>.</template>
          </span>
        </div>

        <div v-if="!halls.length" class="empty-halls">
          <i class="fas fa-door-open"></i>
          <p>Залы пока не добавлены</p>
          <span>Добавьте первый банкетный зал, задайте ему цвет и при необходимости привяжите стол из iiko.</span>
        </div>

        <div v-else class="halls-grid">
          <div
            v-for="hall in halls"
            :key="hall.id"
            :class="['hall-card', { inactive: !hall.is_active }]"
            :style="{ '--hall-color': hall.color || '#4f46e5' }"
          >
            <div class="hall-color-strip"></div>
            <div class="hall-card-body">
              <div class="hall-card-top">
                <div class="hall-title-wrap">
                  <span class="hall-dot" :style="{ backgroundColor: hall.color || '#4f46e5' }"></span>
                  <h3>{{ hall.name }}</h3>
                </div>
                <span :class="['mini-badge', hall.is_active ? 'active' : 'muted']">
                  {{ hall.is_active ? 'Активен' : 'Скрыт' }}
                </span>
              </div>

              <div class="hall-meta-list">
                <div class="hall-meta-item">
                  <i class="fas fa-users"></i>
                  <span>{{ hall.capacity ? `До ${hall.capacity} гостей` : 'Вместимость не указана' }}</span>
                </div>
                <div class="hall-meta-item">
                  <i class="fas fa-palette"></i>
                  <code>{{ hall.color || '#4f46e5' }}</code>
                </div>
                <div class="hall-meta-item iiko-link-item">
                  <i class="fas fa-link"></i>
                  <span v-if="hall.iiko_table_id || hall.iiko_section_id">
                    iiko: <strong>{{ hall.iiko_table_label || hall.iiko_table_id || hall.iiko_section_id }}</strong>
                  </span>
                  <span v-else class="muted-text">Без привязки к iiko</span>
                </div>
              </div>

              <div class="hall-card-actions">
                <button type="button" class="btn-outline sm" @click="openEditHall(hall)">
                  <i class="fas fa-edit"></i>
                  <span>Изменить</span>
                </button>
                <button type="button" class="btn-danger-outline sm" @click="confirmDeleteHall(hall)">
                  <i class="fas fa-trash"></i>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Справочник доступных залов и столов из iiko с быстрой привязкой -->
      <div v-if="schedule.is_enabled && iikoSections.length" class="settings-card">
        <div class="card-header">
          <div>
            <h2>Доступные залы и столы из iiko</h2>
            <p class="card-desc">
              Нажмите «Привязать», чтобы сразу присвоить залу и столу из iiko название банкетного зала в Mevent.
            </p>
          </div>
          <span class="mini-badge active">
            Залов: {{ iikoSections.length }} · Столов: {{ iikoTableOptions.length }}
          </span>
        </div>

        <div class="iiko-sections-catalog">
          <div v-for="sec in iikoSections" :key="sec.sectionId" class="iiko-sec-block">
            <div class="iiko-sec-title">
              <i class="fas fa-layer-group"></i>
              <strong>{{ sec.sectionName }}</strong>
              <span class="sec-table-count">{{ sec.tables.length }} ст.</span>
            </div>
            <div v-if="!sec.tables.length" class="iiko-table-row">
              <div class="iiko-table-info">
                <span class="muted-text">Столы из iikoCloud не получены — можно привязать весь зал целиком</span>
                <span v-if="findMappedHallBySectionId(sec.sectionId)" class="mapped-hall-tag">
                  <span
                    class="hall-dot sm-dot"
                    :style="{ backgroundColor: findMappedHallBySectionId(sec.sectionId).color }"
                  ></span>
                  {{ findMappedHallBySectionId(sec.sectionId).name }}
                </span>
              </div>
              <button
                v-if="findMappedHallBySectionId(sec.sectionId)"
                type="button"
                class="btn-outline sm"
                @click="openEditHall(findMappedHallBySectionId(sec.sectionId))"
              >
                <i class="fas fa-edit"></i>
                <span>Изменить</span>
              </button>
              <button
                v-else
                type="button"
                class="btn-primary sm"
                @click="openCreateHallForIikoSection(sec)"
              >
                <i class="fas fa-link"></i>
                <span>Привязать весь зал</span>
              </button>
            </div>
            <div v-else class="iiko-tables-chips">
              <div
                v-for="tbl in sec.tables"
                :key="tbl.id"
                :class="['iiko-table-row', { mapped: Boolean(findMappedHallByTableId(tbl.id)) }]"
              >
                <div class="iiko-table-info">
                  <span class="tbl-name">{{ tbl.label }}</span>
                  <span v-if="findMappedHallByTableId(tbl.id)" class="mapped-hall-tag">
                    <span
                      class="hall-dot sm-dot"
                      :style="{ backgroundColor: findMappedHallByTableId(tbl.id).color }"
                    ></span>
                    {{ findMappedHallByTableId(tbl.id).name }}
                  </span>
                </div>
                <button
                  v-if="findMappedHallByTableId(tbl.id)"
                  type="button"
                  class="btn-outline sm"
                  @click="openEditHall(findMappedHallByTableId(tbl.id))"
                >
                  <i class="fas fa-edit"></i>
                  <span>Изменить</span>
                </button>
                <button
                  v-else
                  type="button"
                  class="btn-primary sm"
                  @click="openCreateHallForIikoTable(sec, tbl)"
                >
                  <i class="fas fa-link"></i>
                  <span>Привязать</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== TAB 2: IIKO SCHEDULE ==================== -->
    <div v-else-if="activeTab === 'schedule'" class="tab-content">
      <div v-if="!schedule.is_enabled" class="settings-card">
        <div class="disabled-iiko-box">
          <i class="fas fa-plug"></i>
          <h3>Интеграция iikoCloud не активирована</h3>
          <p>
            Для этого заведения интеграция с iikoCloud пока выключена.
            <template v-if="isSuperAdmin">
              Включите её и введите API-ключ во вкладке «Подключение iikoCloud (API)».
            </template>
            <template v-else>
              Обратитесь к суперадминистратору, чтобы подключить iikoCloud API.
            </template>
          </p>
          <button
            v-if="isSuperAdmin"
            type="button"
            class="btn-primary"
            @click="activeTab = 'connection'"
          >
            <i class="fas fa-key"></i>
            <span>Перейти к подключению iikoCloud</span>
          </button>
        </div>
      </div>

      <template v-else>
        <!-- Статус синхронизации -->
        <div class="status-summary-grid">
          <div class="summary-tile">
            <span class="tile-label">Автовыгрузка</span>
            <strong :class="scheduleForm.auto_sync_enabled ? 'text-success' : 'text-muted'">
              {{ scheduleForm.auto_sync_enabled ? `Каждые ${scheduleForm.sync_interval_hours} ч.` : 'Выключена' }}
            </strong>
            <span class="tile-sub">
              Окно: {{ scheduleForm.sync_window_start }} – {{ scheduleForm.sync_window_end }}
            </span>
          </div>

          <div class="summary-tile">
            <span class="tile-label">Последняя выгрузка</span>
            <strong>{{ schedule.last_sync_at ? formatDateTime(schedule.last_sync_at) : 'Ещё не запускалась' }}</strong>
            <span class="tile-sub" v-if="schedule.iiko_organization_name">
              iiko: {{ schedule.iiko_organization_name }}
            </span>
          </div>

          <div class="summary-tile">
            <span class="tile-label">Следующая по расписанию</span>
            <strong>
              {{
                scheduleForm.auto_sync_enabled && schedule.next_sync_at
                  ? formatDateTime(schedule.next_sync_at)
                  : 'Не запланирована'
              }}
            </strong>
            <span class="tile-sub">Сверка отмен iiko включена автоматически</span>
          </div>
        </div>

        <!-- Статус терминальных групп (Онлайн / Офлайн) -->
        <div v-if="scheduleTerminals.length" class="terminal-status-strip">
          <div class="terminal-status-head">
            <span class="terminal-status-title">
              <i class="fas fa-desktop"></i>
              <span>Статус касс iikoFront</span>
            </span>
            <button
              type="button"
              class="btn-outline sm"
              :disabled="checkingTerminalStatus"
              @click="checkTerminalStatus"
            >
              <i :class="checkingTerminalStatus ? 'fas fa-spinner fa-spin' : 'fas fa-heartbeat'"></i>
              <span>{{ checkingTerminalStatus ? 'Проверка...' : 'Проверить статус' }}</span>
            </button>
          </div>
          <div class="terminal-pills-row">
            <span
              v-for="tg in scheduleTerminals"
              :key="tg.id"
              :class="[
                'terminal-pill',
                tg.isAlive === true ? 'online' : tg.isAlive === false ? 'offline' : 'unknown',
              ]"
            >
              <span class="tg-dot"></span>
              <span>{{ tg.name || tg.id }}</span>
              <strong>{{ tg.isAlive === true ? 'Онлайн' : tg.isAlive === false ? 'Офлайн' : 'Неизвестно' }}</strong>
            </span>
          </div>
          <div v-if="offlineScheduleTerminals.length" class="terminal-offline-note">
            <i class="fas fa-exclamation-triangle"></i>
            <span>
              Касса <strong>{{ offlineScheduleTerminals.map((t) => t.name || t.id).join(', ') }}</strong> сейчас офлайн — iikoCloud не отдаёт банкеты и не принимает новые заявки по ней, пока iikoFront выключен.
            </span>
          </div>
        </div>

        <form @submit.prevent="saveScheduleSettings" class="settings-card">
          <div class="card-header">
            <div>
              <h2>Расписание и параметры выгрузки из iikoCloud</h2>
              <p class="card-desc">
                В указанные часы система будет периодически запрашивать предстоящие банкеты из iiko, добавлять новые, обновлять изменения и отмечать отменённые в iikoFront.
              </p>
            </div>
            <label class="switch-label">
              <input type="checkbox" v-model="scheduleForm.auto_sync_enabled" />
              <span>{{ scheduleForm.auto_sync_enabled ? 'Автовыгрузка вкл.' : 'Автовыгрузка выкл.' }}</span>
            </label>
          </div>

          <div class="form-grid">
            <div class="field">
              <label>Периодичность выгрузки</label>
              <select v-model.number="scheduleForm.sync_interval_hours">
                <option :value="1">Каждый 1 час</option>
                <option :value="2">Каждые 2 часа</option>
                <option :value="3">Каждые 3 часа</option>
                <option :value="4">Каждые 4 часа</option>
                <option :value="6">Каждые 6 часов</option>
                <option :value="8">Каждые 8 часов</option>
                <option :value="12">Каждые 12 часов</option>
                <option :value="24">Раз в сутки (24 часа)</option>
              </select>
            </div>

            <div class="field">
              <label>Активное окно (начало дня)</label>
              <input type="time" v-model="scheduleForm.sync_window_start" required />
            </div>

            <div class="field">
              <label>Активное окно (конец дня)</label>
              <input type="time" v-model="scheduleForm.sync_window_end" required />
            </div>

            <div class="field">
              <label>Горизонт выгрузки вперёд (дней)</label>
              <input
                type="number"
                v-model.number="scheduleForm.sync_days_ahead"
                min="1"
                max="365"
                required
              />
            </div>

            <div class="field">
              <label>Захват прошлых дней (для сверки)</label>
              <input
                type="number"
                v-model.number="scheduleForm.sync_days_back"
                min="0"
                max="30"
                required
              />
            </div>

            <div class="field">
              <label>Что импортировать из iikoFront</label>
              <select v-model="scheduleForm.import_mode">
                <option value="banquets_only">Только банкеты (с предзаказом)</option>
                <option value="reserves_only">Только резервы (без предзаказа)</option>
                <option value="all">Все (резервы и банкеты)</option>
              </select>
            </div>
          </div>

          <div class="checkbox-stack">
            <label class="check-row">
              <input type="checkbox" v-model="scheduleForm.sync_only_mapped_halls" />
              <div>
                <strong>Выгружать только привязанные залы (столы)</strong>
                <small>Если включено, резервы на другие столы iiko, не привязанные во вкладке «Залы», будут игнорироваться.</small>
              </div>
            </label>

            <label class="check-row">
              <input type="checkbox" v-model="scheduleForm.import_dishes" />
              <div>
                <strong>Импортировать состав блюд (предзаказ)</strong>
                <small>Подгружать позиции предзаказа из iiko в карточку банкета.</small>
              </div>
            </label>

            <label class="check-row">
              <input type="checkbox" v-model="scheduleForm.import_prepayments" />
              <div>
                <strong>Импортировать предоплаты</strong>
                <small>Синхронизировать сумму внесённой предоплаты.</small>
              </div>
            </label>

            <label class="check-row">
              <input type="checkbox" v-model="scheduleForm.allow_edit_imported" />
              <div>
                <strong>Разрешить редактирование заявок из iiko в Mevent</strong>
                <small>Если выключено, импортированные банкеты доступны только для просмотра, чтобы избежать расхождений с iikoFront.</small>
              </div>
            </label>
          </div>

          <div v-if="scheduleMessage" class="alert-box success">
            <i class="fas fa-check-circle"></i>
            <span>{{ scheduleMessage }}</span>
          </div>
          <div v-if="scheduleError || schedule.last_error" class="alert-box error">
            <i class="fas fa-exclamation-circle"></i>
            <span>{{ scheduleError || schedule.last_error }}</span>
          </div>

          <div class="actions-row">
            <button
              type="button"
              class="btn-accent"
              :disabled="syncingNow"
              @click="openManualSyncModal"
            >
              <i :class="syncingNow ? 'fas fa-spinner fa-spin' : 'fas fa-sync-alt'"></i>
              <span>{{ syncingNow ? 'Запуск выгрузки...' : 'Синхронизировать сейчас' }}</span>
            </button>

            <button type="submit" class="btn-primary ml-auto" :disabled="savingSchedule">
              <i :class="savingSchedule ? 'fas fa-spinner fa-spin' : 'fas fa-save'"></i>
              <span>{{ savingSchedule ? 'Сохранение...' : 'Сохранить расписание' }}</span>
            </button>
          </div>
        </form>

        <!-- Журнал запусков выгрузки -->
        <div class="settings-card">
          <div class="card-header">
            <div>
              <h2>История выгрузок из iikoCloud</h2>
              <p class="card-desc">Последние автоматические и ручные запуски синхронизации.</p>
            </div>
            <button type="button" class="btn-outline sm" :disabled="loadingRuns" @click="fetchSyncRuns">
              <i :class="loadingRuns ? 'fas fa-spinner fa-spin' : 'fas fa-redo'"></i>
              <span>Обновить</span>
            </button>
          </div>

          <div v-if="!syncRuns.length" class="empty-inline">
            История синхронизаций пока пуста. Нажмите «Синхронизировать сейчас» для первой выгрузки.
          </div>

          <div v-else class="table-wrap">
            <table class="runs-table">
              <thead>
                <tr>
                  <th>Начало</th>
                  <th>Запуск</th>
                  <th>Статус</th>
                  <th>Найдено</th>
                  <th>Создано</th>
                  <th>Обновлено</th>
                  <th>Отменено</th>
                  <th>Пропущено</th>
                  <th>Детали</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="run in syncRuns" :key="run.id">
                  <td>{{ formatDateTime(run.started_at) }}</td>
                  <td>
                    <span :class="['trigger-badge', run.trigger]">
                      {{ run.trigger === 'scheduled' ? 'По расписанию' : 'Вручную' }}
                    </span>
                  </td>
                  <td>
                    <span :class="['run-badge', run.status]">
                      {{ runStatusLabel(run.status) }}
                    </span>
                  </td>
                  <td>{{ run.found_count }}</td>
                  <td>{{ run.created_count }}</td>
                  <td>{{ run.updated_count }}</td>
                  <td>{{ run.cancelled_count }}</td>
                  <td>{{ run.ignored_count }}</td>
                  <td class="details-cell">{{ run.error_message || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>
    </div>

    <!-- ==================== TAB 3: IIKO CONNECTION (SUPERADMIN ONLY) ==================== -->
    <div v-else-if="activeTab === 'connection' && isSuperAdmin" class="tab-content">
      <div class="settings-card">
        <div class="card-header">
          <div>
            <h2>Техническое подключение iikoCloud API</h2>
            <p class="card-desc">
              Доступно только суперадминистратору. После загрузки залов и столов из iiko перейдите на вкладку «Залы и привязка iiko» для их сопоставления.
            </p>
          </div>
          <button
            type="button"
            class="btn-primary"
            :disabled="savingConnection"
            @click="saveConnectionConfig"
          >
            <i :class="savingConnection ? 'fas fa-spinner fa-spin' : 'fas fa-save'"></i>
            <span>{{ savingConnection ? 'Сохранение...' : 'Сохранить подключение' }}</span>
          </button>
        </div>

        <div v-if="connectionMessage" class="alert-box success">
          <i class="fas fa-check-circle"></i>
          <span>{{ connectionMessage }}</span>
        </div>
        <div v-if="connectionError" class="alert-box error">
          <i class="fas fa-exclamation-circle"></i>
          <span>{{ connectionError }}</span>
        </div>

        <IikoConfigSection
          :cafe-id="cafeId"
          v-model="iikoConfigForm"
          @config-saved="onConnectionUpdated"
          @sections-loaded="onSectionsLoaded"
        />
      </div>
    </div>

    <!-- ==================== MODAL: CREATE / EDIT HALL ==================== -->
    <div v-if="showHallModal" class="modal-overlay" @click.self="closeHallModal">
      <div class="modal-card">
        <div class="modal-header">
          <h3>{{ editingHall ? 'Редактировать зал' : 'Новый банкетный зал' }}</h3>
          <button type="button" class="close-btn" @click="closeHallModal">
            <i class="fas fa-times"></i>
          </button>
        </div>

        <form @submit.prevent="saveHall" class="modal-form">
          <div v-if="iikoSections.length" class="iiko-binding-panel">
            <div class="binding-panel-title">
              <i class="fas fa-link"></i>
              <span>Привязка к залу и столу в iikoFront</span>
            </div>

            <div class="field">
              <label>1. Доступный зал в iiko (секция)</label>
              <select v-model="hallForm.iiko_section_id" @change="onSelectIikoSection">
                <option value="">— Без привязки к iiko —</option>
                <option
                  v-for="sec in iikoSections"
                  :key="sec.sectionId"
                  :value="sec.sectionId"
                >
                  {{ sec.sectionName }} (столов: {{ sec.tables.length }})
                </option>
              </select>
            </div>

            <div class="field">
              <label>2. Доступный стол в iiko</label>
              <select
                v-model="hallForm.iiko_table_id"
                :disabled="!hallForm.iiko_section_id"
                @change="onSelectIikoTable"
              >
                <option value="">
                  {{ hallForm.iiko_section_id ? '— Весь зал iiko (без привязки к конкретному столу) —' : '— Сначала выберите зал в iiko —' }}
                </option>
                <option
                  v-for="tbl in tablesForSelectedSection"
                  :key="tbl.id"
                  :value="tbl.id"
                  :disabled="isTableBoundToOtherHall(tbl.id)"
                >
                  {{ tbl.label }}{{ isTableBoundToOtherHall(tbl.id) ? ` [привязан: ${findMappedHallByTableId(tbl.id)?.name}]` : '' }}
                </option>
              </select>
              <small class="field-hint">
                Выбранной связке «зал iiko + стол iiko» ниже присваивается название зала в системе Mevent.
              </small>
            </div>
          </div>

          <div class="field">
            <label>{{ iikoSections.length ? '3. Название зала в системе (Mevent) *' : 'Название зала в системе *' }}</label>
            <input
              type="text"
              v-model.trim="hallForm.name"
              placeholder="Например: Большой банкетный зал / VIP-зал"
              required
            />
          </div>

          <div class="field">
            <label>Вместимость (гостей)</label>
            <input
              type="number"
              v-model.number="hallForm.capacity"
              min="1"
              max="10000"
              placeholder="Например: 120"
            />
          </div>

          <div class="field">
            <label>Цвет зала в календарях</label>
            <div class="color-picker-row">
              <div class="color-swatches">
                <button
                  v-for="swatch in COLOR_PRESETS"
                  :key="swatch"
                  type="button"
                  :class="['swatch-btn', { selected: hallForm.color.toLowerCase() === swatch.toLowerCase() }]"
                  :style="{ backgroundColor: swatch }"
                  :title="swatch"
                  @click="hallForm.color = swatch"
                ></button>
              </div>
              <div class="custom-color-wrap">
                <input type="color" v-model="hallForm.color" class="native-color-input" />
                <code>{{ hallForm.color }}</code>
              </div>
            </div>
            <div class="color-preview-pill" :style="previewPillStyle">
              <span class="hall-dot" :style="{ backgroundColor: hallForm.color }"></span>
              <span>{{ hallForm.name || 'Предпросмотр метки зала' }}</span>
            </div>
          </div>

          <label class="switch-inline">
            <input type="checkbox" v-model="hallForm.is_active" />
            <span>Активен (отображается в фильтрах, форме брони и публичном календаре)</span>
          </label>

          <div v-if="hallModalError" class="alert-box error">
            <i class="fas fa-exclamation-circle"></i>
            <span>{{ hallModalError }}</span>
          </div>

          <div class="modal-actions">
            <button type="button" class="btn-outline" @click="closeHallModal">Отмена</button>
            <button type="submit" class="btn-primary" :disabled="savingHall">
              <i :class="savingHall ? 'fas fa-spinner fa-spin' : 'fas fa-check'"></i>
              <span>{{ savingHall ? 'Сохранение...' : editingHall ? 'Сохранить' : 'Создать зал' }}</span>
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- ==================== MODAL: DELETE HALL CONFIRM ==================== -->
    <div v-if="hallToDelete" class="modal-overlay" @click.self="hallToDelete = null">
      <div class="modal-card sm">
        <div class="modal-header">
          <h3>Удалить зал?</h3>
          <button type="button" class="close-btn" @click="hallToDelete = null">
            <i class="fas fa-times"></i>
          </button>
        </div>
        <p class="confirm-text">
          Зал «<strong>{{ hallToDelete.name }}</strong>» будет удалён. Существующие заявки останутся в системе, но потеряют привязку к этому залу.
        </p>
        <div class="modal-actions">
          <button type="button" class="btn-outline" @click="hallToDelete = null">Отмена</button>
          <button type="button" class="btn-danger" :disabled="deletingHall" @click="performDeleteHall">
            <i :class="deletingHall ? 'fas fa-spinner fa-spin' : 'fas fa-trash'"></i>
            <span>{{ deletingHall ? 'Удаление...' : 'Удалить' }}</span>
          </button>
        </div>
      </div>
    </div>
    <!-- ==================== MODAL: MANUAL IIKO SYNC ==================== -->
    <IikoManualSyncModal
      :show="showManualSyncModal"
      :cafe-id="cafeId"
      :cafe-name="cafe?.name || ''"
      :before-sync="saveScheduleBeforeManualSync"
      @close="showManualSyncModal = false"
      @synced="onManualSyncTriggered"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import axios from '../plugins/axios'
import { iikoApi } from '../modules/iiko/iikoApi'
import IikoConfigSection from '../modules/iiko/IikoConfigSection.vue'
import IikoManualSyncModal from '../modules/iiko/IikoManualSyncModal.vue'

const COLOR_PRESETS = [
  '#4f46e5', // indigo
  '#0ea5e9', // sky
  '#10b981', // emerald
  '#f59e0b', // amber
  '#ef4444', // red
  '#ec4899', // pink
  '#8b5cf6', // violet
  '#14b8a6', // teal
  '#f97316', // orange
  '#6366f1', // cornflower
]

const defaultIikoConfig = () => ({
  is_enabled: false,
  api_base_url: 'https://api-ru.iiko.services/api/1',
  api_login: '',
  app_id: '',
  client_secret: '',
  iiko_organization_id: '',
  iiko_organization_name: '',
  terminal_group_id: '',
  terminal_group_ids: [],
  restaurant_section_ids: [],
  import_mode: 'banquets_only',
  import_dishes: true,
  import_prepayments: true,
  allow_edit_imported: false,
})

const route = useRoute()
const router = useRouter()

const cafeId = computed(() => Number(route.params.id))

const loading = ref(true)
const loadError = ref('')
const activeTab = ref('halls')
const isSuperAdmin = ref(false)
const iikoModuleAvailable = ref(false)

const cafe = ref(null)
const halls = ref([])

// Hall modal state
const showHallModal = ref(false)
const editingHall = ref(null)
const savingHall = ref(false)
const hallModalError = ref('')
const hallMessage = ref('')
const hallError = ref('')
const hallToDelete = ref(null)
const deletingHall = ref(false)
const refreshingSections = ref(false)

const hallForm = ref({
  name: '',
  capacity: null,
  color: '#4f46e5',
  is_active: true,
  iiko_section_id: '',
  iiko_table_id: '',
  iiko_table_label: '',
})

// Schedule state
const schedule = ref({
  is_enabled: false,
  iiko_organization_name: '',
  restaurant_sections_cache: [],
  last_sync_at: null,
  next_sync_at: null,
  last_error: '',
})

const scheduleForm = ref({
  auto_sync_enabled: false,
  sync_interval_hours: 4,
  sync_window_start: '08:00',
  sync_window_end: '22:00',
  sync_days_ahead: 90,
  sync_days_back: 1,
  sync_only_mapped_halls: false,
  import_mode: 'banquets_only',
  import_dishes: true,
  import_prepayments: true,
  allow_edit_imported: false,
})

const savingSchedule = ref(false)
const syncingNow = ref(false)
const showManualSyncModal = ref(false)
const scheduleMessage = ref('')
const scheduleError = ref('')

// Sync runs state
const syncRuns = ref([])
const loadingRuns = ref(false)

// Superadmin iiko connection config
const iikoConfigForm = ref(defaultIikoConfig())
const savingConnection = ref(false)
const connectionMessage = ref('')
const connectionError = ref('')
const checkingTerminalStatus = ref(false)

const scheduleTerminals = computed(() => {
  const all = schedule.value.terminal_groups_cache || []
  const selectedIds = schedule.value.terminal_group_ids || []
  if (selectedIds.length) {
    const filtered = all.filter((t) => selectedIds.includes(t.id))
    if (filtered.length) return filtered
  }
  return all
})

const offlineScheduleTerminals = computed(() =>
  scheduleTerminals.value.filter((t) => t.isAlive === false)
)

const checkTerminalStatus = async () => {
  if (!cafeId.value || checkingTerminalStatus.value) return
  checkingTerminalStatus.value = true
  scheduleError.value = ''
  try {
    const data = await iikoApi.getTerminalStatus(cafeId.value)
    schedule.value = {
      ...schedule.value,
      terminal_groups_cache: data.terminal_groups || [],
      terminal_group_ids: data.selected_terminal_ids || schedule.value.terminal_group_ids || [],
    }
  } catch (err) {
    scheduleError.value = err?.response?.data?.error || 'Не удалось проверить статус касс iikoFront'
  } finally {
    checkingTerminalStatus.value = false
  }
}

// All iiko sections and their tables from restaurant_sections_cache
const iikoSections = computed(() => {
  const sections = schedule.value.restaurant_sections_cache || []
  return sections.map((sec) => {
    const secId = sec.id || ''
    const secName = sec.name || 'Без названия зала'
    const tables = (sec.tables || []).map((t) => {
      const num = t.number !== undefined && t.number !== null ? `№${t.number}` : ''
      const tName = t.name || (num ? `Стол ${num}` : 'Стол')
      const seatPart = t.seatingCapacity ? ` (${t.seatingCapacity} мест)` : ''
      return {
        id: t.id,
        sectionId: secId,
        sectionName: secName,
        rawName: tName,
        seatingCapacity: t.seatingCapacity || null,
        fullLabel: `${secName} — ${tName}${num && !tName.includes(String(t.number)) ? ` (${num})` : ''}`,
        label: `${tName}${num && !tName.includes(String(t.number)) ? ` (${num})` : ''}${seatPart}`,
      }
    })
    return {
      sectionId: secId,
      sectionName: secName,
      tables,
    }
  })
})

const iikoTableOptions = computed(() =>
  iikoSections.value.flatMap((g) => g.tables)
)

const tablesForSelectedSection = computed(() => {
  if (!hallForm.value.iiko_section_id) return []
  const sec = iikoSections.value.find((s) => s.sectionId === hallForm.value.iiko_section_id)
  return sec ? sec.tables : []
})

const findMappedHallByTableId = (tableId) => {
  if (!tableId) return null
  return halls.value.find((h) => h.iiko_table_id === tableId) || null
}

const findMappedHallBySectionId = (sectionId) => {
  if (!sectionId) return null
  return halls.value.find((h) => h.iiko_section_id === sectionId && !h.iiko_table_id) || null
}

const isTableBoundToOtherHall = (tableId) => {
  const mapped = findMappedHallByTableId(tableId)
  if (!mapped) return false
  return !editingHall.value || mapped.id !== editingHall.value.id
}

const previewPillStyle = computed(() => ({
  borderColor: hallForm.value.color || '#4f46e5',
  backgroundColor: `${hallForm.value.color || '#4f46e5'}18`,
  color: 'var(--text-primary)',
}))

const normalizeTimeForInput = (timeStr, fallback) => {
  if (!timeStr) return fallback
  return String(timeStr).slice(0, 5)
}

const applyScheduleResponse = (data) => {
  schedule.value = {
    is_enabled: Boolean(data.is_enabled),
    iiko_organization_name: data.iiko_organization_name || '',
    restaurant_sections_cache: data.restaurant_sections_cache || [],
    last_sync_at: data.last_sync_at || null,
    next_sync_at: data.next_sync_at || null,
    last_error: data.last_error || '',
  }
  scheduleForm.value = {
    auto_sync_enabled: Boolean(data.auto_sync_enabled),
    sync_interval_hours: Number(data.sync_interval_hours || 4),
    sync_window_start: normalizeTimeForInput(data.sync_window_start, '08:00'),
    sync_window_end: normalizeTimeForInput(data.sync_window_end, '22:00'),
    sync_days_ahead: Number(data.sync_days_ahead || 90),
    sync_days_back: Number(data.sync_days_back ?? 1),
    sync_only_mapped_halls: Boolean(data.sync_only_mapped_halls),
    import_mode: data.import_mode || 'banquets_only',
    import_dishes: data.import_dishes !== undefined ? Boolean(data.import_dishes) : true,
    import_prepayments: data.import_prepayments !== undefined ? Boolean(data.import_prepayments) : true,
    allow_edit_imported: Boolean(data.allow_edit_imported),
  }
}

const loadAll = async () => {
  if (!cafeId.value || Number.isNaN(cafeId.value)) {
    loadError.value = 'Некорректный идентификатор заведения'
    loading.value = false
    return
  }

  loading.value = true
  loadError.value = ''

  try {
    const { data: userData } = await axios.get('/api/user/')
    isSuperAdmin.value = Boolean(userData.is_superuser)
    const isCafeAdmin = userData.role === 'admin' && userData.cafe?.id === cafeId.value

    if (!isSuperAdmin.value && !isCafeAdmin) {
      router.replace('/bookings')
      return
    }

    const [cafeRes, hallsData, iikoEnabled] = await Promise.all([
      axios.get(`/api/cafes/${cafeId.value}/`),
      iikoApi.getHalls(cafeId.value),
      iikoApi.getModuleStatus(),
    ])

    cafe.value = cafeRes.data
    halls.value = hallsData || []
    iikoModuleAvailable.value = iikoEnabled

    if (iikoEnabled) {
      const [schedData, runsData] = await Promise.all([
        iikoApi.getSchedule(cafeId.value),
        iikoApi.getSyncRuns(cafeId.value),
      ])
      applyScheduleResponse(schedData)
      syncRuns.value = runsData || []
    }
  } catch (err) {
    loadError.value = err.response?.data?.error || 'Не удалось загрузить настройки заведения'
  } finally {
    loading.value = false
  }
}

// Hall actions
const openCreateHall = () => {
  editingHall.value = null
  hallModalError.value = ''
  const nextColor = COLOR_PRESETS[halls.value.length % COLOR_PRESETS.length]
  hallForm.value = {
    name: '',
    capacity: null,
    color: nextColor,
    is_active: true,
    iiko_section_id: '',
    iiko_table_id: '',
    iiko_table_label: '',
  }
  showHallModal.value = true
}

const openEditHall = (hall) => {
  editingHall.value = hall
  hallModalError.value = ''
  hallForm.value = {
    name: hall.name || '',
    capacity: hall.capacity || null,
    color: hall.color || '#4f46e5',
    is_active: hall.is_active !== undefined ? Boolean(hall.is_active) : true,
    iiko_section_id: hall.iiko_section_id || '',
    iiko_table_id: hall.iiko_table_id || '',
    iiko_table_label: hall.iiko_table_label || '',
  }
  showHallModal.value = true
}

const closeHallModal = () => {
  showHallModal.value = false
  editingHall.value = null
  hallModalError.value = ''
}

const openCreateHallForIikoTable = (sec, tbl) => {
  editingHall.value = null
  hallModalError.value = ''
  const nextColor = COLOR_PRESETS[halls.value.length % COLOR_PRESETS.length]
  hallForm.value = {
    name: sec.sectionName || tbl.rawName || '',
    capacity: tbl.seatingCapacity || null,
    color: nextColor,
    is_active: true,
    iiko_section_id: sec.sectionId,
    iiko_table_id: tbl.id,
    iiko_table_label: tbl.fullLabel,
  }
  showHallModal.value = true
}

const openCreateHallForIikoSection = (sec) => {
  editingHall.value = null
  hallModalError.value = ''
  const nextColor = COLOR_PRESETS[halls.value.length % COLOR_PRESETS.length]
  hallForm.value = {
    name: sec.sectionName || '',
    capacity: null,
    color: nextColor,
    is_active: true,
    iiko_section_id: sec.sectionId,
    iiko_table_id: '',
    iiko_table_label: sec.sectionName || '',
  }
  showHallModal.value = true
}

const onSelectIikoSection = () => {
  const secId = hallForm.value.iiko_section_id
  if (!secId) {
    hallForm.value.iiko_table_id = ''
    hallForm.value.iiko_table_label = ''
    return
  }
  const sec = iikoSections.value.find((s) => s.sectionId === secId)
  if (!sec) return

  // Если в секции ровно один свободный стол — автоматически выбираем его (сценарий 1 стол = 1 зал)
  const freeTables = sec.tables.filter((t) => !isTableBoundToOtherHall(t.id))
  if (sec.tables.length === 1 && freeTables.length === 1) {
    const tbl = freeTables[0]
    hallForm.value.iiko_table_id = tbl.id
    hallForm.value.iiko_table_label = tbl.fullLabel
    if (!hallForm.value.capacity && tbl.seatingCapacity) {
      hallForm.value.capacity = tbl.seatingCapacity
    }
  } else {
    // Сбрасываем стол, если он не принадлежит выбранной секции
    const stillValid = sec.tables.some((t) => t.id === hallForm.value.iiko_table_id)
    if (!stillValid) {
      hallForm.value.iiko_table_id = ''
      hallForm.value.iiko_table_label = sec.sectionName
    }
  }
  if (!hallForm.value.name) {
    hallForm.value.name = sec.sectionName
  }
}

const onSelectIikoTable = () => {
  const tableId = hallForm.value.iiko_table_id
  const sec = iikoSections.value.find((s) => s.sectionId === hallForm.value.iiko_section_id)
  if (!tableId) {
    hallForm.value.iiko_table_label = sec ? sec.sectionName : ''
    return
  }
  const found = iikoTableOptions.value.find((t) => t.id === tableId)
  if (found) {
    hallForm.value.iiko_section_id = found.sectionId
    hallForm.value.iiko_table_label = found.fullLabel
    if (!hallForm.value.name) {
      hallForm.value.name = found.sectionName || found.rawName
    }
    if (!hallForm.value.capacity && found.seatingCapacity) {
      hallForm.value.capacity = found.seatingCapacity
    }
  }
}

const handleRefreshSections = async () => {
  refreshingSections.value = true
  hallMessage.value = ''
  hallError.value = ''
  try {
    const res = await iikoApi.refreshSections(cafeId.value)
    schedule.value.restaurant_sections_cache = res.restaurant_sections || []
    hallMessage.value = res.message || `Загружено залов iiko: ${schedule.value.restaurant_sections_cache.length}.`
  } catch (err) {
    hallError.value = err.response?.data?.error || 'Не удалось загрузить залы и столы из iikoCloud'
  } finally {
    refreshingSections.value = false
  }
}

const onSectionsLoaded = (sections) => {
  schedule.value.restaurant_sections_cache = sections || []
}

const saveHall = async () => {
  savingHall.value = true
  hallModalError.value = ''
  hallMessage.value = ''
  hallError.value = ''

  const payload = {
    name: hallForm.value.name,
    capacity: hallForm.value.capacity ? Number(hallForm.value.capacity) : null,
    color: hallForm.value.color || '#4f46e5',
    is_active: Boolean(hallForm.value.is_active),
    iiko_section_id: hallForm.value.iiko_section_id || '',
    iiko_table_id: hallForm.value.iiko_table_id || '',
    iiko_table_label: hallForm.value.iiko_table_label || '',
  }

  try {
    if (editingHall.value) {
      await iikoApi.updateHall(cafeId.value, editingHall.value.id, payload)
      hallMessage.value = `Зал «${payload.name}» обновлён.`
    } else {
      await iikoApi.createHall(cafeId.value, payload)
      hallMessage.value = `Зал «${payload.name}» успешно добавлен.`
    }
    halls.value = await iikoApi.getHalls(cafeId.value)
    closeHallModal()
  } catch (err) {
    const data = err.response?.data
    if (typeof data === 'object' && data !== null) {
      const firstErr = Object.values(data).flat()[0]
      hallModalError.value = firstErr || data.error || 'Не удалось сохранить зал'
    } else {
      hallModalError.value = 'Не удалось сохранить зал'
    }
  } finally {
    savingHall.value = false
  }
}

const confirmDeleteHall = (hall) => {
  hallToDelete.value = hall
}

const performDeleteHall = async () => {
  if (!hallToDelete.value) return
  deletingHall.value = true
  hallMessage.value = ''
  hallError.value = ''
  try {
    const name = hallToDelete.value.name
    await iikoApi.deleteHall(cafeId.value, hallToDelete.value.id)
    halls.value = await iikoApi.getHalls(cafeId.value)
    hallMessage.value = `Зал «${name}» удалён.`
    hallToDelete.value = null
  } catch (err) {
    hallError.value = err.response?.data?.error || 'Не удалось удалить зал'
  } finally {
    deletingHall.value = false
  }
}

// Schedule actions
const saveScheduleSettings = async () => {
  savingSchedule.value = true
  scheduleMessage.value = ''
  scheduleError.value = ''
  try {
    const data = await iikoApi.saveSchedule(cafeId.value, scheduleForm.value)
    applyScheduleResponse(data)
    scheduleMessage.value = 'Настройки расписания и выгрузки сохранены.'
  } catch (err) {
    const data = err.response?.data
    scheduleError.value =
      data?.error ||
      (typeof data === 'object' && data ? Object.values(data).flat()[0] : null) ||
      'Не удалось сохранить расписание'
  } finally {
    savingSchedule.value = false
  }
}

const fetchSyncRuns = async () => {
  loadingRuns.value = true
  try {
    const [schedData, runsData] = await Promise.all([
      iikoApi.getSchedule(cafeId.value),
      iikoApi.getSyncRuns(cafeId.value),
    ])
    applyScheduleResponse(schedData)
    syncRuns.value = runsData || []
  } catch {
    // ignore refresh error
  } finally {
    loadingRuns.value = false
  }
}

const openManualSyncModal = () => {
  scheduleMessage.value = ''
  scheduleError.value = ''
  showManualSyncModal.value = true
}

const saveScheduleBeforeManualSync = async () => {
  const updatedSched = await iikoApi.saveSchedule(cafeId.value, scheduleForm.value)
  applyScheduleResponse(updatedSched)
}

const onManualSyncTriggered = (res) => {
  scheduleMessage.value =
    res?.message || 'Синхронизация запущена в фоне. Обновите историю через несколько секунд.'
  setTimeout(() => {
    fetchSyncRuns()
  }, 3500)
}

// Superadmin connection tab
const saveConnectionConfig = async () => {
  savingConnection.value = true
  connectionMessage.value = ''
  connectionError.value = ''
  try {
    await iikoApi.saveConfig(cafeId.value, iikoConfigForm.value)
    connectionMessage.value = 'Параметры подключения iikoCloud сохранены.'
    await onConnectionUpdated()
  } catch (err) {
    connectionError.value = err.response?.data?.error || 'Не удалось сохранить подключение iikoCloud'
  } finally {
    savingConnection.value = false
  }
}

const onConnectionUpdated = async () => {
  try {
    const schedData = await iikoApi.getSchedule(cafeId.value)
    applyScheduleResponse(schedData)
  } catch {
    // ignore
  }
}

const runStatusLabel = (status) => {
  const map = {
    success: 'Успешно',
    failed: 'Ошибка',
    running: 'Выполняется',
  }
  return map[status] || status
}

const formatDateTime = (dt) => {
  if (!dt) return ''
  return new Date(dt).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

watch(
  () => route.params.id,
  () => {
    loadAll()
  }
)

onMounted(() => {
  loadAll()
})
</script>

<style scoped>
.org-settings-page {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
  flex-wrap: wrap;
}

.header-left {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.85rem;
  font-weight: 500;
  color: var(--accent-text);
  text-decoration: none;
  margin-bottom: 0.15rem;
}

.back-link:hover {
  text-decoration: underline;
}

.page-heading {
  margin: 0;
  font-size: 1.55rem;
  font-weight: 700;
  color: var(--text-primary);
}

.cafe-name-accent {
  color: var(--accent-text);
}

.page-subtitle {
  margin: 0;
  font-size: 0.9rem;
  color: var(--text-secondary);
  max-width: 720px;
}

.header-badges {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.header-action-pill,
.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.45rem 0.85rem;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 600;
  text-decoration: none;
}

.header-action-pill {
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  transition: all 0.15s ease;
}

.header-action-pill:hover {
  border-color: var(--accent);
  color: var(--accent-text);
}

.status-pill.active {
  background: var(--success-soft, #dcfce7);
  color: var(--success-text, #166534);
}

.status-pill.muted {
  background: var(--bg-surface-2);
  color: var(--text-muted);
  border: 1px solid var(--border-color);
}

/* Tabs */
.settings-tabs {
  display: flex;
  gap: 0.5rem;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 0.5rem;
  flex-wrap: wrap;
}

.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.6rem 1rem;
  border-radius: var(--radius-sm);
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.16s ease;
}

.tab-btn:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.tab-btn.active {
  background: var(--accent-soft);
  color: var(--accent-text);
  border-color: var(--accent);
}

.tab-count {
  font-size: 0.75rem;
  padding: 0.1rem 0.45rem;
  border-radius: 999px;
  background: var(--bg-surface-2);
  color: var(--text-secondary);
}

.tab-btn.active .tab-count {
  background: var(--accent);
  color: #ffffff;
}

.tab-content {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.state-card,
.settings-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1.35rem;
  box-shadow: var(--shadow-sm);
}

.state-card {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  color: var(--text-secondary);
  padding: 2.5rem;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
  margin-bottom: 1.25rem;
  flex-wrap: wrap;
}

.card-header h2 {
  margin: 0 0 0.25rem 0;
  font-size: 1.15rem;
  color: var(--text-primary);
}

.card-desc {
  margin: 0;
  font-size: 0.86rem;
  color: var(--text-secondary);
  max-width: 720px;
}

/* Alerts & hints */
.alert-box {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.75rem 1rem;
  border-radius: var(--radius-sm);
  font-size: 0.88rem;
  margin-bottom: 1rem;
}

.alert-box.success {
  background: var(--success-soft, #dcfce7);
  color: var(--success-text, #166534);
}

.alert-box.error {
  background: var(--danger-soft, #fee2e2);
  color: var(--danger-text, #991b1b);
}

.hint-banner {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  padding: 0.85rem 1rem;
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  font-size: 0.86rem;
  margin-bottom: 1rem;
}

.hint-banner i {
  color: var(--accent-text);
  margin-top: 0.15rem;
}

/* Halls grid */
.empty-halls {
  text-align: center;
  padding: 2.75rem 1rem;
  color: var(--text-muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
}

.empty-halls i {
  font-size: 2.2rem;
  opacity: 0.5;
}

.empty-halls p {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: var(--text-primary);
}

.halls-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: 1rem;
}

.hall-card {
  position: relative;
  display: flex;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  overflow: hidden;
  transition: border-color 0.15s ease, transform 0.15s ease;
}

.hall-card:hover {
  border-color: var(--hall-color, var(--accent));
}

.hall-card.inactive {
  opacity: 0.65;
}

.hall-color-strip {
  width: 6px;
  flex-shrink: 0;
  background: var(--hall-color, #4f46e5);
}

.hall-card-body {
  flex: 1;
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  min-width: 0;
}

.hall-card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.5rem;
}

.hall-title-wrap {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  min-width: 0;
}

.hall-title-wrap h3 {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: var(--text-primary);
  word-break: break-word;
}

.hall-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  flex-shrink: 0;
  display: inline-block;
}

.mini-badge {
  font-size: 0.72rem;
  font-weight: 600;
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
  white-space: nowrap;
}

.mini-badge.active {
  background: var(--success-soft, #dcfce7);
  color: var(--success-text, #166534);
}

.mini-badge.muted {
  background: var(--bg-surface);
  color: var(--text-muted);
  border: 1px solid var(--border-color);
}

.hall-meta-list {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  font-size: 0.84rem;
  color: var(--text-secondary);
}

.hall-meta-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.hall-meta-item i {
  width: 16px;
  text-align: center;
  color: var(--text-muted);
}

.iiko-link-item {
  word-break: break-word;
}

.muted-text {
  color: var(--text-muted);
}

.hall-card-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
  margin-top: auto;
  padding-top: 0.5rem;
  border-top: 1px solid var(--border-color);
}

/* Schedule summary tiles */
.status-summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1rem;
}

.summary-tile {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1rem 1.15rem;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.tile-label {
  font-size: 0.78rem;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.04em;
  font-weight: 600;
}

.summary-tile strong {
  font-size: 1.05rem;
  color: var(--text-primary);
}

.text-success {
  color: var(--success-text, #16a34a) !important;
}

.text-muted {
  color: var(--text-muted) !important;
}

.tile-sub {
  font-size: 0.8rem;
  color: var(--text-secondary);
}

.disabled-iiko-box {
  text-align: center;
  padding: 2.5rem 1rem;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.75rem;
}

.disabled-iiko-box i {
  font-size: 2.2rem;
  color: var(--text-muted);
}

.disabled-iiko-box h3 {
  margin: 0;
  color: var(--text-primary);
}

.disabled-iiko-box p {
  margin: 0;
  max-width: 520px;
  color: var(--text-secondary);
  font-size: 0.9rem;
}

/* Form styles */
.form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1rem;
  margin-bottom: 1.25rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.field label {
  font-size: 0.86rem;
  font-weight: 600;
  color: var(--text-primary);
}

.field input,
.field select {
  padding: 0.65rem 0.75rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-input, var(--bg-surface-2));
  color: var(--text-primary);
  font-size: 0.92rem;
}

.field input:focus,
.field select:focus {
  outline: none;
  border-color: var(--accent);
}

.field-hint {
  font-size: 0.8rem;
  color: var(--text-muted);
}

.switch-label,
.switch-inline {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  cursor: pointer;
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--text-primary);
}

.switch-inline {
  font-weight: 500;
  font-size: 0.88rem;
}

.switch-label input,
.switch-inline input {
  width: 1.15rem;
  height: 1.15rem;
  accent-color: var(--accent);
}

.checkbox-stack {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1rem;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  margin-bottom: 1.25rem;
}

.check-row {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  cursor: pointer;
}

.check-row input {
  margin-top: 0.2rem;
  width: 1.05rem;
  height: 1.05rem;
  accent-color: var(--accent);
  flex-shrink: 0;
}

.check-row strong {
  display: block;
  font-size: 0.9rem;
  color: var(--text-primary);
}

.check-row small {
  display: block;
  font-size: 0.8rem;
  color: var(--text-secondary);
}

.actions-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.ml-auto {
  margin-left: auto;
}

/* Buttons */
.btn-primary,
.btn-accent,
.btn-outline,
.btn-danger,
.btn-danger-outline {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  padding: 0.62rem 1.05rem;
  border-radius: var(--radius-sm);
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
  border: 1px solid transparent;
}

.btn-primary {
  background: var(--accent);
  color: #ffffff;
}

.btn-primary:hover:not(:disabled) {
  filter: brightness(1.08);
}

.btn-accent {
  background: #16a34a;
  color: #ffffff;
}

.btn-accent:hover:not(:disabled) {
  filter: brightness(1.08);
}

.btn-outline {
  background: transparent;
  border-color: var(--border-color);
  color: var(--text-primary);
}

.btn-outline:hover:not(:disabled) {
  background: var(--bg-hover);
  border-color: var(--accent);
}

.btn-danger {
  background: #dc2626;
  color: #ffffff;
}

.btn-danger-outline {
  background: transparent;
  border-color: var(--border-color);
  color: var(--danger-text, #dc2626);
}

.btn-danger-outline:hover:not(:disabled) {
  background: var(--danger-soft, #fee2e2);
  border-color: #dc2626;
}

.sm {
  padding: 0.42rem 0.72rem;
  font-size: 0.82rem;
}

button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* History table */
.empty-inline {
  padding: 1.5rem;
  text-align: center;
  color: var(--text-muted);
  font-size: 0.9rem;
}

.table-wrap {
  overflow-x: auto;
}

.runs-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.84rem;
}

.runs-table th,
.runs-table td {
  padding: 0.65rem 0.75rem;
  text-align: left;
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
  white-space: nowrap;
}

.runs-table th {
  font-size: 0.76rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  background: var(--bg-surface-2);
}

.details-cell {
  white-space: normal !important;
  max-width: 240px;
  color: var(--text-secondary);
}

.trigger-badge,
.run-badge {
  display: inline-block;
  padding: 0.16rem 0.55rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
}

.trigger-badge.scheduled {
  background: var(--accent-soft);
  color: var(--accent-text);
}

.trigger-badge.manual {
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
}

.run-badge.success {
  background: var(--success-soft, #dcfce7);
  color: var(--success-text, #166534);
}

.run-badge.failed {
  background: var(--danger-soft, #fee2e2);
  color: var(--danger-text, #991b1b);
}

.run-badge.running {
  background: #fef9c3;
  color: #854d0e;
}

/* Modal */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: var(--bg-overlay, rgba(15, 23, 42, 0.55));
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  z-index: 1200;
}

.modal-card {
  width: 100%;
  max-width: 520px;
  max-height: 92vh;
  overflow-y: auto;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1.4rem;
  box-shadow: var(--shadow-lg);
}

.modal-card.sm {
  max-width: 420px;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1.15rem;
}

.modal-header h3 {
  margin: 0;
  font-size: 1.15rem;
  color: var(--text-primary);
}

.close-btn {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  cursor: pointer;
}

.modal-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.color-picker-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.color-swatches {
  display: flex;
  gap: 0.45rem;
  flex-wrap: wrap;
}

.swatch-btn {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 2px solid transparent;
  cursor: pointer;
  transition: transform 0.14s ease, box-shadow 0.14s ease;
}

.swatch-btn:hover {
  transform: scale(1.12);
}

.swatch-btn.selected {
  border-color: var(--text-primary);
  box-shadow: 0 0 0 2px var(--bg-surface);
  transform: scale(1.12);
}

.custom-color-wrap {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.25rem 0.5rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
}

.native-color-input {
  width: 28px;
  height: 24px;
  padding: 0 !important;
  border: none !important;
  background: transparent !important;
  cursor: pointer;
}

.color-preview-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  align-self: flex-start;
  padding: 0.32rem 0.75rem;
  border-radius: 999px;
  border: 1.5px solid;
  font-size: 0.84rem;
  font-weight: 600;
  margin-top: 0.25rem;
}

.confirm-text {
  color: var(--text-secondary);
  font-size: 0.92rem;
  margin: 0 0 1.25rem 0;
  line-height: 1.5;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.65rem;
  margin-top: 0.5rem;
}

.header-btn-group {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.iiko-binding-panel {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
  padding: 0.95rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
}

.binding-panel-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.88rem;
  font-weight: 700;
  color: var(--accent-text);
}

.iiko-sections-catalog {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.iiko-sec-block {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  overflow: hidden;
}

.iiko-sec-title {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.65rem 0.9rem;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
  font-size: 0.92rem;
}

.iiko-sec-title i {
  color: var(--accent-text);
}

.sec-table-count {
  margin-left: auto;
  font-size: 0.78rem;
  color: var(--text-muted);
}

.sm-pad {
  padding: 0.75rem 0.9rem;
  font-size: 0.84rem;
}

.iiko-tables-chips {
  display: flex;
  flex-direction: column;
}

.iiko-table-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.6rem 0.9rem;
  border-bottom: 1px solid var(--border-color);
  flex-wrap: wrap;
}

.terminal-status-strip {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
  padding: 0.95rem 1.15rem;
  border-radius: var(--radius-md);
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  margin-bottom: 1rem;
}

.terminal-status-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.terminal-status-title {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.88rem;
  font-weight: 700;
  color: var(--text-primary);
}

.terminal-status-title i {
  color: var(--accent);
}

.terminal-pills-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.terminal-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.32rem 0.72rem;
  border-radius: 999px;
  font-size: 0.8rem;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-primary);
}

.terminal-pill .tg-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
}

.terminal-pill.online {
  border-color: rgba(16, 185, 129, 0.32);
  background: var(--success-soft, rgba(16, 185, 129, 0.12));
  color: var(--success, #059669);
}

.terminal-pill.offline {
  border-color: rgba(239, 68, 68, 0.32);
  background: var(--danger-soft, rgba(239, 68, 68, 0.12));
  color: var(--danger, #dc2626);
}

.terminal-offline-note {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  padding: 0.65rem 0.85rem;
  border-radius: var(--radius-sm);
  background: var(--danger-soft, rgba(239, 68, 68, 0.1));
  border: 1px solid rgba(239, 68, 68, 0.28);
  color: var(--danger, #dc2626);
  font-size: 0.82rem;
  line-height: 1.4;
}

.iiko-table-row:last-child {
  border-bottom: none;
}

.iiko-table-row.mapped {
  background: var(--bg-surface);
}

.iiko-table-info {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  flex-wrap: wrap;
  font-size: 0.88rem;
  color: var(--text-primary);
}

.tbl-name {
  font-weight: 500;
}

.mapped-hall-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.16rem 0.6rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  background: var(--accent-soft);
  color: var(--text-primary);
}

.sm-dot {
  width: 9px;
  height: 9px;
}
</style>
