"""HTTP routes for the 冲稳保 plan generator."""
from fastapi import APIRouter

from src.services.plan import PlanRequest, generate_plan

router = APIRouter(prefix='/api/plan', tags=['plan'])


@router.post('')
def plan(req: PlanRequest):
    """生成冲稳保方案（跨年分析 + 方案生成 + 风险审查）。"""
    return generate_plan(req)


@router.get('/schema')
def plan_schema():
    """返回请求参数说明，供前端渲染表单。"""
    all_provinces = [
        '北京', '天津', '河北', '山西', '内蒙古', '辽宁', '吉林', '黑龙江', '上海', '江苏',
        '浙江', '安徽', '福建', '江西', '山东', '河南', '湖北', '湖南', '广东', '广西',
        '海南', '重庆', '四川', '贵州', '云南', '西藏', '陕西', '甘肃', '青海', '宁夏', '新疆',
    ]
    unsupported = ['西藏']
    return {
        'provinces': all_provinces,
        'unsupported': unsupported,
        'tracks': ['物理', '历史', '综合'],
        'electives': ['物理', '化学', '生物', '思想政治', '历史', '地理'],
        'provinces_33': ['北京', '天津', '上海', '浙江', '山东', '海南'],
        'sources': {
            'admission': {'name': '全国录取数据（专业级）', 'provinces': len(all_provinces) - len(unsupported), 'years': '2021–2025'},
            'toudang': {'name': '官方投档线（专业组级）', 'provinces': ['广东', '湖南', '江苏'], 'years': '2024–2026'},
        },
        'defaults': {
            'rush': 6, 'stable': 12, 'safe': 8,
            'history_years': 3, 'max_same_province': 8, 'schemes': 1,
        },
        'tier_rules': {
            '冲': '考生位次 / 历史最低位次 ∈ (1.00, 1.20]',
            '稳': '考生位次 / 历史最低位次 ∈ (0.90, 1.00]',
            '保': '考生位次 / 历史最低位次 ≤ 0.90',
        },
        'years_available': [2021, 2022, 2023, 2024, 2025],
        'notes': {
            '西藏': '该区 2027 年才首次新高考，2021–2026 数据中带位次的不到 20 条，无法做位次比较。',
            '老高考': '2021–2023 年部分省份为文理分科，系统按 batch 前缀把理科映射为物理类、文科映射为历史类。',
        },
        'notice': ('结果基于历史录取位次的比例比较，不是录取概率。'
                   '填报前必须核对当年官方招生计划与章程。'),
    }
