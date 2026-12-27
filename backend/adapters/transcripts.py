"""Only reviewed, first-party transcript providers can serve real examples."""

from backend.adapters import sita, voa
from backend.adapters.reviewed import ReviewedSource


def reviewed_sources(voa_episode: int, voa_level2_episode: int) -> dict[str, ReviewedSource]:
    return {
        sita.WORK_ID: sita.source(),
        voa.WORK_ID: voa.source(voa_episode),
        voa.LEVEL2_WORK_ID: voa.source(voa_level2_episode, work_id=voa.LEVEL2_WORK_ID),
    }
