"""Only reviewed, first-party transcript providers can serve real examples."""

from backend.adapters import sita, voa
from backend.adapters.reviewed import ReviewedSource


def reviewed_sources(voa_episode: int) -> dict[str, ReviewedSource]:
    return {sita.WORK_ID: sita.source(), voa.WORK_ID: voa.source(voa_episode)}
