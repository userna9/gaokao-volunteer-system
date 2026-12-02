<script setup lang="ts">
import TeamLanyardRail from './TeamLanyardRail.vue'
import type { LanyardMember } from './useLanyardRail'
defineEmits<{ home: [] }>()

interface MentorItem {
  id: string
  name: string
  focus: string
  price: number
  image: string
  position: string
  imageNote?: string
  tags: string[]
  description: string
}

const pillars = [
  {
    step: '01',
    title: '成绩与位次精准定位',
    desc: '结合一分一段与历年录取波动，科学框定冲、稳、保目标区间。',
  },
  {
    step: '02',
    title: '专业路径与长远规划',
    desc: '横向对比相近专业的课程体系、深造出口与个人兴趣优势。',
  },
  {
    step: '03',
    title: '招生章程与细节复核',
    desc: '逐项核验选科要求、单科限制、办学地点与家庭预算共识。',
  },
]

const mentors: MentorItem[] = [
  {
    id: '01',
    name: '杨老师',
    focus: '位次定位与院校筛选',
    price: 666,
    image: '/images/mentors/mentor-01.webp',
    position: '50% 50%',
    tags: ['院校定位', '志愿梯度'],
    description:
      '熟悉历年录取分数与位次的对照方法，善于从录取波动中梳理院校选择范围。围绕考生的成绩与报考意向，细致分析冲、稳、保梯度，让每一档选择都有清晰依据。',
  },
  {
    id: '02',
    name: '倪老师',
    focus: '专业选择与生涯规划',
    price: 777,
    image: '/images/mentors/mentor-02.webp',
    position: '50% 13%',
    tags: ['专业比较', '兴趣规划'],
    description:
      '擅长把专业课程、培养方向与学生的兴趣优势联系起来，深入比较相近专业的差异。咨询注重倾听与沟通，结合未来升学和发展方向，帮助考生理清适合自己的专业路径。',
  },
  {
    id: '03',
    name: '潘老师',
    focus: '选科匹配与方案复核',
    price: 888,
    image: '/images/mentors/mentor-03.webp',
    position: '50% 26%',
    tags: ['选科匹配', '细节复核'],
    description:
      '熟悉院校专业组、选科要求与招生章程的查阅要点，重视志愿方案中的细节核对。从专业限制、校区到学费逐项梳理，协助考生检查报考条件与志愿顺序，减少信息遗漏。',
  },
  {
    id: '04',
    name: '罗老师',
    focus: '综合方案与家庭沟通',
    price: 999,
    image: '/images/mentors/mentor-04.webp',
    position: '50% 65%',
    imageNote: 'AI生成图片',
    tags: ['综合规划', '方案比较'],
    description:
      '善于统筹院校层次、专业偏好、城市选择与家庭预算，形成便于讨论的志愿方案。通过多轮思路梳理与备选比较，把不同选择的取舍讲清楚，帮助考生与家长达成一致。',
  },
]
const lanyardMembers: LanyardMember[] = mentors.map(mentor => ({
  id: mentor.id,
  name: mentor.name,
  role: mentor.focus,
  image: mentor.image,
  position: mentor.position,
  imageNote: mentor.imageNote,
  price: mentor.price,
  tags: mentor.tags,
  bio: mentor.description,
  summary: mentor.description.split('。')[0] + '。',
}))
</script>

<template>
  <section class="mentor-editorial" aria-label="志愿咨询老师">
    <TeamLanyardRail :items="lanyardMembers" />

    <!-- 咨询方法论导览 -->
    <div class="mentor-pillars" aria-label="咨询服务流程">
      <div v-for="item in pillars" :key="item.step" class="pillar-card">
        <span class="pillar-step">{{ item.step }}</span>
        <div class="pillar-copy">
          <strong>{{ item.title }}</strong>
          <p>{{ item.desc }}</p>
        </div>
      </div>
    </div>

    <div class="ds-notice mentor-disclaimer">
      <svg viewBox="0 0 20 20" aria-hidden="true">
        <circle cx="10" cy="10" r="8" />
        <path d="M10 6.5v4M10 13.5h.01" />
      </svg>
      <span>老师简介为页面展示稿，具体服务细则待补充，线上预约与联系功能暂未开放。在咨询前，建议先通过本站「一分一段」与「历年录取」整理候选院校清单。</span>
    </div>
  </section>
</template>

<style scoped>
.mentor-editorial {
  display: flex;
  flex-direction: column;
  gap: 28px;
}

.mentor-pillars {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.pillar-card {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 20px 22px;
  background: #FFFFFF;
  border: 1px solid #E7E3DA;
  border-radius: var(--ds-r-md);
  box-shadow: 0 4px 16px rgba(28, 25, 23, 0.035);
}

.pillar-step {
  display: inline-grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border-radius: 10px;
  background: #F4F1EA;
  color: #786B59;
  font-size: 12px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.pillar-copy strong {
  display: block;
  font-size: 15px;
  font-weight: 700;
  color: var(--ds-ink);
  margin-bottom: 4px;
}

.pillar-copy p {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--ds-ink-3);
}

.mentor-disclaimer {
  background: #FFFFFF;
  border-color: #E7E3DA;
  color: var(--ds-ink-3);
}

.mentor-disclaimer svg {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
  margin-top: 2px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
}

@media (max-width: 1140px) {
  .mentor-pillars { grid-template-columns: 1fr; }
}
</style>
