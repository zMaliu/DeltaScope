from decimal import Decimal
from typing import Any, Dict, List, Protocol


class WeeklyPracticePublicApi(Protocol):
    def get_student_submission_stats(self, student_id: int) -> Dict[str, int]: ...

    def get_weekly_graded_summary(self) -> List[Dict[str, Any]]: ...

    def get_total_score_map(self) -> Dict[int, Decimal]: ...
