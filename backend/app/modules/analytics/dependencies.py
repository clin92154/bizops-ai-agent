from fastapi import Depends
from app.core.database import get_engine
from .repository import AnalyticsRepository
from .service import AnalyticsService


def get_analytics_repository():
    return AnalyticsRepository(get_engine("reader"))


def get_analytics_service(repo=Depends(get_analytics_repository)):
    return AnalyticsService(repo)
