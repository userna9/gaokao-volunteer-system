"""HTTP routes for historical admission references."""
from fastapi import APIRouter
from src.services.recommendations import options, recommend

router = APIRouter(prefix='/api/recommendations', tags=['historical-recommendations'])
router.add_api_route('/options', options, methods=['GET'])
router.add_api_route('', recommend, methods=['POST'])
