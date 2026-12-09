<template>
  <div class="space-y-6">
    <!-- Header with Period Selection -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white p-5 rounded-2xl border border-gray-200 shadow-xs">
      <div>
        <h1 class="text-xl sm:text-2xl font-black text-gray-900 flex items-center gap-2">
          <BuildingLibraryIcon class="h-7 w-7 text-purple-700" />
          <span>Painel Institucional DIVGP · Gestão de Escalas</span>
        </h1>
        <p class="text-xs sm:text-sm text-gray-500 mt-1">
          Acompanhamento e homologação em tempo real de todas as escalas e status de entrega por setor e unidade hospitalar pela Divisão de Gestão de Pessoas (DIVGP).
        </p>
      </div>

      <!-- Month / Year Selector -->
      <div class="flex items-center gap-2 bg-gray-50 p-1.5 rounded-xl border border-gray-200 shrink-0">
        <select v-model="selectedMes" @change="fetchAllData" class="form-control text-xs font-bold py-1.5 w-auto">
          <option v-for="(nome, idx) in mesesNomes" :key="idx" :value="idx + 1">
            {{ nome }}
          </option>
        </select>
        <select v-model="selectedAno" @change="fetchAllData" class="form-control text-xs font-bold py-1.5 w-auto">
          <option v-for="ano in anosDisponiveis" :key="ano" :value="ano">
            {{ ano }}
          </option>
        </select>
        <button 
          @click="fetchAllData" 
          class="p-1.5 bg-paper-primary hover:bg-paper-primary-hover text-white rounded-lg transition-colors cursor-pointer"
          title="Recarregar Dados"
        >
          <ArrowPathIcon class="h-4 w-4" :class="{ 'animate-spin': loading || loadingEscalas }" />
        </button>
      </div>
    </div>

    <!-- Navigation Tabs -->
    <div class="flex items-center gap-2 border-b border-gray-200">
      <button 
        @click="activeTab = 'todas_escalas'" 
        class="flex items-center gap-2 px-5 py-3 font-bold text-sm border-b-2 transition-all cursor-pointer"
        :class="activeTab === 'todas_escalas' ? 'border-purple-600 text-purple-700 bg-purple-50/50 rounded-t-lg' : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'"
      >
        <ListBulletIcon class="h-4 w-4" />
        <span>Todas as Escalas & Status</span>
        <span class="px-2 py-0.5 rounded-full text-xs font-black bg-purple-100 text-purple-800">
          {{ todasEscalasLista.length }}
        </span>
      </button>

      <button 
        @click="activeTab = 'unidades'" 
        class="flex items-center gap-2 px-5 py-3 font-bold text-sm border-b-2 transition-all cursor-pointer"
        :class="activeTab === 'unidades' ? 'border-purple-600 text-purple-700 bg-purple-50/50 rounded-t-lg' : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'"
      >
        <BuildingOfficeIcon class="h-4 w-4" />
        <span>Resumo por UORG / Unidades</span>
        <span class="px-2 py-0.5 rounded-full text-xs font-black bg-gray-100 text-gray-700">
          {{ sumario.total_unidades }}
        </span>
      </button>

      <button 
        @click="openTabHistoricoEscalas" 
        class="flex items-center gap-2 px-5 py-3 font-bold text-sm border-b-2 transition-all cursor-pointer"
        :class="activeTab === 'historico_escalas' ? 'border-purple-600 text-purple-700 bg-purple-50/50 rounded-t-lg' : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'"
      >
        <ClockIcon class="h-4 w-4" />
        <span>Histórico de Escalas Publicadas</span>
        <span class="px-2 py-0.5 rounded-full text-xs font-black bg-emerald-100 text-emerald-800">
          {{ historicoEscalasLista.length }}
        </span>
      </button>
    </div>

    <!-- TAB 1: TODAS AS ESCALAS & STATUS (VISÃO NOMINAL INSTITUCIONAL) -->
    <div v-if="activeTab === 'todas_escalas'" class="space-y-6 animate-fade-in">
      <!-- KPI Status Mini Cards (8 Etapas do Fluxo + Total/Sem Escala — clicáveis para filtrar) -->
      <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        <!-- Total -->
        <button type="button" @click="filterEscalaStatus = 'TODOS'" class="text-left bg-white p-3.5 rounded-xl border shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'TODOS' ? 'border-purple-500 ring-2 ring-purple-200' : 'border-gray-200'">
          <p class="text-[10px] font-bold uppercase text-gray-400">Total Colaboradores</p>
          <p class="text-xl font-black text-gray-900 mt-0.5">{{ countStatusTotal }}</p>
        </button>

        <!-- Em elaboração -->
        <button type="button" @click="filterEscalaStatus = 'Rascunho'" class="text-left bg-white p-3.5 rounded-xl border bg-gray-50/50 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'Rascunho' ? 'border-gray-500 ring-2 ring-gray-200' : 'border-gray-200'" title="Escala sendo preenchida pelo supervisor">
          <p class="text-[10px] font-bold uppercase text-gray-500">⚪ Em elaboração</p>
          <p class="text-xl font-black text-gray-700 mt-0.5">{{ countStatusRascunho }}</p>
        </button>

        <!-- Aguardando revisão -->
        <button type="button" @click="filterEscalaStatus = 'Enviada_Superior'" class="text-left bg-white p-3.5 rounded-xl border bg-blue-50/30 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'Enviada_Superior' ? 'border-blue-500 ring-2 ring-blue-200' : 'border-blue-200'" title="Enviada à chefia da unidade">
          <p class="text-[10px] font-bold uppercase text-blue-700">🔵 Aguardando revisão</p>
          <p class="text-xl font-black text-blue-800 mt-0.5">{{ countStatusEnviadas }}</p>
        </button>

        <!-- Em revisão -->
        <button type="button" @click="filterEscalaStatus = 'Em_Revisao'" class="text-left bg-white p-3.5 rounded-xl border bg-purple-50/30 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'Em_Revisao' ? 'border-purple-500 ring-2 ring-purple-200' : 'border-purple-200'" title="Chefia da unidade está revisando">
          <p class="text-[10px] font-bold uppercase text-purple-700">🟣 Em revisão</p>
          <p class="text-xl font-black text-purple-800 mt-0.5">{{ countStatusEmRevisao }}</p>
        </button>

        <!-- Aguardando DIVGP -->
        <button type="button" @click="filterEscalaStatus = 'Aguardando_DIVGP'" class="text-left bg-white p-3.5 rounded-xl border bg-indigo-50/30 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'Aguardando_DIVGP' ? 'border-indigo-500 ring-2 ring-indigo-200' : 'border-indigo-200'" title="Lote encaminhado à DIVGP">
          <p class="text-[10px] font-bold uppercase text-indigo-700">🔷 Aguardando DIVGP</p>
          <p class="text-xl font-black text-indigo-800 mt-0.5">{{ countStatusAguardandoDivgp }}</p>
        </button>

        <!-- Em análise DIVGP -->
        <button type="button" @click="filterEscalaStatus = 'Em_Analise_DIVGP'" class="text-left bg-white p-3.5 rounded-xl border bg-cyan-50/30 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'Em_Analise_DIVGP' ? 'border-cyan-500 ring-2 ring-cyan-200' : 'border-cyan-200'" title="DIVGP está analisando">
          <p class="text-[10px] font-bold uppercase text-cyan-800">💠 Em análise DIVGP</p>
          <p class="text-xl font-black text-cyan-900 mt-0.5">{{ countStatusEmAnaliseDivgp }}</p>
        </button>

        <!-- Devolvida para correção -->
        <button type="button" @click="filterEscalaStatus = 'Devolvida'" class="text-left bg-white p-3.5 rounded-xl border bg-rose-50/30 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'Devolvida' ? 'border-rose-500 ring-2 ring-rose-200' : 'border-rose-200'" title="Necessita ajuste">
          <p class="text-[10px] font-bold uppercase text-rose-700">🟠 Devolvida p/ correção</p>
          <p class="text-xl font-black text-rose-800 mt-0.5">{{ countStatusDevolvidas }}</p>
        </button>

        <!-- Aprovada -->
        <button type="button" @click="filterEscalaStatus = 'Aprovada'" class="text-left bg-white p-3.5 rounded-xl border bg-amber-50/30 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'Aprovada' ? 'border-amber-500 ring-2 ring-amber-200' : 'border-amber-200'" title="Aprovada para publicação">
          <p class="text-[10px] font-bold uppercase text-amber-700">🟡 Aprovada</p>
          <p class="text-xl font-black text-amber-800 mt-0.5">{{ countStatusAprovadas }}</p>
        </button>

        <!-- Publicada -->
        <button type="button" @click="filterEscalaStatus = 'Publicada'" class="text-left bg-white p-3.5 rounded-xl border bg-emerald-50/30 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'Publicada' ? 'border-emerald-500 ring-2 ring-emerald-200' : 'border-emerald-200'" title="Escala disponibilizada para consulta (definitiva)">
          <p class="text-[10px] font-bold uppercase text-emerald-700">🟢 Publicada</p>
          <p class="text-xl font-black text-emerald-800 mt-0.5">{{ countStatusPublicadas }}</p>
        </button>

        <!-- Sem Escala -->
        <button type="button" @click="filterEscalaStatus = 'SEM_ESCALA'" class="text-left bg-white p-3.5 rounded-xl border bg-red-50/30 shadow-xs cursor-pointer transition-all hover:shadow-sm" :class="filterEscalaStatus === 'SEM_ESCALA' ? 'border-red-500 ring-2 ring-red-200' : 'border-red-200'">
          <p class="text-[10px] font-bold uppercase text-red-700">🔴 Sem Escala</p>
          <p class="text-xl font-black text-red-800 mt-0.5">{{ countStatusSemEscala }}</p>
        </button>
      </div>

      <!-- Filters Section (mesmos campos de pesquisa da tela de Escala) -->
      <Card>
        <div class="flex flex-wrap gap-4 items-end">
          <!-- Órgão / Unidade + Hierarquia (Subordinadas) -->
          <div class="space-y-1 w-full sm:w-80">
            <div class="flex items-center justify-between">
              <label class="block text-xs font-semibold text-paper-text uppercase">
                Órgão / Unidade
              </label>
              <label
                v-if="filterEscalaUorg !== 'TODOS'"
                class="inline-flex items-center gap-1 text-[11px] font-semibold text-paper-primary cursor-pointer hover:underline select-none"
              >
                <input
                  type="checkbox"
                  v-model="incluirSubordinadas"
                  @change="onFilterUorgChange"
                  class="rounded text-paper-primary focus:ring-paper-primary h-3.5 w-3.5 border-gray-300 cursor-pointer"
                />
                <span>Hierarquia (Subordinadas)</span>
              </label>
            </div>
            <select
              v-model="filterEscalaUorg"
              @change="onFilterUorgChange"
              class="form-control text-sm w-full font-medium"
            >
              <option value="TODOS">Todas as Unidades Autorizadas</option>
              <option v-for="u in unidadesFormatadasHierarquia" :key="u.id" :value="u.id">
                {{ u.display_nome }}
              </option>
            </select>
          </div>

          <!-- Categoria / Cargo -->
          <div class="space-y-1 w-full sm:w-48">
            <label class="block text-xs font-semibold text-paper-text uppercase">Categoria</label>
            <select
              v-model="filterEscalaCargo"
              @change="selectedGradeIds = []"
              class="form-control text-sm w-full font-medium"
            >
              <option value="TODOS">Todas as Categorias</option>
              <option v-for="c in sortedCargosDisponiveis" :key="c.id" :value="c.id">
                {{ c.nome }}
              </option>
            </select>
          </div>

          <!-- Posto de Serviço -->
          <div class="space-y-1 w-full sm:w-48 notranslate" translate="no">
            <label class="block text-xs font-semibold text-paper-text uppercase notranslate" translate="no">
              Posto de Serviço
            </label>
            <select
              v-model="filterEscalaPosto"
              @change="selectedGradeIds = []"
              class="form-control text-sm w-full font-medium notranslate"
              translate="no"
            >
              <option value="TODOS">Todos os Postos</option>
              <option v-for="p in postosFiltradosSelect" :key="p.id" :value="p.id">
                {{ p.nome }}
              </option>
            </select>
          </div>

          <!-- Status da Escala -->
          <div class="space-y-1 w-full sm:w-64">
            <label class="block text-xs font-semibold text-paper-text uppercase">Status da Escala</label>
            <select
              v-model="filterEscalaStatus"
              @change="selectedGradeIds = []"
              class="form-control text-sm w-full font-medium"
            >
              <option value="PARA_APROVACAO_DIVGP">📋 Para Aprovação DIVGP (Aguardando / Em análise / Aprovada)</option>
              <option value="TODOS">Todos os Status</option>
              <option value="Rascunho">⚪ Em elaboração — Escala sendo preenchida pelo supervisor</option>
              <option value="Enviada_Superior">🔵 Aguardando revisão — Enviada à chefia da unidade</option>
              <option value="Em_Revisao">🟣 Em revisão — Chefia da unidade está revisando</option>
              <option value="Aguardando_DIVGP">🔷 Aguardando DIVGP — Lote encaminhado à DIVGP</option>
              <option value="Em_Analise_DIVGP">💠 Em análise DIVGP — DIVGP está analisando</option>
              <option value="Devolvida">🟠 Devolvida para correção — Necessita ajuste</option>
              <option value="Aprovada">🟡 Aprovada — Aprovada para publicação</option>
              <option value="Publicada">🟢 Publicada — Escala disponibilizada para consulta</option>
              <option value="SEM_ESCALA">🔴 Sem Escala Cadastrada</option>
            </select>
          </div>

          <!-- Buscar Colaborador -->
          <div class="space-y-1 flex-1 min-w-[200px]">
            <label class="block text-xs font-semibold text-paper-text uppercase">Buscar Colaborador</label>
            <div class="relative">
              <input
                v-model="searchEscalaTerm"
                type="text"
                placeholder="Nome ou SIAPE/Matrícula..."
                class="form-control text-sm w-full pr-8"
              />
              <span
                v-if="searchEscalaTerm"
                @click="searchEscalaTerm = ''"
                class="absolute right-2.5 top-2.5 text-gray-400 hover:text-gray-600 cursor-pointer text-xs"
              >
                ✕
              </span>
            </div>
          </div>

          <!-- Limpar Filtros -->
          <button
            type="button"
            @click="clearEscalaFilters"
            class="bg-white border border-gray-300 text-paper-text px-4 py-2 rounded-lg text-sm hover:bg-gray-50 transition-colors shadow-xs cursor-pointer"
          >
            Limpar Filtros
          </button>
        </div>

        <!-- Barra de Ação em Lote DIVGP (para escalas em avaliação da DIVGP) -->
        <div
          v-if="elegiveisDivgpFiltradas.length > 0"
          class="mt-4 p-3 rounded-xl border border-indigo-200 bg-indigo-50/70 flex flex-wrap items-center justify-between gap-3 text-xs"
        >
          <div class="flex items-center gap-2.5">
            <span class="px-2.5 py-1 rounded-lg bg-indigo-600 text-white font-bold">
              📋 {{ elegiveisDivgpFiltradas.length }} escala(s) para aprovação DIVGP
            </span>
            <span class="text-indigo-900 font-semibold">
              {{ selectedGradeIds.length }} selecionada(s)
            </span>
            <button
              type="button"
              @click="toggleSelecionarTodasDivgp"
              class="text-indigo-700 hover:text-indigo-900 underline font-bold cursor-pointer"
            >
              {{ todasElegiveisSelecionadas ? 'Limpar seleção' : 'Selecionar todas' }}
            </button>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <select
              v-model="batchStatusTarget"
              class="form-control text-xs font-bold py-1.5 w-auto bg-white"
            >
              <option value="Em_Analise_DIVGP">💠 Definir como: Em análise DIVGP</option>
              <option value="Aprovada">🟡 Definir como: Aprovada</option>
              <option value="Publicada">🟢 Definir como: Publicada (Definitiva)</option>
              <option value="Devolvida">🟠 Devolver p/ correção (Órgão de origem)</option>
            </select>
            <button
              type="button"
              @click="aplicarStatusLoteDivgp"
              :disabled="selectedGradeIds.length === 0 || aplicandoStatusLote"
              class="px-3.5 py-1.5 bg-purple-700 hover:bg-purple-800 text-white rounded-lg font-bold transition-colors disabled:opacity-50 cursor-pointer shadow-2xs"
            >
              {{ aplicandoStatusLote ? 'Aplicando...' : `Aplicar Status (${selectedGradeIds.length})` }}
            </button>
          </div>
        </div>

        <!-- Table of All Scales -->
        <div class="mt-4 overflow-x-auto border border-gray-200 rounded-xl overflow-hidden">
          <table class="w-full text-xs text-left">
            <thead class="bg-gray-50 text-paper-sidebar uppercase font-bold text-[11px] border-b border-gray-200 select-none">
              <tr>
                <th class="px-2.5 py-3 text-center w-9">
                  <input
                    v-if="elegiveisDivgpFiltradas.length > 0"
                    type="checkbox"
                    :checked="todasElegiveisSelecionadas"
                    @change="toggleSelecionarTodasDivgp"
                    class="rounded text-purple-700 h-3.5 w-3.5 cursor-pointer"
                    title="Selecionar todas as escalas aguardando aprovação da DIVGP"
                  />
                </th>
                <th class="px-3.5 py-3">Colaborador / SIAPE</th>
                <th class="px-3 py-3">Cargo · Cód. Escala</th>
                <th class="px-3.5 py-3">UORG · UORG Pai</th>
                <th class="px-2.5 py-3">Posto</th>
                <th class="px-2.5 py-3 text-center">Carga Horária</th>
                <th class="px-3 py-3 text-center">Status da Escala</th>
                <th class="px-3 py-3">Observações / Motivo</th>
                <th class="px-3 py-3 text-center">Definir Status / Ações DIVGP</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-100">
              <tr v-if="loadingEscalas">
                <td colspan="9" class="px-4 py-12 text-center text-gray-500">
                  <div class="flex flex-col items-center justify-center gap-2">
                    <div class="w-7 h-7 border-4 border-paper-primary border-t-transparent rounded-full animate-spin"></div>
                    <span>Carregando todas as escalas do hospital...</span>
                  </div>
                </td>
              </tr>

              <tr v-else-if="filteredTodasEscalas.length === 0">
                <td colspan="9" class="px-4 py-12 text-center text-gray-500">
                  <p class="font-medium text-gray-700">Nenhuma escala encontrada para os filtros selecionados.</p>
                  <p class="text-xs text-gray-400 mt-1">Tente ajustar o status, a unidade ou o termo de busca.</p>
                </td>
              </tr>

              <tr 
                v-else 
                v-for="item in filteredTodasEscalas" 
                :key="`${item.funcionario_id}-${item.uorg_id}-${item.posto_id || 0}-${item.grade_id || 0}`" 
                class="hover:bg-slate-50 transition-colors group"
              >
                <!-- Seleção para ação em lote DIVGP -->
                <td class="px-2.5 py-2.5 text-center">
                  <input
                    v-if="isParaAprovacaoDivgp(item)"
                    type="checkbox"
                    :checked="item.grade_id !== null && item.grade_id !== undefined && selectedGradeIds.includes(item.grade_id)"
                    @change="toggleGradeSelection(item.grade_id)"
                    class="rounded text-purple-700 h-3.5 w-3.5 cursor-pointer"
                  />
                </td>
                <!-- Colaborador -->
                <td class="px-3.5 py-2.5 font-medium text-gray-900">
                  <div class="font-bold text-gray-900 truncate max-w-[200px]" :title="item.nome">{{ item.nome }}</div>
                  <div class="text-[10px] text-gray-500 font-mono">SIAPE: {{ item.matricula }}</div>
                </td>

                <!-- Cargo e Escala Padrão -->
                <td class="px-3 py-2.5">
                  <div class="text-gray-800 font-medium truncate max-w-[170px]" :title="item.cargo">{{ item.cargo }}</div>
                  <div class="flex items-center gap-1.5 mt-0.5 text-[10px]">
                    <span class="font-semibold text-purple-700 bg-purple-50 px-1.5 py-0.2 rounded border border-purple-200">
                      Escala: {{ item.escala_padrao }}
                    </span>
                    <span v-if="item.is_diarista" class="text-sky-700 bg-sky-50 px-1 py-0.2 rounded font-bold border border-sky-200">
                      Diarista
                    </span>
                  </div>
                </td>

                <!-- UORG e UORG Pai -->
                <td class="px-3.5 py-2.5">
                  <div class="font-semibold text-gray-800 text-[11px] truncate max-w-[210px]" :title="item.uorg_nome">
                    {{ item.uorg_nome }}
                  </div>
                  <div class="text-[10px] text-gray-400 truncate max-w-[210px]" :title="item.uorg_pai_nome">
                    ↳ {{ item.uorg_pai_nome }}
                  </div>
                </td>

                <!-- Posto -->
                <td class="px-2.5 py-2.5 text-gray-600 text-[11px]">
                  {{ item.posto_nome }}
                </td>

                <!-- Carga Horária (Calculada / Informada) -->
                <td class="px-2.5 py-2.5 text-center">
                  <template v-if="item.carga_horaria_mensal_teto > 0">
                    <div
                      class="font-bold text-[11px]"
                      :class="item.total_horas_escaladas === item.carga_horaria_mensal_teto ? 'text-emerald-700' : (item.total_horas_escaladas > item.carga_horaria_mensal_teto ? 'text-rose-700' : 'text-gray-800')"
                    >
                      {{ item.total_horas_escaladas }}h / {{ item.carga_horaria_mensal_teto }}h
                    </div>
                    <div class="text-[10px]" :class="item.saldo_horas > 0 ? 'text-amber-600' : (item.saldo_horas < 0 ? 'text-rose-600 font-bold' : 'text-emerald-600 font-bold')">
                      <span v-if="item.saldo_horas > 0">Faltam {{ item.saldo_horas }}h</span>
                      <span v-else-if="item.saldo_horas < 0">Excede +{{ Math.abs(item.saldo_horas) }}h</span>
                      <span v-else>✓ 100%</span>
                    </div>
                  </template>
                  <template v-else>
                    <div class="font-bold text-[11px] text-gray-800">
                      {{ item.total_horas_escaladas }}h / —
                    </div>
                    <div class="text-[10px] text-amber-700 font-medium">
                      CH não informada
                    </div>
                  </template>
                </td>

                <!-- Status da Escala -->
                <td class="px-3 py-2.5 text-center">
                  <span 
                    class="px-2 py-0.5 rounded-full text-[10px] font-bold border inline-flex items-center gap-1"
                    :class="getStatusBadgeClass(item.grade_status)"
                    :title="getStatusDescricao(item.grade_status)"
                  >
                    <span>{{ getStatusDisplayLabel(item.grade_status) }}</span>
                  </span>
                </td>

                <!-- Observações & Rastreabilidade -->
                <td class="px-3 py-2.5 text-[10px] text-gray-500 max-w-[210px] space-y-0.5">
                  <div v-if="item.justificativa_devolucao" class="truncate text-rose-800 font-semibold bg-rose-50 px-1.5 py-0.5 rounded border border-rose-200" :title="`Devolvida por ${item.devolvido_por || '-'}: ${item.justificativa_devolucao}`">
                    ↩ {{ item.devolvido_por ? item.devolvido_por + ': ' : '' }}{{ item.justificativa_devolucao }}
                  </div>
                  <div v-else-if="item.observacao" class="truncate text-amber-800 font-medium bg-amber-50 px-1.5 py-0.5 rounded border border-amber-200" :title="item.observacao">
                    💬 {{ item.observacao }}
                  </div>
                  <div v-if="item.enviado_por || item.revisado_por || item.aprovado_por" class="text-[9.5px] text-gray-500 leading-tight">
                    <span v-if="item.enviado_por" class="block truncate" :title="item.data_envio ? 'Enviado em ' + formatDateTimeBR(item.data_envio) : ''">
                      📤 Env: <b>{{ item.enviado_por }}</b> <span v-if="item.data_envio" class="text-gray-400">({{ formatDateTimeBR(item.data_envio) }})</span>
                    </span>
                    <span v-if="item.revisado_por" class="block truncate" :title="item.data_revisao ? 'Revisado em ' + formatDateTimeBR(item.data_revisao) : ''">
                      👁 Rev: <b>{{ item.revisado_por }}</b>
                    </span>
                    <span v-if="item.aprovado_por || item.publicado_por" class="block truncate text-emerald-700">
                      ✅ Apr: <b>{{ item.aprovado_por || item.publicado_por }}</b>
                    </span>
                  </div>
                  <div v-else-if="item.login_responsavel" class="text-gray-400">
                    Alt: {{ item.login_responsavel }}
                  </div>
                  <div v-else-if="!item.observacao && !item.justificativa_devolucao" class="text-gray-300">-</div>
                </td>

                <!-- Ações DIVGP: Seta status apenas das escalas na fila de aprovação da DIVGP; Publicada é definitiva -->
                <td class="px-3 py-2.5 text-center whitespace-nowrap">
                  <div class="inline-flex items-center justify-center gap-1.5">
                    <template v-if="isParaAprovacaoDivgp(item)">
                      <select
                        :value="item.grade_status"
                        @change="(e) => onAlterarStatusRowDivgp(item, (e.target as HTMLSelectElement).value, e.target as HTMLSelectElement)"
                        :disabled="atualizandoGradeId === item.grade_id"
                        class="text-[11px] font-bold border border-indigo-300 bg-white text-gray-800 rounded-lg px-2 py-1 focus:ring-1 focus:ring-purple-600 cursor-pointer disabled:opacity-50"
                        title="Alterar status desta escala em avaliação pela DIVGP"
                      >
                        <option value="Aguardando_DIVGP">🔷 Aguardando DIVGP</option>
                        <option value="Em_Analise_DIVGP">💠 Em análise DIVGP</option>
                        <option value="Aprovada">🟡 Aprovada</option>
                        <option value="Publicada">🟢 Publicada (Definitiva)</option>
                        <option value="Devolvida">🟠 Devolver p/ correção</option>
                      </select>
                    </template>

                    <span
                      v-else-if="item.grade_status === 'Publicada'"
                      class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-800 border border-emerald-200"
                      title="Escala publicada é definitiva e não pode mais ter o status alterado"
                    >
                      🔒 Definitiva
                    </span>

                    <span
                      v-else
                      class="text-[10px] text-gray-400 italic px-1"
                      title="Esta escala ainda está sob responsabilidade do órgão de origem"
                    >
                      Na unidade
                    </span>

                    <!-- Histórico de Movimentações -->
                    <button 
                      v-if="item.grade_id" 
                      @click="openHistoricoEscalaDivgp(item)" 
                      class="p-1 text-slate-600 hover:bg-slate-100 rounded transition-colors inline-flex cursor-pointer"
                      title="Ver Histórico de Movimentações (Envio, revisão, aprovação e devoluções)"
                    >
                      <ClockIcon class="h-4 w-4" />
                    </button>

                    <!-- Abrir Módulo de Escala da UORG -->
                    <router-link 
                      :to="`/grade?uorg_id=${item.uorg_id}&mes=${selectedMes}&ano=${selectedAno}`"
                      class="p-1 text-purple-700 hover:bg-purple-50 rounded transition-colors inline-flex cursor-pointer"
                      title="Abrir Matriz Completa da Escala"
                    >
                      <ArrowTopRightOnSquareIcon class="h-4 w-4" />
                    </router-link>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </Card>
    </div>

    <!-- TAB 2: RESUMO CONSOLIDADO POR UNIDADE (UORG) -->
    <div v-if="activeTab === 'unidades'" class="space-y-6 animate-fade-in">
      <!-- KPI Cards -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <!-- Total Unidades -->
        <div class="bg-white p-4 rounded-xl border border-gray-200 shadow-xs flex items-center gap-3">
          <div class="p-3 bg-blue-50 rounded-xl text-blue-700">
            <BuildingOfficeIcon class="h-6 w-6" />
          </div>
          <div>
            <p class="text-[11px] font-bold uppercase text-gray-400">Total de Unidades</p>
            <p class="text-2xl font-black text-gray-900">{{ sumario.total_unidades }}</p>
          </div>
        </div>

        <!-- 100% Homologadas -->
        <div class="bg-white p-4 rounded-xl border border-gray-200 shadow-xs flex items-center gap-3">
          <div class="p-3 bg-emerald-50 rounded-xl text-emerald-700">
            <CheckBadgeIcon class="h-6 w-6" />
          </div>
          <div>
            <p class="text-[11px] font-bold uppercase text-gray-400">100% Publicadas</p>
            <p class="text-2xl font-black text-emerald-700">{{ sumario.unidades_100 }}</p>
          </div>
        </div>

        <!-- Unidades Pendentes -->
        <div class="bg-white p-4 rounded-xl border border-gray-200 shadow-xs flex items-center gap-3">
          <div class="p-3 bg-amber-50 rounded-xl text-amber-700">
            <ExclamationTriangleIcon class="h-6 w-6" />
          </div>
          <div>
            <p class="text-[11px] font-bold uppercase text-gray-400">Com Pendências</p>
            <p class="text-2xl font-black text-amber-700">{{ sumario.unidades_pendentes }}</p>
          </div>
        </div>

        <!-- Percentual Geral -->
        <div class="bg-white p-4 rounded-xl border border-gray-200 shadow-xs flex flex-col justify-between">
          <div class="flex items-center justify-between">
            <p class="text-[11px] font-bold uppercase text-gray-400">Conformidade Geral</p>
            <span class="text-xs font-bold" :class="sumario.percentual_geral >= 80 ? 'text-emerald-700' : 'text-amber-700'">
              {{ sumario.percentual_geral }}%
            </span>
          </div>
          <div class="mt-2">
            <div class="w-full bg-gray-100 rounded-full h-2 overflow-hidden">
              <div 
                class="h-full rounded-full transition-all duration-500" 
                :class="sumario.percentual_geral === 100 ? 'bg-emerald-500' : 'bg-blue-600'"
                :style="{ width: `${sumario.percentual_geral}%` }"
              ></div>
            </div>
            <p class="text-[10px] text-gray-500 mt-1">
              {{ sumario.total_publicadas }} de {{ sumario.total_colaboradores }} grades publicadas
            </p>
          </div>
        </div>
      </div>

      <!-- Filters and Table -->
      <Card>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-4 items-end">
          <div class="form-group mb-0">
            <label class="form-label">Buscar Unidade</label>
            <div class="relative">
              <input 
                v-model="searchTerm" 
                type="text" 
                placeholder="Nome da unidade..."
                class="form-control pl-9 text-sm"
              />
              <MagnifyingGlassIcon class="h-4 w-4 text-gray-400 absolute left-3 top-3" />
            </div>
          </div>

          <div class="form-group mb-0">
            <label class="form-label">Filtrar por Status</label>
            <select v-model="filterStatus" class="form-control text-sm">
              <option value="TODOS">Todas as Unidades</option>
              <option value="HOMOLOGADA_100">100% Homologadas (Concluídas)</option>
              <option value="PARCIAL">Parcialmente Enviadas</option>
              <option value="SEM_ENVIO">Sem Envio de Grades</option>
            </select>
          </div>

          <div class="form-group mb-0">
            <label class="form-label">Filtrar por UORG Pai</label>
            <select v-model="filterSetor" class="form-control text-sm">
              <option value="TODOS">Todas as UORGs Pai</option>
              <option v-for="setorNome in setoresDisponiveis" :key="setorNome" :value="setorNome">
                {{ setorNome }}
              </option>
            </select>
          </div>
        </div>

        <!-- Units Table -->
        <div class="overflow-x-auto border border-gray-200 rounded-xl overflow-hidden">
          <table class="w-full text-xs text-left">
            <thead class="bg-gray-50 text-paper-sidebar uppercase font-bold text-[11px] border-b border-gray-200">
              <tr>
                <th class="px-4 py-3.5">Unidade Organizacional (UORG) / UORG Pai</th>
                <th class="px-3 py-3.5 text-center">Colaboradores</th>
                <th class="px-3 py-3.5 text-center">Para Aprovação DIVGP</th>
                <th class="px-3 py-3.5 text-center">Publicadas</th>
                <th class="px-3 py-3.5 text-center">Pendentes</th>
                <th class="px-3 py-3.5 text-center">Sem Grade</th>
                <th class="px-3 py-3.5 min-w-[120px]">Progresso</th>
                <th class="px-3.5 py-3.5 text-center">Publicação da Unidade</th>
                <th class="px-4 py-3.5 text-center">Ações Independentes por Unidade</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-100">
              <tr v-if="loading">
                <td colspan="9" class="px-4 py-12 text-center text-gray-500">
                  <div class="flex flex-col items-center justify-center gap-2">
                    <div class="w-7 h-7 border-4 border-paper-primary border-t-transparent rounded-full animate-spin"></div>
                    <span>Calculando indicadores institucionais DIVGP...</span>
                  </div>
                </td>
              </tr>

              <tr v-else-if="filteredUnidades.length === 0">
                <td colspan="9" class="px-4 py-12 text-center text-gray-500">
                  <p class="font-medium text-gray-700">Nenhuma unidade encontrada para os filtros selecionados.</p>
                </td>
              </tr>

              <tr 
                v-else 
                v-for="u in filteredUnidades" 
                :key="u.unidade_id" 
                class="hover:bg-slate-50 transition-colors"
              >
                <td class="px-4 py-3 font-medium text-gray-900">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="font-bold text-gray-900 text-sm">{{ u.uorg_nome || u.unidade_nome }}</span>
                    <span 
                      v-if="u.unidade_publicada" 
                      class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-900 border border-emerald-300"
                      title="Unidade publicada individualmente para consulta"
                    >
                      ✓ Unidade Publicada
                    </span>
                  </div>
                  <div class="text-[11px] text-gray-500">UORG Pai: {{ u.uorg_pai_nome || u.setor_nome }}</div>
                </td>

                <td class="px-3 py-3 text-center font-bold text-gray-800">
                  {{ u.total_colaboradores }}
                </td>

                <td class="px-3 py-3 text-center">
                  <button
                    v-if="(u.total_para_aprovacao_divgp || 0) > 0"
                    type="button"
                    @click="filtrarEscalasPorUnidade(u, 'PARA_APROVACAO_DIVGP')"
                    class="px-2 py-0.5 rounded-md font-bold bg-indigo-50 text-indigo-800 border border-indigo-200 hover:bg-indigo-100 cursor-pointer"
                    title="Abrir escalas desta unidade para aprovação da DIVGP"
                  >
                    {{ u.total_para_aprovacao_divgp }}
                  </button>
                  <span v-else class="text-gray-400 font-bold">0</span>
                </td>

                <td class="px-3 py-3 text-center">
                  <span class="px-2 py-0.5 rounded-md font-bold bg-emerald-50 text-emerald-800 border border-emerald-200">
                    {{ u.total_publicadas }}
                  </span>
                </td>

                <td class="px-3 py-3 text-center">
                  <span 
                    class="px-2 py-0.5 rounded-md font-bold"
                    :class="u.total_pendentes > 0 ? 'bg-amber-50 text-amber-800 border border-amber-200' : 'text-gray-400'"
                  >
                    {{ u.total_pendentes }}
                  </span>
                </td>

                <td class="px-3 py-3 text-center">
                  <span 
                    class="px-2 py-0.5 rounded-md font-bold"
                    :class="u.total_sem_grade > 0 ? 'bg-rose-50 text-rose-800 border border-rose-200' : 'text-gray-400'"
                  >
                    {{ u.total_sem_grade }}
                  </span>
                </td>

                <td class="px-3 py-3">
                  <div class="flex items-center justify-between text-[11px] font-bold mb-1">
                    <span>{{ u.percentual_conclusao }}%</span>
                  </div>
                  <div class="w-full bg-gray-200 rounded-full h-1.5 overflow-hidden">
                    <div 
                      class="h-full rounded-full transition-all"
                      :class="u.percentual_conclusao === 100 ? 'bg-emerald-500' : (u.percentual_conclusao > 0 ? 'bg-blue-600' : 'bg-gray-300')"
                      :style="{ width: `${u.percentual_conclusao}%` }"
                    ></div>
                  </div>
                </td>

                <!-- Identificação da Unidade Publicada, Versão e Data de Publicação -->
                <td class="px-3.5 py-3 text-center">
                  <div class="flex flex-col items-center justify-center gap-1">
                    <span 
                      class="px-2.5 py-0.5 rounded-full text-[10px] font-bold inline-flex items-center gap-1"
                      :class="{
                        'bg-emerald-100 text-emerald-900 border border-emerald-300': u.status_homologacao === 'HOMOLOGADA_100',
                        'bg-amber-100 text-amber-900 border border-amber-300': u.status_homologacao === 'PARCIAL',
                        'bg-rose-100 text-rose-900 border border-rose-300': u.status_homologacao === 'SEM_ENVIO'
                      }"
                    >
                      <span v-if="u.status_homologacao === 'HOMOLOGADA_100'">
                        🟢 100% Publicada
                      </span>
                      <span v-else-if="u.status_homologacao === 'PARCIAL'">
                        🟡 Parcial / Aguardando Publicação
                      </span>
                      <span v-else>🔴 Sem Envio</span>
                    </span>
                    <div v-if="u.ultima_data_publicacao" class="text-[10px] text-gray-500 leading-tight">
                      <span class="font-mono font-semibold text-gray-700">📅 {{ formatDateTimeBR(u.ultima_data_publicacao) }}</span>
                      <span v-if="u.ultimo_publicado_por" class="block text-[9.5px] text-gray-400">
                        por {{ u.ultimo_publicado_por }}
                      </span>
                    </div>
                  </div>
                </td>

                <!-- Ações Independentes por Unidade -->
                <td class="px-4 py-3 text-center">
                  <div class="flex flex-wrap items-center justify-center gap-1.5">
                    <!-- Publicar Unidade Individualmente (apenas escalas enviadas para aprovação da DIVGP) -->
                    <button 
                      v-if="(u.total_para_aprovacao_divgp || 0) > 0"
                      @click="openPublicarUnidadeModal(u)"
                      class="px-2.5 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-bold transition-colors cursor-pointer inline-flex items-center gap-1 shadow-2xs"
                      title="Publicar as escalas desta unidade que estão para aprovação da DIVGP"
                    >
                      <CheckCircleIcon class="h-3.5 w-3.5" />
                      <span>Publicar Unidade</span>
                    </button>

                    <button 
                      @click="filtrarEscalasPorUnidade(u, (u.total_para_aprovacao_divgp || 0) > 0 ? 'PARA_APROVACAO_DIVGP' : 'TODOS')"
                      class="px-2.5 py-1.5 bg-purple-50 hover:bg-purple-100 text-purple-800 border border-purple-200 rounded-lg text-xs font-bold transition-colors cursor-pointer inline-flex items-center gap-1"
                      title="Ver e avaliar escalas desta unidade"
                    >
                      <ListBulletIcon class="h-3.5 w-3.5" />
                      <span>Ver Escalas</span>
                    </button>

                    <button 
                      @click="openFaltantesModal(u)"
                      class="px-2.5 py-1.5 bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 rounded-lg text-xs font-bold transition-colors cursor-pointer inline-flex items-center gap-1"
                      title="Ver colaboradores faltantes/sem escala"
                    >
                      <EyeIcon class="h-3.5 w-3.5" />
                      <span>Faltantes</span>
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </Card>
    </div>

    <!-- TAB 3: HISTÓRICO DE ESCALAS PUBLICADAS (UNIDADE | COMPETÊNCIA | VERSÃO | PUBLICAÇÃO) -->
    <div v-if="activeTab === 'historico_escalas'" class="space-y-6 animate-fade-in">
      <Card>
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
          <div>
            <h2 class="text-base font-bold text-paper-sidebar flex items-center gap-2">
              <ClockIcon class="h-5 w-5 text-purple-700" />
              <span>Histórico de Escalas Publicadas (Consulta de Meses Anteriores)</span>
            </h2>
            <p class="text-xs text-gray-500 mt-0.5">
              Registro consolidado das unidades publicadas com data e responsável pela publicação.
            </p>
          </div>
          <div class="w-full sm:w-72">
            <input
              v-model="searchHistoricoUnidade"
              type="text"
              placeholder="Filtrar por nome da unidade..."
              class="form-control text-xs w-full"
            />
          </div>
        </div>

        <div class="overflow-x-auto border border-gray-200 rounded-xl overflow-hidden">
          <table class="w-full text-xs text-left">
            <thead class="bg-gray-50 text-paper-sidebar uppercase font-bold text-[11px] border-b border-gray-200">
              <tr>
                <th class="px-4 py-3.5">Unidade</th>
                <th class="px-4 py-3.5">Competência</th>
                <th class="px-4 py-3.5 text-center">Publicação</th>
                <th class="px-4 py-3.5 text-center">Data & Responsável</th>
                <th class="px-4 py-3.5 text-center">Ações</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-100">
              <tr v-if="loadingHistoricoEscalas">
                <td colspan="5" class="py-12 text-center text-gray-500">
                  Carregando histórico de escalas publicadas...
                </td>
              </tr>
              <tr v-else-if="filteredHistoricoEscalas.length === 0">
                <td colspan="5" class="py-12 text-center text-gray-500">
                  Nenhuma escala publicada encontrada no histórico.
                </td>
              </tr>
              <tr v-else v-for="h in filteredHistoricoEscalas" :key="h.id" class="hover:bg-slate-50 transition-colors">
                <td class="px-4 py-3">
                  <div class="font-bold text-gray-900 text-sm">{{ h.unidade }}</div>
                  <div class="text-[11px] text-gray-500">{{ h.total_escalas_publicadas }} escala(s) publicada(s)</div>
                </td>
                <td class="px-4 py-3 font-bold text-paper-sidebar text-sm">
                  {{ h.competencia }}
                </td>
                <td class="px-4 py-3 text-center">
                  <span
                    class="px-2.5 py-1 rounded-full text-[10.5px] font-bold border inline-flex items-center gap-1 bg-emerald-100 text-emerald-900 border-emerald-300"
                  >
                    <span>🟢 Publicada</span>
                  </span>
                </td>
                <td class="px-4 py-3 text-center text-[11px] text-gray-600">
                  <div v-if="h.data_publicacao" class="font-mono font-semibold text-gray-800">
                    {{ formatDateTimeBR(h.data_publicacao) }}
                  </div>
                  <div v-if="h.publicado_por" class="text-[10px] text-gray-400">
                    por {{ h.publicado_por }}
                  </div>
                </td>
                <td class="px-4 py-3 text-center space-x-1.5 whitespace-nowrap">
                  <router-link
                    :to="`/grade?uorg_id=${h.unidade_id}&mes=${h.mes}&ano=${h.ano}`"
                    class="px-3 py-1.5 bg-purple-50 hover:bg-purple-100 text-purple-800 border border-purple-200 rounded-lg text-xs font-bold inline-flex items-center gap-1"
                  >
                    <ArrowTopRightOnSquareIcon class="h-3.5 w-3.5" />
                    <span>Consultar Escala ({{ h.competencia }})</span>
                  </router-link>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </Card>
    </div>

    <!-- Modal: Colaboradores Faltantes / Pendentes -->
    <div v-if="showFaltantesModal" class="fixed inset-0 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-fade-in">
      <div class="bg-white rounded-2xl shadow-xl w-full max-w-2xl overflow-hidden flex flex-col max-h-[85vh]">
        <!-- Header -->
        <div class="px-6 py-4 bg-paper-sidebar text-white flex justify-between items-center shrink-0">
          <div>
            <h3 class="text-lg font-bold">
              Grades Faltantes / Pendentes: {{ selectedUnidadeObj?.uorg_nome || selectedUnidadeObj?.unidade_nome }}
            </h3>
            <p class="text-xs text-blue-200">
              Período: {{ mesesNomes[selectedMes - 1] }} / {{ selectedAno }} · UORG Pai: {{ selectedUnidadeObj?.uorg_pai_nome || selectedUnidadeObj?.setor_nome }}
            </p>
          </div>
          <button @click="showFaltantesModal = false" class="text-white hover:text-gray-300 text-xl font-bold p-1 cursor-pointer">&times;</button>
        </div>

        <!-- Body -->
        <div class="p-6 overflow-y-auto flex-1 space-y-4">
          <div v-if="loadingFaltantes" class="py-12 text-center text-gray-500">
            <div class="w-7 h-7 border-4 border-paper-primary border-t-transparent rounded-full animate-spin mx-auto mb-2"></div>
            <span>Consultando colaboradores pendentes...</span>
          </div>

          <div v-else-if="faltantesLista.length === 0" class="py-12 text-center text-gray-500">
            <p class="font-bold text-emerald-700 text-base">🎉 Parabéns! Nenhuma pendência encontrada.</p>
            <p class="text-xs text-gray-400 mt-1">Todos os colaboradores desta unidade possuem escala publicada para este mês.</p>
          </div>

          <div v-else>
            <div class="p-3 bg-amber-50 rounded-xl border border-amber-200 text-xs text-amber-900 mb-3 flex items-center gap-2">
              <span class="text-base font-bold">⚠️</span>
              <span>
                Existem <b>{{ faltantesLista.length }} colaborador(es)</b> com escala pendente de publicação nesta unidade.
              </span>
            </div>

            <div class="border border-gray-200 rounded-xl overflow-hidden">
              <table class="w-full text-xs text-left">
                <thead class="bg-gray-50 text-paper-sidebar uppercase font-bold text-[11px] border-b border-gray-200">
                  <tr>
                    <th class="px-3.5 py-2.5">Colaborador</th>
                    <th class="px-3.5 py-2.5">Cargo / Escala Padrão</th>
                    <th class="px-3.5 py-2.5">Posto</th>
                    <th class="px-3.5 py-2.5 text-center">Status Atual</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-100">
                  <tr v-for="f in faltantesLista" :key="f.funcionario_id" class="hover:bg-gray-50">
                    <td class="px-3.5 py-2.5 font-medium">
                      <div class="font-bold text-gray-900">{{ f.nome }}</div>
                      <div class="text-[10px] text-gray-500 font-mono">SIAPE: {{ f.matricula }}</div>
                    </td>
                    <td class="px-3.5 py-2.5 text-gray-700">
                      <div>{{ f.cargo }}</div>
                      <div class="text-[10px] text-gray-500 font-semibold">Cód. Escala: {{ f.escala_padrao }}</div>
                    </td>
                    <td class="px-3.5 py-2.5 text-gray-600">
                      {{ f.posto_nome }}
                    </td>
                    <td class="px-3.5 py-2.5 text-center">
                      <span 
                        class="px-2 py-0.5 rounded-full text-[10px] font-bold border"
                        :class="f.grade_status === 'Rascunho' ? 'bg-gray-100 text-gray-700 border-gray-300' : 'bg-red-50 text-red-700 border-red-200'"
                      >
                        {{ f.grade_status === 'Rascunho' ? '⚪ Em Rascunho' : '🔴 Sem Escala' }}
                      </span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <!-- Footer -->
        <div class="px-6 py-4 border-t border-gray-200 bg-gray-50 flex justify-end items-center gap-3 shrink-0">
          <button 
            type="button" 
            @click="showFaltantesModal = false" 
            class="px-5 py-2 bg-paper-primary hover:bg-paper-primary-hover text-white rounded-lg text-xs font-bold transition-colors cursor-pointer"
          >
            Fechar
          </button>
        </div>
      </div>
    </div>

    <!-- Modal: Histórico de Movimentações da Escala (DIVGP) -->
    <div v-if="showHistoricoDivgpModal" class="fixed inset-0 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-fade-in" @click.self="showHistoricoDivgpModal = false">
      <div class="bg-white rounded-2xl shadow-xl w-full max-w-2xl overflow-hidden flex flex-col max-h-[85vh]">
        <div class="px-6 py-4 bg-paper-sidebar text-white flex justify-between items-center shrink-0">
          <div>
            <h3 class="text-base font-bold">
              Histórico de Movimentações · {{ selectedEscalaHistorico?.nome }}
            </h3>
            <p class="text-xs text-blue-200">
              SIAPE: {{ selectedEscalaHistorico?.matricula }} · {{ selectedEscalaHistorico?.uorg_nome }}
            </p>
          </div>
          <button @click="showHistoricoDivgpModal = false" class="text-white hover:text-gray-300 text-xl font-bold p-1 cursor-pointer">&times;</button>
        </div>

        <div class="p-6 overflow-y-auto flex-1 space-y-3">
          <div v-if="loadingHistoricoDivgp" class="py-10 text-center text-gray-500 text-xs">
            Carregando histórico de movimentações...
          </div>
          <div v-else-if="historicoDivgpLista.length === 0" class="py-10 text-center text-gray-500 text-xs">
            Nenhuma movimentação registrada para esta escala.
          </div>
          <div v-else class="space-y-2.5">
            <div 
              v-for="mov in historicoDivgpLista" 
              :key="mov.id"
              class="p-3 rounded-xl border border-gray-200 bg-gray-50/60 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
            >
              <div class="space-y-1">
                <div class="flex items-center gap-2 flex-wrap">
                  <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-white border border-gray-300 font-mono">
                    {{ mov.acao }}
                  </span>
                  <span>
                    <template v-if="mov.status_anterior">{{ getStatusDisplayLabel(mov.status_anterior) }} → </template>
                    <b>{{ getStatusDisplayLabel(mov.status_novo) }}</b>
                  </span>
                </div>
                <p v-if="mov.justificativa" class="text-xs text-amber-900 bg-amber-50 border border-amber-200 px-2 py-1 rounded">
                  💬 {{ mov.justificativa }}
                </p>
              </div>
              <div class="text-right text-[11px] text-gray-500 shrink-0">
                <div class="font-bold text-gray-800">👤 {{ mov.usuario }}</div>
                <div class="font-mono text-[10px]">{{ formatDateTimeBR(mov.data_hora) }}</div>
              </div>
            </div>
          </div>
        </div>

        <div class="px-6 py-4 border-t border-gray-200 bg-gray-50 flex justify-end shrink-0">
          <button 
            type="button" 
            @click="showHistoricoDivgpModal = false" 
            class="px-5 py-2 bg-paper-primary hover:bg-paper-primary-hover text-white rounded-lg text-xs font-bold cursor-pointer"
          >
            Fechar
          </button>
        </div>
      </div>
    </div>

    <!-- Modal: Publicação Independente por Unidade -->
    <div v-if="showPublicarUnidadeModal" class="fixed inset-0 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-fade-in" @click.self="showPublicarUnidadeModal = false">
      <div class="bg-white rounded-2xl shadow-xl w-full max-w-2xl overflow-hidden flex flex-col max-h-[85vh]">
        <div class="px-6 py-4 bg-emerald-800 text-white flex justify-between items-center shrink-0">
          <div>
            <h3 class="text-base font-bold">
              Publicação Independente da Unidade
            </h3>
            <p class="text-xs text-emerald-100">
              Unidade: <b>{{ publicarTargetUnidade?.uorg_nome || publicarTargetUnidade?.unidade_nome }}</b> · Período: {{ mesesNomes[selectedMes - 1] }} / {{ selectedAno }}
            </p>
          </div>
          <button @click="showPublicarUnidadeModal = false" class="text-white hover:text-gray-200 text-xl font-bold p-1 cursor-pointer">&times;</button>
        </div>

        <div class="p-6 overflow-y-auto flex-1 space-y-4">
          <div v-if="loadingResumoPubUnidade" class="py-10 text-center text-gray-500 text-xs">
            Analisando escalas da unidade para publicação independente...
          </div>

          <template v-else-if="resumoPubUnidade">
            <div v-if="publicarUnidadeError" class="p-3 bg-rose-50 border border-rose-300 text-rose-800 rounded-xl text-xs font-semibold">
              ⚠️ {{ publicarUnidadeError }}
            </div>

            <div class="grid grid-cols-3 gap-3 text-center">
              <div class="p-3 rounded-xl bg-gray-50 border border-gray-200">
                <p class="text-[10px] font-bold uppercase text-gray-500">Colaboradores na Unidade</p>
                <p class="text-lg font-black text-gray-900">{{ resumoPubUnidade.total_colaboradores }}</p>
              </div>
              <div class="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
                <p class="text-[10px] font-bold uppercase text-emerald-700">Escalas Prontas / Ativas</p>
                <p class="text-lg font-black text-emerald-800">{{ resumoPubUnidade.total_prontas_envio + resumoPubUnidade.total_publicadas }}</p>
              </div>
              <div class="p-3 rounded-xl border" :class="resumoPubUnidade.total_sem_escala > 0 ? 'bg-amber-50 border-amber-300' : 'bg-gray-50 border-gray-200'">
                <p class="text-[10px] font-bold uppercase" :class="resumoPubUnidade.total_sem_escala > 0 ? 'text-amber-800' : 'text-gray-500'">Sem Escala</p>
                <p class="text-lg font-black" :class="resumoPubUnidade.total_sem_escala > 0 ? 'text-amber-900' : 'text-gray-700'">{{ resumoPubUnidade.total_sem_escala }}</p>
              </div>
            </div>

            <div v-if="resumoPubUnidade.total_sem_escala > 0" class="p-3.5 bg-amber-50 border border-amber-300 rounded-xl space-y-2 text-xs text-amber-900">
              <p class="font-bold">⚠️ Atenção: Existem {{ resumoPubUnidade.total_sem_escala }} colaborador(es) sem escala preenchida nesta unidade.</p>
              <label class="flex items-start gap-2 pt-1 cursor-pointer select-none font-semibold">
                <input type="checkbox" v-model="pubUnidadeForcarIncompleto" class="mt-0.5 rounded text-amber-600 h-4 w-4" />
                <span>Confirmar publicação independente parcial das escalas preenchidas desta unidade.</span>
              </label>
            </div>

            <div class="space-y-1.5">
              <label class="block text-xs font-bold uppercase text-gray-700">
                Observação da Publicação
                <span v-if="resumoPubUnidade.total_sem_escala > 0" class="text-rose-600">*</span>
              </label>
              <textarea 
                v-model="pubUnidadeMotivo" 
                rows="3"
                placeholder="Observação opcional sobre esta publicação..."
                class="form-control text-xs w-full"
              ></textarea>
            </div>
          </template>
        </div>

        <div class="px-6 py-4 border-t border-gray-200 bg-gray-50 flex justify-end gap-3 shrink-0">
          <button 
            type="button" 
            @click="showPublicarUnidadeModal = false" 
            class="px-4 py-2 text-xs font-bold text-gray-700 hover:bg-gray-200 rounded-lg cursor-pointer"
          >
            Cancelar
          </button>
          <button 
            type="button" 
            @click="confirmarPublicacaoUnidadeIndividual" 
            :disabled="publicandoUnidade || !resumoPubUnidade || (resumoPubUnidade.total_sem_escala > 0 && !pubUnidadeForcarIncompleto)"
            class="px-5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-bold transition-colors shadow-sm disabled:opacity-50 cursor-pointer"
          >
            {{ publicandoUnidade ? 'Publicando Unidade...' : 'Confirmar Publicação da Unidade' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue';
import { 
  BuildingLibraryIcon, 
  BuildingOfficeIcon, 
  CheckBadgeIcon, 
  ExclamationTriangleIcon, 
  MagnifyingGlassIcon, 
  ArrowPathIcon,
  EyeIcon,
  ListBulletIcon,
  CheckCircleIcon,
  ArrowTopRightOnSquareIcon,
  ClockIcon
} from '@heroicons/vue/24/outline';

import Card from '../components/Card.vue';
import api from '../services/api';
import gradeService, { GradeMovimentacaoItem, ResumoLoteUnidade, HistoricoEscalaPublicadaUnidadeItem } from '../services/gradeService';
import divgpService, { 
  DivgpSumario, 
  DivgpUnidadeStatusItem, 
  DivgpFaltanteItem,
  DivgpEscalaDetalheItem 
} from '../services/divgpService';
import { useSearchFilterState } from '../composables/useSearchFilterState';

const mesesNomes = [
  'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
  'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
];
const anosDisponiveis = [2024, 2025, 2026, 2027, 2028];

const currentDate = new Date();
const selectedMes = ref<number>(currentDate.getMonth() + 1);
const selectedAno = ref<number>(currentDate.getFullYear());

// Controle de Abas: 'todas_escalas', 'unidades' ou 'historico_escalas'
const activeTab = ref<'todas_escalas' | 'unidades' | 'historico_escalas'>('todas_escalas');
const historicoEscalasLista = ref<HistoricoEscalaPublicadaUnidadeItem[]>([]);
const loadingHistoricoEscalas = ref(false);
const searchHistoricoUnidade = ref('');

const filteredHistoricoEscalas = computed(() => {
  const q = searchHistoricoUnidade.value.trim().toLowerCase();
  if (!q) return historicoEscalasLista.value;
  return historicoEscalasLista.value.filter(h =>
    (h.unidade || '').toLowerCase().includes(q) || (h.competencia || '').toLowerCase().includes(q)
  );
});

const fetchHistoricoEscalasPublicadas = async () => {
  loadingHistoricoEscalas.value = true;
  try {
    historicoEscalasLista.value = await gradeService.getHistoricoEscalasPublicadasUnidades();
  } catch (e) {
    console.error('Erro ao buscar histórico de escalas publicadas:', e);
  } finally {
    loadingHistoricoEscalas.value = false;
  }
};

const openTabHistoricoEscalas = async () => {
  activeTab.value = 'historico_escalas';
  await fetchHistoricoEscalasPublicadas();
};

// ==========================================
// Estado Tab 1: Todas as Escalas
// ==========================================
const loadingEscalas = ref(false);
const todasEscalasLista = ref<DivgpEscalaDetalheItem[]>([]);
const searchEscalaTerm = ref('');
const filterEscalaStatus = ref('PARA_APROVACAO_DIVGP');
const filterEscalaUorg = ref<number | 'TODOS'>('TODOS');
const incluirSubordinadas = ref<boolean>(true);
const filterEscalaCargo = ref<number | 'TODOS'>('TODOS');
const filterEscalaPosto = ref<number | 'TODOS'>('TODOS');

// Seleção e alteração de status em lote/linha no Portal DIVGP
const STATUS_PARA_APROVACAO_DIVGP = ['Aguardando_DIVGP', 'Em_Analise_DIVGP', 'Aprovada'];
const selectedGradeIds = ref<number[]>([]);
const batchStatusTarget = ref<string>('Em_Analise_DIVGP');
const aplicandoStatusLote = ref(false);
const atualizandoGradeId = ref<number | null>(null);

const isParaAprovacaoDivgp = (item: DivgpEscalaDetalheItem): boolean => {
  return Boolean(item.grade_id) && STATUS_PARA_APROVACAO_DIVGP.includes(item.grade_status);
};

// Persistência automática do status da última pesquisa/filtro
useSearchFilterState('painel_divgp', {
  selectedMes,
  selectedAno,
  activeTab,
  searchEscalaTerm,
  filterEscalaStatus,
  filterEscalaUorg,
  incluirSubordinadas,
  filterEscalaCargo,
  filterEscalaPosto
});

const cargosDisponiveis = ref<any[]>([]);
const uorgsDisponiveis = ref<any[]>([]);
const postosDisponiveis = ref<any[]>([]);

// Contagens de Status (8 Etapas do Fluxo)
const countStatusTotal = computed(() => todasEscalasLista.value.length);
const countStatusRascunho = computed(() => todasEscalasLista.value.filter(e => ['Rascunho', 'Em_Elaboracao', 'Em elaboração'].includes(e.grade_status)).length);
const countStatusEnviadas = computed(() => todasEscalasLista.value.filter(e => ['Enviada_Superior', 'Enviada', 'Aguardando_Revisao', 'Aguardando revisão'].includes(e.grade_status)).length);
const countStatusEmRevisao = computed(() => todasEscalasLista.value.filter(e => ['Em_Revisao', 'Em revisão'].includes(e.grade_status)).length);
const countStatusAguardandoDivgp = computed(() => todasEscalasLista.value.filter(e => ['Aguardando_DIVGP', 'Aguardando DIVGP'].includes(e.grade_status)).length);
const countStatusEmAnaliseDivgp = computed(() => todasEscalasLista.value.filter(e => ['Em_Analise_DIVGP', 'Em análise DIVGP'].includes(e.grade_status)).length);
const countStatusDevolvidas = computed(() => todasEscalasLista.value.filter(e => ['Devolvida', 'Devolvida_Correcao', 'Devolvida para correção'].includes(e.grade_status)).length);
const countStatusAprovadas = computed(() => todasEscalasLista.value.filter(e => e.grade_status === 'Aprovada').length);
const countStatusPublicadas = computed(() => todasEscalasLista.value.filter(e => e.grade_status === 'Publicada').length);
const countStatusSemEscala = computed(() => todasEscalasLista.value.filter(e => e.grade_status === 'Sem Escala').length);

const getStatusDisplayLabel = (status?: string | null): string => {
  const s = (status || '').trim();
  if (s === 'Publicada') return '🟢 Publicada';
  if (s === 'Aprovada') return '🟡 Aprovada';
  if (s === 'Em_Analise_DIVGP' || s === 'Em análise DIVGP') return '💠 Em análise DIVGP';
  if (s === 'Aguardando_DIVGP' || s === 'Aguardando DIVGP') return '🔷 Aguardando DIVGP';
  if (s === 'Em_Revisao' || s === 'Em revisão') return '🟣 Em revisão';
  if (s === 'Enviada_Superior' || s === 'Enviada' || s === 'Aguardando_Revisao' || s === 'Aguardando revisão') return '🔵 Aguardando revisão';
  if (s === 'Devolvida' || s === 'Devolvida_Correcao' || s === 'Devolvida para correção') return '🟠 Devolvida p/ correção';
  if (s === 'Rascunho' || s === 'Em_Elaboracao' || s === 'Em elaboração') return '⚪ Em elaboração';
  return '🔴 Sem Escala';
};

const getStatusDescricao = (status?: string | null): string => {
  const s = (status || '').trim();
  if (s === 'Publicada') return 'Publicada — Escala disponibilizada para consulta';
  if (s === 'Aprovada') return 'Aprovada — Aprovada para publicação';
  if (s === 'Em_Analise_DIVGP' || s === 'Em análise DIVGP') return 'Em análise DIVGP — DIVGP está analisando';
  if (s === 'Aguardando_DIVGP' || s === 'Aguardando DIVGP') return 'Aguardando DIVGP — Lote encaminhado à DIVGP';
  if (s === 'Em_Revisao' || s === 'Em revisão') return 'Em revisão — Chefia da unidade está revisando';
  if (s === 'Enviada_Superior' || s === 'Enviada' || s === 'Aguardando_Revisao' || s === 'Aguardando revisão') return 'Aguardando revisão — Enviada à chefia da unidade';
  if (s === 'Devolvida' || s === 'Devolvida_Correcao' || s === 'Devolvida para correção') return 'Devolvida para correção — Necessita ajuste';
  if (s === 'Rascunho' || s === 'Em_Elaboracao' || s === 'Em elaboração') return 'Em elaboração — Escala sendo preenchida pelo supervisor';
  return 'Sem escala cadastrada';
};

const getStatusBadgeClass = (status?: string | null): string => {
  const s = (status || '').trim();
  if (s === 'Publicada') return 'bg-emerald-100 text-emerald-900 border-emerald-300';
  if (s === 'Aprovada') return 'bg-amber-100 text-amber-900 border-amber-300';
  if (s === 'Em_Analise_DIVGP' || s === 'Em análise DIVGP') return 'bg-cyan-100 text-cyan-900 border-cyan-300';
  if (s === 'Aguardando_DIVGP' || s === 'Aguardando DIVGP') return 'bg-indigo-100 text-indigo-900 border-indigo-300';
  if (s === 'Em_Revisao' || s === 'Em revisão') return 'bg-purple-100 text-purple-900 border-purple-300';
  if (s === 'Enviada_Superior' || s === 'Enviada' || s === 'Aguardando_Revisao' || s === 'Aguardando revisão') return 'bg-blue-100 text-blue-900 border-blue-300';
  if (s === 'Devolvida' || s === 'Devolvida_Correcao' || s === 'Devolvida para correção') return 'bg-rose-100 text-rose-900 border-rose-300';
  if (s === 'Rascunho' || s === 'Em_Elaboracao' || s === 'Em elaboração') return 'bg-gray-100 text-gray-700 border-gray-300';
  return 'bg-red-50 text-red-800 border-red-200';
};

const statusMatchesFilter = (itemStatus: string, filterVal: string): boolean => {
  if (filterVal === 'TODOS') return true;
  if (filterVal === 'PARA_APROVACAO_DIVGP') return STATUS_PARA_APROVACAO_DIVGP.includes(itemStatus);
  if (filterVal === 'SEM_ESCALA') return itemStatus === 'Sem Escala';
  if (filterVal === 'Rascunho') return ['Rascunho', 'Em_Elaboracao', 'Em elaboração'].includes(itemStatus);
  if (filterVal === 'Enviada_Superior') return ['Enviada_Superior', 'Enviada', 'Aguardando_Revisao', 'Aguardando revisão'].includes(itemStatus);
  if (filterVal === 'Em_Revisao') return ['Em_Revisao', 'Em revisão'].includes(itemStatus);
  if (filterVal === 'Aguardando_DIVGP') return ['Aguardando_DIVGP', 'Aguardando DIVGP'].includes(itemStatus);
  if (filterVal === 'Em_Analise_DIVGP') return ['Em_Analise_DIVGP', 'Em análise DIVGP'].includes(itemStatus);
  if (filterVal === 'Devolvida') return ['Devolvida', 'Devolvida_Correcao', 'Devolvida para correção'].includes(itemStatus);
  return itemStatus === filterVal;
};

const sortedCargosDisponiveis = computed(() => {
  return [...cargosDisponiveis.value].sort((a, b) => 
    (a.nome || '').localeCompare(b.nome || '', 'pt-BR', { sensitivity: 'base' })
  );
});

// Retorna o conjunto de IDs de uma UORG e todas as suas subordinadas na árvore hierárquica
const getDescendantUorgIds = (rootId: number): Set<number> => {
  const result = new Set<number>([Number(rootId)]);
  const queue = [Number(rootId)];
  while (queue.length > 0) {
    const curr = queue.shift()!;
    for (const u of uorgsDisponiveis.value) {
      const pId = u.uorg_pai_id ?? u.uorg_pai?.id ?? null;
      if (pId !== null && Number(pId) === curr && !result.has(Number(u.id))) {
        result.add(Number(u.id));
        queue.push(Number(u.id));
      }
    }
  }
  return result;
};

// Formatação hierárquica em árvore das UORGs (mesmo padrão da tela de Escala)
const unidadesFormatadasHierarquia = computed(() => {
  const list = uorgsDisponiveis.value;
  if (!list || list.length === 0) return [];

  const map = new Map<number, any>();
  const childrenMap = new Map<number | null, any[]>();
  list.forEach(u => map.set(Number(u.id), u));
  list.forEach(u => {
    const rawPai = u.uorg_pai_id ?? u.uorg_pai?.id ?? null;
    const pId = rawPai !== null && map.has(Number(rawPai)) ? Number(rawPai) : null;
    if (!childrenMap.has(pId)) childrenMap.set(pId, []);
    childrenMap.get(pId)!.push(u);
  });

  childrenMap.forEach(arr => {
    arr.sort((a, b) => (a.nome || '').localeCompare(b.nome || '', 'pt-BR', { sensitivity: 'base' }));
  });

  const result: any[] = [];
  const visited = new Set<number>();
  const traverse = (parentId: number | null, depth: number) => {
    if (depth > 20) return;
    const children = childrenMap.get(parentId) || [];
    for (const item of children) {
      const idNum = Number(item.id);
      if (visited.has(idNum)) continue;
      visited.add(idNum);

      let prefix = '';
      if (depth === 1) prefix = '  ↳ ';
      else if (depth === 2) prefix = '    ↳ ';
      else if (depth >= 3) prefix = '      ↳ '.repeat(depth - 2);

      const siglaDisplay = item.sigla ? ` (${item.sigla})` : '';
      const hasSubs = (childrenMap.get(idNum) || []).length > 0;
      const hierBadge = hasSubs ? ' 🏛️' : '';

      result.push({
        ...item,
        display_nome: `${prefix}${item.nome}${siglaDisplay}${hierBadge}`,
        depth
      });
      traverse(idNum, depth + 1);
    }
  };
  traverse(null, 0);
  return result;
});

// Postos de Serviço filtrados pela UORG (+ subordinadas), ordenados e sem duplicação por nome
const postosFiltradosSelect = computed(() => {
  let list = [...postosDisponiveis.value];
  if (filterEscalaUorg.value !== 'TODOS') {
    const targetUorgIds = incluirSubordinadas.value
      ? getDescendantUorgIds(Number(filterEscalaUorg.value))
      : new Set<number>([Number(filterEscalaUorg.value)]);
    list = list.filter(p => {
      const uId = p.uorg_id || p.unidade_id;
      return Boolean(uId && targetUorgIds.has(Number(uId)));
    });
  } else if (todasEscalasLista.value.length > 0) {
    const postosComColab = new Set<number>();
    todasEscalasLista.value.forEach(e => {
      if (e.posto_id) postosComColab.add(Number(e.posto_id));
    });
    if (postosComColab.size > 0) {
      list = list.filter(p => postosComColab.has(Number(p.id)));
    }
  }

  const uniqueMap = new Map<string, any>();
  for (const p of list) {
    const nomeNorm = (p.nome || '').trim().toUpperCase();
    if (nomeNorm && !uniqueMap.has(nomeNorm)) {
      uniqueMap.set(nomeNorm, p);
    }
  }
  return Array.from(uniqueMap.values()).sort((a, b) =>
    (a.nome || '').localeCompare(b.nome || '', 'pt-BR', { sensitivity: 'base' })
  );
});

const onFilterUorgChange = () => {
  selectedGradeIds.value = [];
  if (filterEscalaPosto.value !== 'TODOS') {
    const stillValid = postosFiltradosSelect.value.some(p => Number(p.id) === Number(filterEscalaPosto.value));
    if (!stillValid) {
      filterEscalaPosto.value = 'TODOS';
    }
  }
};

const clearEscalaFilters = () => {
  filterEscalaUorg.value = 'TODOS';
  incluirSubordinadas.value = true;
  filterEscalaCargo.value = 'TODOS';
  filterEscalaPosto.value = 'TODOS';
  filterEscalaStatus.value = 'TODOS';
  searchEscalaTerm.value = '';
  selectedGradeIds.value = [];
};

const filteredTodasEscalas = computed(() => {
  const targetUorgIds =
    filterEscalaUorg.value !== 'TODOS'
      ? (incluirSubordinadas.value
          ? getDescendantUorgIds(Number(filterEscalaUorg.value))
          : new Set<number>([Number(filterEscalaUorg.value)]))
      : null;

  const selectedPostoObj =
    filterEscalaPosto.value !== 'TODOS'
      ? postosDisponiveis.value.find(p => Number(p.id) === Number(filterEscalaPosto.value))
      : null;
  const selectedPostoNomeNorm = selectedPostoObj ? (selectedPostoObj.nome || '').trim().toUpperCase() : '';

  return todasEscalasLista.value.filter(item => {
    // Filtro por Status
    if (!statusMatchesFilter(item.grade_status, filterEscalaStatus.value)) {
      return false;
    }

    // Filtro por Órgão / Unidade (com suporte à Hierarquia / Subordinadas)
    if (targetUorgIds && !targetUorgIds.has(Number(item.uorg_id))) {
      return false;
    }

    // Filtro por Categoria / Cargo
    if (filterEscalaCargo.value !== 'TODOS' && Number(item.cargo_id) !== Number(filterEscalaCargo.value)) {
      return false;
    }

    // Filtro por Posto de Serviço
    if (filterEscalaPosto.value !== 'TODOS') {
      const matchId = item.posto_id !== null && item.posto_id !== undefined && Number(item.posto_id) === Number(filterEscalaPosto.value);
      const matchNome = selectedPostoNomeNorm && (item.posto_nome || '').trim().toUpperCase() === selectedPostoNomeNorm;
      if (!matchId && !matchNome) {
        return false;
      }
    }

    // Busca textual
    if (searchEscalaTerm.value.trim()) {
      const term = searchEscalaTerm.value.toLowerCase().trim();
      const matchNome = item.nome.toLowerCase().includes(term);
      const matchMatr = item.matricula.toLowerCase().includes(term);
      if (!matchNome && !matchMatr) return false;
    }

    return true;
  });
});

const elegiveisDivgpFiltradas = computed(() => {
  return filteredTodasEscalas.value.filter(item => isParaAprovacaoDivgp(item));
});

const todasElegiveisSelecionadas = computed(() => {
  if (elegiveisDivgpFiltradas.value.length === 0) return false;
  return elegiveisDivgpFiltradas.value.every(item => item.grade_id && selectedGradeIds.value.includes(item.grade_id));
});

const toggleGradeSelection = (gradeId?: number | null) => {
  if (!gradeId) return;
  const idx = selectedGradeIds.value.indexOf(gradeId);
  if (idx >= 0) {
    selectedGradeIds.value.splice(idx, 1);
  } else {
    selectedGradeIds.value.push(gradeId);
  }
};

const toggleSelecionarTodasDivgp = () => {
  if (todasElegiveisSelecionadas.value) {
    selectedGradeIds.value = [];
  } else {
    selectedGradeIds.value = elegiveisDivgpFiltradas.value
      .map(item => item.grade_id)
      .filter((id): id is number => Boolean(id));
  }
};

// ==========================================
// Estado Tab 2: Resumo por Unidade
// ==========================================
const loading = ref(false);
const sumario = reactive<DivgpSumario>({
  total_unidades: 0,
  unidades_100: 0,
  unidades_pendentes: 0,
  total_colaboradores: 0,
  total_publicadas: 0,
  percentual_geral: 0
});
const unidadesLista = ref<DivgpUnidadeStatusItem[]>([]);

// Filtros de Unidades
const searchTerm = ref('');
const filterStatus = ref('TODOS');
const filterSetor = ref('TODOS');

// Modal Faltantes
const showFaltantesModal = ref(false);
const loadingFaltantes = ref(false);
const selectedUnidadeObj = ref<DivgpUnidadeStatusItem | null>(null);
const faltantesLista = ref<DivgpFaltanteItem[]>([]);

const setoresDisponiveis = computed(() => {
  const set = new Set<string>();
  unidadesLista.value.forEach(u => {
    const nome = u.uorg_pai_nome || u.setor_nome;
    if (nome) set.add(nome);
  });
  return Array.from(set).sort((a, b) => a.localeCompare(b, 'pt-BR', { sensitivity: 'base' }));
});

const filteredUnidades = computed(() => {
  return unidadesLista.value.filter(u => {
    if (filterStatus.value !== 'TODOS' && u.status_homologacao !== filterStatus.value) {
      return false;
    }
    const uorgPai = u.uorg_pai_nome || u.setor_nome;
    if (filterSetor.value !== 'TODOS' && uorgPai !== filterSetor.value) {
      return false;
    }
    if (searchTerm.value.trim()) {
      const term = searchTerm.value.toLowerCase().trim();
      const matchUnid = (u.uorg_nome || u.unidade_nome).toLowerCase().includes(term);
      const matchSet = uorgPai.toLowerCase().includes(term);
      if (!matchUnid && !matchSet) return false;
    }
    return true;
  });
});

// ==========================================
// Ações e Busca de Dados
// ==========================================
const fetchAllData = async () => {
  await Promise.all([
    fetchStatusUnidades(),
    fetchTodasEscalas(),
    fetchHistoricoEscalasPublicadas()
  ]);
};

const fetchStatusUnidades = async () => {
  loading.value = true;
  try {
    const res = await divgpService.getStatusUnidades(selectedMes.value, selectedAno.value);
    sumario.total_unidades = res.sumario.total_unidades;
    sumario.unidades_100 = res.sumario.unidades_100;
    sumario.unidades_pendentes = res.sumario.unidades_pendentes;
    sumario.total_colaboradores = res.sumario.total_colaboradores;
    sumario.total_publicadas = res.sumario.total_publicadas;
    sumario.percentual_geral = res.sumario.percentual_geral;

    unidadesLista.value = res.unidades;
  } catch (error) {
    console.error('Erro ao buscar status institucional DIVGP:', error);
  } finally {
    loading.value = false;
  }
};

const fetchTodasEscalas = async () => {
  loadingEscalas.value = true;
  try {
    todasEscalasLista.value = await divgpService.getTodasEscalas({
      mes: selectedMes.value,
      ano: selectedAno.value
    });
  } catch (error) {
    console.error('Erro ao buscar todas as escalas DIVGP:', error);
  } finally {
    loadingEscalas.value = false;
  }
};

const fetchAuxiliary = async () => {
  try {
    const [cargosRes, uorgsRes, postosRes] = await Promise.all([
      api.get('/api/cargos'),
      api.get('/api/uorgs'),
      api.get('/api/postos')
    ]);
    cargosDisponiveis.value = cargosRes.data;
    uorgsDisponiveis.value = uorgsRes.data;
    postosDisponiveis.value = postosRes.data;
  } catch (e) {
    console.error('Erro ao carregar dados auxiliares:', e);
  }
};

// Alternar para a aba de todas as escalas já filtrando pela UORG clicada
const filtrarEscalasPorUnidade = (u: DivgpUnidadeStatusItem, statusPadrao: string = 'TODOS') => {
  const targetId = u.uorg_id || u.unidade_id;
  filterEscalaUorg.value = targetId;
  incluirSubordinadas.value = false;
  filterEscalaPosto.value = 'TODOS';
  filterEscalaStatus.value = statusPadrao;
  selectedGradeIds.value = [];
  activeTab.value = 'todas_escalas';
};

const openFaltantesModal = async (u: DivgpUnidadeStatusItem) => {
  selectedUnidadeObj.value = u;
  showFaltantesModal.value = true;
  loadingFaltantes.value = true;
  try {
    const targetId = u.uorg_id || u.unidade_id;
    faltantesLista.value = await divgpService.getFaltantes(targetId, selectedMes.value, selectedAno.value);
  } catch (error) {
    console.error('Erro ao buscar faltantes da unidade:', error);
    faltantesLista.value = [];
  } finally {
    loadingFaltantes.value = false;
  }
};

// Alteração direta de status pela DIVGP em uma escala da fila de aprovação DIVGP
const onAlterarStatusRowDivgp = async (
  item: DivgpEscalaDetalheItem,
  novoStatus: string,
  selectEl?: HTMLSelectElement
) => {
  if (!item.grade_id || novoStatus === item.grade_status) return;
  let justificativa: string | undefined = undefined;

  if (novoStatus === 'Devolvida') {
    const motivo = prompt(`Informe a justificativa obrigatória para devolver a escala de ${item.nome} ao órgão de origem (${item.uorg_nome}):`);
    if (motivo === null) {
      if (selectEl) selectEl.value = item.grade_status;
      return;
    }
    if (motivo.trim().length < 3) {
      alert('É obrigatório informar a justificativa de devolução (mínimo de 3 caracteres).');
      if (selectEl) selectEl.value = item.grade_status;
      return;
    }
    justificativa = motivo.trim();
  } else if (novoStatus === 'Publicada') {
    if (!confirm(`Confirma publicar a escala de ${item.nome}? Atenção: após publicada, o status é definitivo e não poderá mais ser alterado.`)) {
      if (selectEl) selectEl.value = item.grade_status;
      return;
    }
  }

  atualizandoGradeId.value = item.grade_id;
  try {
    await divgpService.alterarStatusGrade(item.grade_id, novoStatus, justificativa);
    selectedGradeIds.value = selectedGradeIds.value.filter(id => id !== item.grade_id);
    await fetchAllData();
  } catch (err: any) {
    if (selectEl) selectEl.value = item.grade_status;
    alert('Erro ao atualizar status da escala: ' + (err.response?.data?.detail || err.message));
  } finally {
    atualizandoGradeId.value = null;
  }
};

// Alteração de status em lote no Portal DIVGP para as escalas selecionadas
const aplicarStatusLoteDivgp = async () => {
  if (selectedGradeIds.value.length === 0) return;
  const novoStatus = batchStatusTarget.value;
  let justificativa: string | undefined = undefined;

  if (novoStatus === 'Devolvida') {
    const motivo = prompt(`Informe a justificativa obrigatória para devolver ${selectedGradeIds.value.length} escala(s) ao órgão de origem para ajustes:`);
    if (motivo === null) return;
    if (motivo.trim().length < 3) {
      alert('É obrigatório informar a justificativa de devolução (mínimo de 3 caracteres).');
      return;
    }
    justificativa = motivo.trim();
  } else if (novoStatus === 'Publicada') {
    if (!confirm(`Confirma publicar ${selectedGradeIds.value.length} escala(s) selecionada(s)? Atenção: após publicadas, o status é definitivo e não poderá mais ser alterado.`)) {
      return;
    }
  } else {
    if (!confirm(`Deseja alterar o status de ${selectedGradeIds.value.length} escala(s) selecionada(s) para "${getStatusDisplayLabel(novoStatus)}"?`)) {
      return;
    }
  }

  aplicandoStatusLote.value = true;
  try {
    const res = await divgpService.alterarStatusLote(selectedGradeIds.value, novoStatus, justificativa);
    let msg = res.message || 'Status atualizado com sucesso!';
    if (res.erros && res.erros.length > 0) {
      msg += '\n\nAvisos:\n- ' + res.erros.slice(0, 5).join('\n- ');
    }
    alert(msg);
    selectedGradeIds.value = [];
    await fetchAllData();
  } catch (err: any) {
    alert('Erro ao atualizar status em lote: ' + (err.response?.data?.detail || err.message));
  } finally {
    aplicandoStatusLote.value = false;
  }
};

const showHistoricoDivgpModal = ref(false);
const loadingHistoricoDivgp = ref(false);
const selectedEscalaHistorico = ref<DivgpEscalaDetalheItem | null>(null);
const historicoDivgpLista = ref<GradeMovimentacaoItem[]>([]);

const formatDateTimeBR = (isoStr?: string | null): string => {
  if (!isoStr) return '';
  try {
    const dt = new Date(isoStr);
    if (isNaN(dt.getTime())) return String(isoStr);
    return dt.toLocaleString('pt-BR', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  } catch {
    return String(isoStr);
  }
};

const openHistoricoEscalaDivgp = async (item: DivgpEscalaDetalheItem) => {
  if (!item.grade_id) return;
  selectedEscalaHistorico.value = item;
  historicoDivgpLista.value = [];
  showHistoricoDivgpModal.value = true;
  loadingHistoricoDivgp.value = true;
  try {
    historicoDivgpLista.value = await gradeService.getHistoricoGrade(item.grade_id);
  } catch (e) {
    console.error('Erro ao carregar histórico:', e);
  } finally {
    loadingHistoricoDivgp.value = false;
  }
};

// Publicação e Republicação Independente por Unidade + Histórico de Versões Publicadas
const showPublicarUnidadeModal = ref(false);
const publicarTargetUnidade = ref<DivgpUnidadeStatusItem | null>(null);
const loadingResumoPubUnidade = ref(false);
const resumoPubUnidade = ref<ResumoLoteUnidade | null>(null);
const pubUnidadeForcarIncompleto = ref(false);
const pubUnidadeMotivo = ref('');
const publicarUnidadeError = ref('');
const publicandoUnidade = ref(false);

const openPublicarUnidadeModal = async (u: DivgpUnidadeStatusItem) => {
  const targetId = u.uorg_id || u.unidade_id;
  publicarTargetUnidade.value = u;
  publicarUnidadeError.value = '';
  pubUnidadeForcarIncompleto.value = false;
  pubUnidadeMotivo.value = '';
  resumoPubUnidade.value = null;
  showPublicarUnidadeModal.value = true;
  loadingResumoPubUnidade.value = true;
  try {
    resumoPubUnidade.value = await gradeService.getResumoLote(targetId, selectedMes.value, selectedAno.value);
  } catch (err: any) {
    publicarUnidadeError.value = err.response?.data?.detail || 'Erro ao carregar diagnóstico da unidade.';
  } finally {
    loadingResumoPubUnidade.value = false;
  }
};

const confirmarPublicacaoUnidadeIndividual = async () => {
  if (!publicarTargetUnidade.value) return;
  const targetId = publicarTargetUnidade.value.uorg_id || publicarTargetUnidade.value.unidade_id;
  publicandoUnidade.value = true;
  publicarUnidadeError.value = '';
  try {
    const res = await divgpService.publicarUnidadeIndividual(targetId, selectedMes.value, selectedAno.value, {
      forcar_envio_incompleto: pubUnidadeForcarIncompleto.value,
      motivo_republicacao: pubUnidadeMotivo.value.trim() || undefined
    });
    showPublicarUnidadeModal.value = false;
    alert(res.message || 'Unidade publicada com sucesso!');
    await fetchAllData();
  } catch (err: any) {
    publicarUnidadeError.value = err.response?.data?.detail || err.message || 'Erro ao publicar unidade.';
  } finally {
    publicandoUnidade.value = false;
  }
};

onMounted(async () => {
  await Promise.all([
    fetchAuxiliary(),
    fetchAllData()
  ]);
});
</script>
