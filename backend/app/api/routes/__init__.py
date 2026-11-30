from app.api.routes.analytics import router as analytics_router
from app.api.routes.companies import router as companies_router
from app.api.routes.crawl_runs import router as crawl_runs_router
from app.api.routes.health import router as health_router
from app.api.routes.internships import router as internships_router

__all__ = [
    "analytics_router",
    "companies_router",
    "crawl_runs_router",
    "health_router",
    "internships_router",
]
