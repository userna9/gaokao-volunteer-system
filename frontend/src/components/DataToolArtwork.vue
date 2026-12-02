<script setup lang="ts">
defineProps<{ visual: string }>()
</script>

<template>
  <div class="data-art" aria-hidden="true">
    <svg viewBox="0 0 360 196" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="data-art-blue" x1="30" y1="15" x2="290" y2="190" gradientUnits="userSpaceOnUse">
          <stop stop-color="#7dbbfa"/><stop offset="1" stop-color="#285fb9"/>
        </linearGradient>
        <linearGradient id="data-art-glass" x1="0" y1="0" x2="200" y2="180" gradientUnits="userSpaceOnUse">
          <stop stop-color="white" stop-opacity=".94"/><stop offset="1" stop-color="#dceeff" stop-opacity=".75"/>
        </linearGradient>
      </defs>
      <circle cx="183" cy="99" r="85" stroke="#a9c8e7" stroke-opacity=".55"/>
      <circle cx="183" cy="99" r="67" stroke="white" stroke-opacity=".7"/>
      <circle cx="103" cy="48" r="4" fill="#7eb9ef"/>
      <circle cx="267" cy="152" r="3" fill="#6e9bd6"/>
      <g v-if="visual === 'admissions'">
        <rect x="78" y="28" width="186" height="137" rx="17" fill="url(#data-art-glass)" stroke="white"/>
        <rect x="95" y="45" width="62" height="7" rx="3.5" fill="#4d84bd" opacity=".75"/>
        <path d="M95 66H246M95 91H246M95 116H246M95 141H246" stroke="#c4d9ed"/>
        <path d="M149 66V150M199 66V150" stroke="#d2e1ee"/>
        <rect x="95" y="74" width="36" height="7" rx="3.5" fill="#a9c5df"/><rect x="164" y="74" width="18" height="7" rx="3.5" fill="#89b0db"/><rect x="214" y="74" width="24" height="7" rx="3.5" fill="#89b0db"/>
        <rect x="95" y="99" width="29" height="7" rx="3.5" fill="#a9c5df"/><rect x="164" y="99" width="18" height="7" rx="3.5" fill="#89b0db"/><rect x="214" y="99" width="24" height="7" rx="3.5" fill="#89b0db"/>
        <rect x="95" y="124" width="36" height="7" rx="3.5" fill="#a9c5df"/><rect x="164" y="124" width="18" height="7" rx="3.5" fill="#89b0db"/><rect x="214" y="124" width="24" height="7" rx="3.5" fill="#89b0db"/>
        <circle cx="259" cy="139" r="29" fill="url(#data-art-blue)"/><path d="M246 139l8 8 17-18" stroke="white" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      </g>
      <g v-else-if="visual === 'score-rank'">
        <rect x="65" y="31" width="226" height="135" rx="18" fill="url(#data-art-glass)" stroke="white"/>
        <path d="M91 137H265M91 108H265M91 79H265" stroke="#cadae9"/>
        <path d="M104 137v-22m23 22V96m23 41V73m23 64V91m23 46V64m23 73V83m23 54V53" stroke="url(#data-art-blue)" stroke-width="12" stroke-linecap="round" opacity=".72"/>
        <path d="M99 121c27-10 39-17 59-25s45-13 88-51" stroke="#3288c8" stroke-width="3" stroke-linecap="round"/>
        <circle cx="196" cy="77" r="8" fill="white" stroke="#3288c8" stroke-width="3"/>
      </g>
      <g v-else-if="visual === 'groups'">
        <path d="M111 98h43m49 0h47M180 74V51m0 72v23" stroke="#7fa8d2" stroke-width="2.5" stroke-linecap="round"/>
        <rect x="52" y="71" width="72" height="54" rx="15" fill="url(#data-art-glass)" stroke="white"/>
        <rect x="143" y="61" width="74" height="74" rx="22" fill="url(#data-art-blue)"/>
        <rect x="236" y="71" width="72" height="54" rx="15" fill="url(#data-art-glass)" stroke="white"/>
        <circle cx="180" cy="38" r="14" fill="#dceeff" stroke="white"/><circle cx="180" cy="158" r="14" fill="#dceeff" stroke="white"/>
        <path d="M165 98h30m-15-15v30" stroke="white" stroke-width="3" stroke-linecap="round"/>
        <path d="M72 89h32M72 99h22M72 109h27M256 89h32M256 99h22M256 109h27" stroke="#8cafd0" stroke-width="4" stroke-linecap="round"/>
      </g>
      <g v-else-if="visual === 'plan'">
        <rect x="68" y="36" width="222" height="126" rx="19" fill="url(#data-art-glass)" stroke="white"/>
        <path d="M91 132c29-6 42-21 67-33 24-12 46-16 68-26 15-7 25-15 40-27" stroke="#81aedd" stroke-width="3" stroke-linecap="round"/>
        <path d="M91 132c29-6 42-21 67-33 24-12 46-16 68-26 15-7 25-15 40-27" stroke="white" stroke-width="8" stroke-linecap="round" opacity=".25"/>
        <circle cx="112" cy="126" r="12" fill="#95c4ed" stroke="white" stroke-width="4"/><circle cx="177" cy="91" r="12" fill="#649ee0" stroke="white" stroke-width="4"/><circle cx="249" cy="61" r="12" fill="#3475c7" stroke="white" stroke-width="4"/>
        <path d="M103 145h18m47-36h18m54-30h18" stroke="#a8c4de" stroke-width="4" stroke-linecap="round"/>
      </g>
      <g v-else>
        <rect x="82" y="32" width="184" height="130" rx="18" fill="url(#data-art-glass)" stroke="white"/>
        <path d="M139 33v128" stroke="#c7daeb"/>
        <rect x="96" y="49" width="29" height="20" rx="6" fill="#9dc3e9"/><rect x="96" y="78" width="29" height="20" rx="6" fill="#d1e4f4"/><rect x="96" y="107" width="29" height="20" rx="6" fill="#d1e4f4"/>
        <path d="M156 57h76m-76 17h92m-92 17h75m-75 17h88m-88 17h57" stroke="#9fbfdb" stroke-width="6" stroke-linecap="round"/>
        <rect x="229" y="113" width="58" height="44" rx="12" fill="url(#data-art-blue)"/><path d="M247 130l-5 5 5 5m22-10 5 5-5 5m-7-14-7 18" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.data-art { position:absolute; z-index:1; right:max(4%, calc((100% - 1320px) / 2)); top:50%; width:clamp(250px, 25vw, 360px); transform:translateY(-50%); pointer-events:none; filter:drop-shadow(0 18px 28px rgba(48,89,132,.16)); }
.data-art svg { display:block; width:100%; height:auto; }
@media (max-width: 1050px) { .data-art { width:230px; right:3%; opacity:.85; } }
@media (max-width: 768px) { .data-art { display:none; } }
</style>
