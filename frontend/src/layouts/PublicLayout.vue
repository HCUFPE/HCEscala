<template>
  <div class="min-h-screen flex flex-col bg-slate-50 text-gray-900">
    <!-- Top Institutional Public Header -->
    <header class="bg-paper-sidebar text-white border-b border-blue-900/50 shadow-sm sticky top-0 z-30 print:hidden">
      <div class="max-w-[1600px] mx-auto px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-3">
          <div class="p-2 bg-paper-primary/20 rounded-xl border border-paper-primary/40">
            <CalendarDaysIcon class="h-7 w-7 text-blue-300" />
          </div>
          <div>
            <div class="flex items-center gap-2">
              <span class="text-lg sm:text-xl font-black tracking-tight">HC Escalas</span>
              <span class="text-blue-300 font-light">|</span>
              <span class="text-sm sm:text-base font-bold text-emerald-300">Consulta Pública</span>
            </div>
            <p class="text-[11px] text-blue-200 font-medium">
              Hospital das Clínicas da UFPE / EBSERH · Divisão de Gestão de Pessoas (DIVGP)
            </p>
          </div>
        </div>

        <div class="flex items-center gap-2.5">
          <span class="hidden sm:inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/20 text-emerald-200 border border-emerald-400/30">
            <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
            <span>Acesso Público · Somente Escalas Publicadas</span>
          </span>
          <router-link
            v-if="authStore.isAuthenticated"
            to="/grade"
            class="px-3.5 py-1.5 bg-white/15 hover:bg-white/25 text-white rounded-lg text-xs font-bold transition-colors border border-white/20"
          >
            Painel de Gestão &rarr;
          </router-link>
          <router-link
            v-else
            to="/login"
            class="px-3.5 py-1.5 bg-paper-primary hover:bg-paper-primary-hover text-white rounded-lg text-xs font-bold transition-colors shadow-xs"
          >
            Acesso Gestor (Login)
          </router-link>
        </div>
      </div>
    </header>

    <!-- Main Public Content -->
    <main class="flex-1 max-w-[1600px] w-full mx-auto px-4 sm:px-6 py-6">
      <slot />
    </main>

    <!-- Institutional Footer -->
    <footer class="bg-white border-t border-gray-200 py-3 px-6 text-xs text-gray-500 print:hidden">
      <div class="max-w-[1600px] mx-auto flex flex-wrap items-center justify-between gap-2">
        <span>Hospital das Clínicas da UFPE — Filial EBSERH · Sistema Oficial de Gestão e Consulta Pública de Escalas</span>
        <span class="font-mono font-semibold text-gray-600">HC Escalas v{{ APP_VERSION }}</span>
      </div>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { CalendarDaysIcon } from '@heroicons/vue/24/outline';
import { useAuthStore } from '../stores/auth';
import { APP_VERSION } from '../config/version';

const authStore = useAuthStore();
</script>

