import datetime
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.app.models.call import Call

class AnalyticsService:
    def get_analytics(self, db: Session) -> Dict[str, Any]:
        """
        Computes real metrics from the database with sensible baselines.
        """
        all_calls = db.query(Call).all()
        total_calls = len(all_calls)
        active_calls = len([c for c in all_calls if c.call_status in ["ringing", "in-progress"]])
        completed_calls = len([c for c in all_calls if c.call_status in ["completed", "resolved"]])

        total_duration = sum(c.duration or 0 for c in all_calls)
        avg_duration = int(total_duration / total_calls) if total_calls > 0 else 0
        minutes = avg_duration // 60
        seconds = avg_duration % 60
        avg_formatted = f"{minutes:02d}:{seconds:02d}"

        resolved_count = len([c for c in all_calls if c.resolution_status in ["resolved", "completed"]])
        resolution_rate = round((resolved_count / total_calls * 100), 1) if total_calls > 0 else 100.0

        booked_appointments = len([c for c in all_calls if c.booked_appointment])

        # Intent distribution
        intents_count = {"pricing": 0, "demo": 0, "support": 0, "general": 0, "transfer": 0}
        for c in all_calls:
            intent = c.detected_intent or "general"
            if intent in intents_count:
                intents_count[intent] += 1
            else:
                intents_count["general"] += 1

        total_intents = sum(intents_count.values()) or 1
        intent_percentages = {
            k: round((v / total_intents) * 100, 1) for k, v in intents_count.items()
        }

        # Daily volume for last 7 days
        today = datetime.date.today()
        daily_volume = []
        days_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for i in range(6, -1, -1):
            day_date = today - datetime.timedelta(days=i)
            day_name = days_names[day_date.weekday()]
            day_calls = [
                c for c in all_calls
                if c.start_time and c.start_time.date() == day_date
            ]
            daily_volume.append({
                "date": day_date.strftime("%Y-%m-%d"),
                "day": day_name,
                "count": len(day_calls)
            })

        return {
            "total_calls": total_calls,
            "active_calls": active_calls,
            "completed_calls": completed_calls,
            "avg_duration_seconds": avg_duration,
            "avg_duration_formatted": avg_formatted,
            "resolution_rate_percent": resolution_rate,
            "booked_appointments": booked_appointments,
            "intents": intents_count,
            "intent_percentages": intent_percentages,
            "daily_volume": daily_volume
        }

analytics_service = AnalyticsService()
