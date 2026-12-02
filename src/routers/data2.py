"""HTTP routes for the gaokao_data2 read-only catalog."""
from fastapi import APIRouter, Query
from src.crud import data2_queries as queries
from src.crud import fujian_admissions as fujian

router = APIRouter(prefix="/api/data2", tags=["gaokao-data2-trial"])
router.add_api_route("/admissions", queries.admissions, methods=["GET"])
router.add_api_route("/score-rank/options", queries.score_rank_options, methods=["GET"])
router.add_api_route("/score-rank", queries.score_rank, methods=["GET"])
router.add_api_route("/score-rank/table", queries.score_rank_table, methods=["GET"])
router.add_api_route("/score-rank/chart", queries.score_rank_chart, methods=["GET"])
router.add_api_route("/schools", queries.schools, methods=["GET"])
router.add_api_route("/specials/opening-counts", queries.special_opening_counts, methods=["GET"])
router.add_api_route("/specials", queries.specials, methods=["GET"])
router.add_api_route("/dictionaries", queries.dictionaries, methods=["GET"])
router.add_api_route("/schools/{school_id}", queries.school_detail, methods=["GET"])
router.add_api_route("/groups", queries.groups, methods=["GET"])


@router.get('/fujian/plan-members')
def fujian_plan_members(track: str = Query(pattern='^(物理|历史)$'),
                        school_code: str = Query(pattern=r'^\d{4}$'),
                        group_code: str = Query(pattern=r'^\d{3}$'),
                        limit: int = Query(100, ge=1, le=100),
                        offset: int = Query(0, ge=0, le=1000)):
    return fujian.plan_members(track, school_code, group_code, limit, offset)


@router.get('/fujian/professional-admissions')
def fujian_professional(year: int = Query(ge=2024, le=2026),
                        school: str = Query('', max_length=100), major: str = Query('', max_length=100),
                        track: str = Query('', pattern='^(|物理|历史)$'),
                        limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=100000)):
    return fujian.professional(year, school, major, track, limit, offset)
