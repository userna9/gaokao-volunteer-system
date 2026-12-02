<script setup lang="ts">
import { barcode, hash, useLanyardRail, type LanyardMember } from './useLanyardRail'

const props = defineProps<{ items: LanyardMember[] }>()
const { stageRef, size, geo: g, active, flipped, person, focusIndex, onPointerMove, onPointerDown, finishPointer, onKeyDown, onClick, onFocus, onLeave, setActive } = useLanyardRail(props.items)
const tones = ['#4e83b6', '#b57b64', '#648875', '#8271aa']
const codes = props.items.map(item => ({ ...barcode(hash(item.id + item.name)), digits: 'HXZY ' + item.id.padStart(4, '0') }))
const px = (n: number) => `${n}px`
</script>

<template>
  <section class="lanyard-directory" aria-label="志愿规划老师工牌">
    <div class="lanyard-intro">
      <h2>认识你的志愿规划老师</h2>
      <p id="lanyard-hint">拨动工牌，认识老师 · 点击翻面，查看介绍 · 下拉后松手，试试回弹</p>
    </div>

    <div ref="stageRef" class="lanyard-stage" role="group" aria-label="老师工牌展示架"
      :data-mode="size.carousel ? 'carousel' : 'rail'"
      :style="{ height: px(g.height + g.maxStretch + 12) }"
      @pointermove="onPointerMove" @pointerdown="onPointerDown"
      @pointerup="finishPointer($event, false)" @pointercancel="finishPointer($event, true)"
      @pointerleave="onLeave" @keydown="onKeyDown">
      <div class="lanyard-rail" aria-hidden="true" :style="{ top: px(g.railY - g.railR), height: px(g.railR * 2) }">
        <span v-for="side in ['left','right']" :key="side" class="rail-mount" :class="side"></span>
      </div>

      <div v-for="(member, i) in items" :key="member.id" :data-lanyard="i" class="lanyard-slot"
        :style="{ width: px(g.W), height: px(g.height), fontSize: px(g.W / 11.2), '--lanyard-color': tones[i % tones.length], zIndex: flipped === i ? 40 : active === i ? 30 : 10 + i }">
        <span class="lanyard-ring" aria-hidden="true" :style="{ left: px(g.W / 2 - 4.5 * g.u), top: px(g.railY - g.ring), width: px(9 * g.u), height: px(g.ring * 2) }"></span>
        <span data-swing class="lanyard-swing" :style="{ transformOrigin: `${g.W / 2}px ${g.pivotY}px` }">
          <span data-strap class="lanyard-hardware" aria-hidden="true">
            <span class="lanyard-ribbon" :style="{ left: px(g.W / 2 - g.strapW / 2), top: px(g.pivotY - 2), width: px(g.strapW), height: px((g.straps[i] || 0) + 2) }"></span>
            <span class="lanyard-crimp metal" :style="{ left: px(g.W / 2 - g.strapW / 2 - 1.5), top: px(g.pivotY + (g.straps[i] || 0) - g.crimp * .4), width: px(g.strapW + 3), height: px(g.crimp) }"></span>
            <span class="lanyard-reel" :style="{ left: px(g.W / 2 - g.reel / 2), top: px(g.reelTops[i] || 0), width: px(g.reel), height: px(g.reel) }"><span class="metal"></span></span>
            <span data-cord class="lanyard-cord" :style="{ left: px(g.W / 2 - .75), top: px((g.reelTops[i] || 0) + g.reel * .82), height: px(g.cordRest) }"></span>
          </span>
          <span data-hang class="lanyard-hang" :style="{ top: px(g.clipTops[i] || 0), width: px(g.W), height: px((g.cardTops[i] || 0) - (g.clipTops[i] || 0) + g.H) }">
            <span class="lanyard-shadow-wrap" aria-hidden="true" :style="{ top: px((g.cardTops[i] || 0) - (g.clipTops[i] || 0)), height: px(g.H) }"><span data-shadow class="lanyard-shadow"></span></span>
            <button type="button" :data-badge="i" :data-flipped="flipped === i" class="lanyard-badge"
              :style="{ top: px((g.cardTops[i] || 0) - (g.clipTops[i] || 0)), width: px(g.W), height: px(g.H) }"
              :tabindex="i === (active ?? focusIndex) ? 0 : -1" :aria-pressed="flipped === i"
              :aria-label="member.name + '，' + member.role + '，点击翻面'" aria-describedby="lanyard-hint"
              @focus="onFocus(i)" @click="onClick($event, i)">
              <span data-flip class="lanyard-flip">
                <span data-face="front" class="badge-face badge-front" :aria-hidden="flipped === i">
                  <span class="badge-band" aria-hidden="true"></span><span class="badge-hole" aria-hidden="true"></span>
                  <span class="badge-portrait"><img :src="member.image" :style="{ objectPosition: member.position || '50% 35%' }" alt="" draggable="false" decoding="async" /></span>
                  <span class="badge-name">{{ member.name }}</span>
                  <span class="badge-role">{{ member.role }}</span>
                  <span class="badge-team">海峡志愿 · 升学规划</span>
                  <span v-if="member.imageNote" class="badge-image-note">{{ member.imageNote }}</span>
                  <span class="badge-code" aria-hidden="true"><svg :viewBox="`0 0 ${codes[i]!.width} 20`" preserveAspectRatio="none"><path :d="codes[i]!.d" fill="currentColor"/></svg><span>{{ codes[i]!.digits }}</span></span>
                  <span class="badge-shine" aria-hidden="true"></span><span class="badge-shade" aria-hidden="true"></span>
                </span>
                <span data-face="back" class="badge-face badge-back" :aria-hidden="flipped !== i">
                  <span class="badge-band" aria-hidden="true"></span><span class="badge-hole" aria-hidden="true"></span>
                  <span class="badge-back-name">{{ member.name }}</span>
                  <span class="badge-back-role">{{ member.role }}</span>
                  <span class="badge-bio">{{ member.summary }}</span>
                  <span class="badge-tags"><span v-for="tag in member.tags" :key="tag">{{ tag }}</span></span>
                  <span class="badge-reference">咨询参考价 <strong>¥{{ member.price }}</strong></span>
                  <span class="badge-back-foot">海峡志愿<span>再点一下，返回正面</span></span>
                  <span class="badge-shine" aria-hidden="true"></span><span class="badge-shade" aria-hidden="true"></span>
                </span>
              </span>
            </button>
            <span class="lanyard-clip" aria-hidden="true" :style="{ left: px(g.W / 2 - g.clipW / 2), width: px(g.clipW), height: px(g.clipH + 10 * g.u) }"><span class="clip-neck metal"></span><span class="clip-head metal"></span></span>
          </span>
        </span>
      </div>
    </div>

    <div v-if="size.carousel" class="lanyard-controls" role="group" aria-label="切换咨询老师">
      <button v-for="(member, i) in items" :key="member.id" type="button" :aria-label="'查看' + member.name" :aria-current="(active ?? 0) === i ? 'true' : undefined" @click="setActive(i)"><span></span></button>
    </div>
    <p class="lanyard-caption">{{ size.carousel ? '左右滑动切换老师，点击工牌查看背面' : '拖动工牌，或用方向键切换，Enter 翻面，Esc 返回' }}</p>

    <div class="lanyard-profile" aria-live="polite" aria-atomic="true">
      <div class="profile-copy">
        <div class="profile-heading"><h3>{{ person.name }}</h3><span>{{ person.role }}</span></div>
        <p>{{ person.bio }}</p>
      </div>
      <div class="profile-action"><span>咨询参考价 <strong>¥{{ person.price }}</strong></span><button type="button" disabled title="预约与联系功能暂未开放">预约暂未开放</button></div>
    </div>
  </section>
</template>

<style scoped>
.lanyard-directory { position: relative; isolation: isolate; width: 100%; padding: 38px 28px 28px; border-radius: 28px; border: 1px solid #e1e7ee; background: #fafbfd; color: #22364c; overflow: hidden; }
.lanyard-directory::before { content: ''; position: absolute; z-index: -1; inset: 80px 0 140px; pointer-events: none; background: radial-gradient(#94a5b936 1px, transparent 1.3px) 0 0 / 18px 18px; mask-image: radial-gradient(ellipse, #000 20%, transparent 70%); }
.lanyard-intro { text-align: center; position: relative; z-index: 45; }
.lanyard-intro h2 { margin: 0; font-size: clamp(23px,2vw,30px); font-weight: 600; letter-spacing: -.04em; color: #22364c; }
.lanyard-intro p { margin: 12px 0 0; font-size: 13px; line-height: 1.7; color: #768394; }
.lanyard-stage { position: relative; width: min(1160px,100%); margin: 36px auto 0; touch-action: pan-y; user-select: none; -webkit-user-select: none; overflow-x: clip; }
.lanyard-rail { position: absolute; left: 0; right: 0; z-index: 0; border-radius: 99px; pointer-events: none; background: linear-gradient(#c4cbd2 0%,#fff 20%,#aab2bc 40%,#657383 64%,#424d5a 100%); box-shadow: 0 9px 7px #24374f1f, inset 0 1px 0 #fff; }
.rail-mount { position: absolute; top: 50%; transform: translateY(-50%); width: 15px; height: 30px; border-radius: 3px; background: linear-gradient(90deg,#e0e5eb,#9aa4af 50%,#5e6a77); box-shadow: 0 3px 6px #25394c29; }
.rail-mount.left { left: 6px; }.rail-mount.right { right: 6px; }
.rail-mount::before,.rail-mount::after { content: ''; position: absolute; left: 6px; width: 3px; height: 3px; border-radius: 50%; background: #5d6874; box-shadow: 0 1px 1px #fff8; }
.rail-mount::before { top: 4px; }.rail-mount::after { bottom: 4px; }
.lanyard-slot { position: absolute; left: 0; top: 0; pointer-events: none; color: var(--lanyard-color); }
.lanyard-ring { position: absolute; border-radius: 50%; border: 2px solid #c1c8d0; box-shadow: inset 1px 0 0 #0004,1px 1px 2px #0003; }
.lanyard-swing,.lanyard-hardware { position: absolute; display: block; inset: 0; }
.lanyard-ribbon { position: absolute; box-shadow: 3px 3px 3px #17233129; background: repeating-linear-gradient(135deg,#ffffff29 0 1px,transparent 1px 3px),repeating-linear-gradient(45deg,#0002 0 1px,transparent 1px 3px),linear-gradient(90deg,color-mix(in oklab,currentColor 68%,black),currentColor 16%,color-mix(in oklab,currentColor 86%,white) 48%,currentColor 80%,color-mix(in oklab,currentColor 66%,black)); }
.lanyard-ribbon::after { content: ''; position: absolute; inset: 0 2px; border-inline: 1px dashed #ffffff59; }
.metal { background: linear-gradient(90deg,#5e6977,#e0e4e9 38%,#8d98a4 70%,#56616f); }
.lanyard-crimp { position: absolute; border-radius: 2px; box-shadow: 0 1px 2px #0005; }
.lanyard-reel { position: absolute; border-radius: 50%; background: radial-gradient(circle at 34% 30%,#6d7c8d,#23364a 58%,#172635); box-shadow: inset 0 -1px 2px #0006,0 2px 3px #0004; }
.lanyard-reel::after { content: ''; position: absolute; inset: 14%; border-radius: 50%; border: 1px solid #ffffff33; }
.lanyard-reel > span { position: absolute; inset: 34%; border-radius: 50%; }
.lanyard-cord { position: absolute; width: 1.5px; background: #5a6979; transform-origin: 50% 0; }
.lanyard-hang { position: absolute; display: block; left: 0; transform-origin: 50% 0; }
.lanyard-shadow-wrap { position: absolute; left: 0; width: 100%; filter: blur(9px); }
.lanyard-shadow { position: absolute; display: block; inset: 0; border-radius: 15px; background: #192a403b; }
.lanyard-badge { position: absolute; left: 0; display: block; pointer-events: auto; cursor: grab; padding: 0; border: 0; border-radius: .85em; background: transparent; color: #1f2c3e; text-align: left; font: inherit; line-height: 1.3; -webkit-tap-highlight-color: transparent; }
.lanyard-badge { touch-action: none; }
.lanyard-badge:active { cursor: grabbing; }.lanyard-badge:focus-visible { outline: 3px solid #438bde; outline-offset: 6px; }
.lanyard-flip { position: absolute; display: block; inset: 0; transform-style: preserve-3d; }
.badge-face { position: absolute; display: flex; inset: 0; flex-direction: column; overflow: hidden; border-radius: .85em; border: 1px solid #d4dce5; background: #fff; color: #1f2c3e; backface-visibility: hidden; -webkit-backface-visibility: hidden; }
.badge-front { align-items: center; padding: 0 .8em .7em; transform: translateZ(1px); }.badge-back { padding: 2.6em .85em .8em; transform: rotateY(180deg) translateZ(1px); }
.badge-band { position: absolute; inset: 0 0 auto; height: 4.3em; color: var(--lanyard-color); background: repeating-linear-gradient(135deg,transparent 0 .45em,#ffffff1a .45em .56em),linear-gradient(180deg,color-mix(in oklab,currentColor 80%,white),currentColor 72%,color-mix(in oklab,currentColor 86%,black)); border-bottom: 1px solid #0002; }.badge-back .badge-band { height: 2.15em; }
.badge-hole { position: absolute; z-index: 2; left: 50%; top: .72em; width: 2.7em; height: .56em; border-radius: 99px; transform: translateX(-50%); background: #f5f7fa; box-shadow: inset 0 .09em .2em #0009,0 .05em 0 #fff5; }
.badge-portrait { position: relative; display: block; width: 5.3em; height: 5.3em; flex-shrink: 0; border-radius: 50%; padding: .2em; background: #fff; margin-top: 2.05em; box-shadow: 0 .15em .5em #172b4238; }
.badge-portrait img { display: block; width: 100%; height: 100%; border-radius: 50%; background: #e8edf3; object-fit: cover; pointer-events: none; }
.badge-name { display: block; margin-top: .55em; width: 100%; text-align: center; font-size: 1.08em; font-weight: 650; letter-spacing: -.025em; }
.badge-role { display: block; width: 100%; margin-top: .25em; text-align: center; font-size: .72em; color: #6a7889; }
.badge-team { display: block; margin-top: .65em; text-align: center; font-size: .59em; color: #8994a2; letter-spacing: .12em; }
.badge-image-note { margin-top: .4em; font-size: .48em; color: #8994a2; }
.badge-code { display: block; margin-top: auto; width: 100%; padding-top: .5em; border-top: 1px dashed #d6dfe9; color: #344155; }
.badge-code svg { display: block; width: 100%; height: 1.6em; opacity: .85; }.badge-code > span { display: block; margin-top: .25em; font-size: .52em; letter-spacing: .28em; text-align: center; color: #7c8898; }
.badge-back-name { font-size: 1em; font-weight: 650; }.badge-back-role { margin-top: .15em; font-size: .68em; color: #718094; }.badge-bio { margin-top: 1em; font-size: .72em; line-height: 1.6; }
.badge-tags { display: flex; flex-wrap: wrap; gap: .3em; margin-top: auto; padding-top: .6em; }.badge-tags > span { font-size: .56em; color: #6d7d8e; padding: .2em .6em; border: 1px solid #dde5ee; background: #f6f8fb; border-radius: 999px; }
.badge-reference { margin-top: 1em; font-size: .6em; color: #7a8797; }.badge-reference strong { margin-left: .3em; font-size: 1.5em; color: #2b4057; font-variant-numeric: tabular-nums; }
.badge-back-foot { margin-top: .9em; padding-top: .6em; border-top: 1px dashed #d6dfe9; font-size: .58em; color: #6d7d8e; }.badge-back-foot span { display: block; margin-top: .3em; font-size: .85em; color: #98a1ad; }
.badge-shine { position: absolute; pointer-events: none; top: 0; bottom: 0; left: -50%; width: 200%; opacity: .7; background: linear-gradient(100deg,transparent 40%,#ffffff42 48%,#ffffff14 52%,transparent 58%); transform: translateX(var(--gx,0%)); }
.badge-shade { position: absolute; pointer-events: none; inset: 0; background: #000; opacity: var(--shade,0); }
.lanyard-clip { position: absolute; display: block; top: 0; pointer-events: none; }.clip-neck { position: absolute; left: 29%; top: 28%; width: 42%; height: 70%; border-radius: 0 0 3px 3px; }.clip-head { position: absolute; inset: 0 0 40%; clip-path: polygon(24% 0,76% 0,100% 72%,94% 100%,6% 100%,0 72%); }.clip-head::after { content: ''; position: absolute; top: 3px; left: 43%; width: 14%; aspect-ratio: 1; border-radius: 50%; background: #4a5665; box-shadow: inset 0 1px 1px #0009; }
.lanyard-controls { position: relative; z-index: 50; display: flex; justify-content: center; gap: 2px; margin-top: -26px; }.lanyard-controls button { display: grid; place-items: center; width: 38px; height: 32px; border: 0; background: transparent; cursor: pointer; }.lanyard-controls button span { width: 6px; height: 6px; background: #bac6d4; border-radius: 99px; transition: width .25s,background .25s; }.lanyard-controls button[aria-current] span { width: 24px; background: #4279ae; }.lanyard-controls button:focus-visible { outline: 2px solid #438bde; border-radius: 6px; }
.lanyard-caption { margin: -10px 0 28px; font-size: 12px; line-height: 1.6; color: #8994a2; text-align: center; }
.lanyard-profile { display: flex; justify-content: space-between; align-items: center; gap: 32px; padding: 26px 28px; background: #fff; border: 1px solid #e5ebf2; border-radius: 18px; }
.profile-copy { flex: 1; max-width: 760px; }.profile-heading { display: flex; gap: 14px; align-items: baseline; flex-wrap: wrap; }.profile-heading h3 { margin: 0; font-size: 20px; font-weight: 650; color: #22364c; }.profile-heading > span { font-size: 13px; color: #5480a7; }.profile-copy p { min-height: 3.6em; margin: 12px 0 0; color: #708196; font-size: 13px; line-height: 1.8; }.profile-action { display: flex; flex-direction: column; gap: 12px; align-items: flex-end; flex-shrink: 0; }.profile-action > span { font-size: 12px; color: #7b8a9b; }.profile-action strong { margin-left: 10px; font-size: 24px; color: #2e4a67; font-variant-numeric: tabular-nums; }.profile-action button { padding: 9px 17px; background: #f3f6fa; color: #8997a8; border: 1px solid #e1e8f0; border-radius: 99px; font: inherit; font-size: 12px; cursor: not-allowed; }
@media(max-width:600px) { .lanyard-directory { padding: 28px 12px 16px; border-radius: 22px; }.lanyard-intro h2 { font-size: 21px; }.lanyard-intro p { max-width: 24em; margin-inline: auto; font-size: 12px; }.lanyard-stage { margin-top: 28px; }.lanyard-profile { padding: 20px; flex-direction: column; gap: 18px; align-items: stretch; }.profile-copy p { min-height: 0; }.profile-action { flex-direction: row; justify-content: space-between; align-items: center; }.profile-heading { gap: 4px; flex-direction: column; }.lanyard-caption { margin: 4px 4px 22px; font-size: 11px; } }
@media(prefers-reduced-motion:reduce) { .lanyard-controls button span { transition: none; } }
</style>
