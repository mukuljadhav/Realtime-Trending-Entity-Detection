from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
import json
import os
from dotenv import load_dotenv

load_dotenv()
LOOKBACK_DAYS = int(os.getenv("LOOKBACK_DAYS", "10"))


class EntityMomentumAnalyzer:
    def __init__(self, min_mentions: int = 3, acceleration_threshold: float = 0.1, current_time: Optional[datetime] = None):
        """
        Initialize momentum analyzer with TRUE arrival rate (λ) calculation.
        
        This uses Poisson process modeling:
        - λ (lambda) = mentions per hour (arrival rate)
        - velocity = change in λ over time
        - acceleration = change in velocity
        
        Args:
            min_mentions: Minimum total mentions to consider (filters noise)
            acceleration_threshold: Threshold for hot/cooling classification (default: 0.1 mentions/hour²)
            current_time: Reference time (latest article timestamp) for relative calculations
        """
        self.lookback_days = LOOKBACK_DAYS
        self.min_mentions = min_mentions
        self.acceleration_threshold = acceleration_threshold
        self.current_time = current_time
        self.time_windows = {
            "last_24hrs": 24,
            "last_48hrs": 48,
            "last_72hrs": 72,
            f"last_{LOOKBACK_DAYS}days": LOOKBACK_DAYS * 24,
        }
    
    def set_current_time(self, current_time: datetime):
        """Set reference time (latest article timestamp) for relative calculations"""
        self.current_time = current_time
    
    def calculate_mentions_in_window(
        self, mentions: List[Dict], start_hours: int, end_hours: int, reference_time: Optional[datetime] = None
    ) -> int:
        """
        Calculate mentions in a time window relative to reference time.
        
        Args:
            mentions: List of mention records with timestamps
            start_hours: Start of window (hours back from reference)
            end_hours: End of window (hours back from reference)
            reference_time: Reference timestamp (default: self.current_time or now)
            
        Returns:
            Count of mentions in the window [reference - start_hours, reference - end_hours]
        """
        if reference_time is None:
            reference_time = self.current_time if self.current_time else datetime.now(timezone.utc)
        
        # Calculate time boundaries
        # start_hours is further back, end_hours is closer to now
        start_time = reference_time - timedelta(hours=start_hours)
        end_time = reference_time - timedelta(hours=end_hours)

        count = 0
        for m in mentions:
            timestamp = m["timestamp"]
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp)
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            
            # Check if timestamp is within window
            if start_time <= timestamp <= end_time:
                count += 1

        return count
    
    def calculate_arrival_rate(
        self, mentions: List[Dict], start_hours: int, end_hours: int = 0, reference_time: Optional[datetime] = None
    ) -> float:
        """
        Calculate TRUE arrival rate (λ): mentions per hour.
        
        This is the core metric for Poisson process modeling.
        
        Args:
            mentions: List of mention records
            start_hours: Start of window (hours back from reference)
            end_hours: End of window (hours back from reference, default: 0 = now)
            reference_time: Reference timestamp for calculation
            
        Returns:
            λ (lambda) = mentions / hours in window
            
        Example:
            10 mentions in last 24 hours → λ = 0.417 mentions/hour
        """
        count = self.calculate_mentions_in_window(mentions, start_hours, end_hours, reference_time)
        window_size = start_hours - end_hours
        return count / window_size if window_size > 0 else 0.0

    def analyze_entity_momentum(self, entity_name: str, mentions: List[Dict]) -> Dict:
        """
        Analyze entity using TRUE arrival rate (λ), velocity, and acceleration.
        
        Methodology:
        1. Calculate λ for different time periods (today, yesterday, 2 days ago)
        2. Velocity = λ_today - λ_yesterday (rate of change)
        3. Acceleration = velocity_today - velocity_yesterday (is it speeding up?)
        4. Classify: RED (accelerating), BLUE (decelerating), WHITE (stable)
        
        Returns dict with arrival rates, velocity, acceleration, and trend.
        """
        reference_time = self.current_time if self.current_time else datetime.now(timezone.utc)
        
        # Calculate arrival rates (λ) for different periods
        # Period 0: Last 24 hours (0-24h back)
        lambda_p0 = self.calculate_arrival_rate(mentions, 24, 0, reference_time)
        
        # Period 1: 24-48 hours back
        lambda_p1 = self.calculate_arrival_rate(mentions, 48, 24, reference_time)
        
        # Period 2: 48-72 hours back
        lambda_p2 = self.calculate_arrival_rate(mentions, 72, 48, reference_time)
        
        # Velocity: change in arrival rate
        # v = λ_today - λ_yesterday
        velocity = lambda_p0 - lambda_p1
        
        # Previous velocity (for acceleration calculation)
        prev_velocity = lambda_p1 - lambda_p2
        
        # Acceleration: change in velocity
        # a = v_today - v_yesterday
        acceleration = velocity - prev_velocity
        
        # Momentum score: weighted combination (for sorting)
        momentum_score = lambda_p0 + (velocity * 2) + (acceleration * 3)
        
        # Classify trend based on acceleration
        trend = self._classify_trend(acceleration, lambda_p0)
        color = self._get_trend_color(trend)
        
        # Calculate total mentions in full window
        total_mentions = self.calculate_mentions_in_window(
            mentions, 
            self.time_windows[f"last_{LOOKBACK_DAYS}days"], 
            0, 
            reference_time
        )
        
        return {
            "entity": entity_name,
            "lambda_today": round(lambda_p0, 4),
            "lambda_yesterday": round(lambda_p1, 4),
            "lambda_2days": round(lambda_p2, 4),
            "velocity": round(velocity, 4),
            "acceleration": round(acceleration, 4),
            "momentum_score": round(momentum_score, 4),
            "trend": trend,
            "color": color,
            "total_mentions": total_mentions,
            "current_time": reference_time.isoformat(),
        }
    
    def _classify_trend(self, acceleration: float, lambda_today: float) -> str:
        """
        Classify trend based on acceleration.
        
        Rules:
        - Acceleration > threshold AND λ > 0: HOT (🔴 RED)
        - Acceleration < -threshold: COOLING (🔵 BLUE)
        - Otherwise: STABLE (⚪ WHITE)
        """
        if lambda_today == 0:
            return "inactive"
        
        if acceleration > self.acceleration_threshold:
            return "hot"
        elif acceleration < -self.acceleration_threshold:
            return "cooling"
        else:
            return "stable"
    
    def _get_trend_color(self, trend: str) -> str:
        """Map trend to visualization color"""
        color_map = {
            "hot": "#FF0000",       # 🔴 RED
            "cooling": "#0000FF",   # 🔵 BLUE
            "stable": "#FFFFFF",    # ⚪ WHITE
            "inactive": "#888888"   # ⚫ GRAY
        }
        return color_map.get(trend, "#FFFFFF")

    def analyze_all_entities(
        self, entity_mentions_data: Dict[str, List[Dict]]
    ) -> List[Dict]:
        """
        Analyze all entities with arrival rate methodology.
        
        Filters entities by minimum mention threshold.
        Sorts by momentum score (λ + velocity + acceleration).
        """
        results = []

        for entity_name, mentions in entity_mentions_data.items():
            if len(mentions) >= self.min_mentions:
                momentum = self.analyze_entity_momentum(entity_name, mentions)
                results.append(momentum)
        
        # Sort by momentum score (highest = most trending)
        sorted_results = sorted(results, key=lambda x: x["momentum_score"], reverse=True)

        return sorted_results

    def get_trending_entities(
        self, momentum_data: List[Dict], top_n: int = 50
    ) -> Dict:
        """Group entities by trend category"""
        hot_entities = [e for e in momentum_data if e["trend"] == "hot"][:top_n]
        cooling_entities = [e for e in momentum_data if e["trend"] == "cooling"][:top_n]
        stable_entities = [e for e in momentum_data if e["trend"] == "stable"][:top_n]

        return {
            "hot": hot_entities,
            "cooling": cooling_entities,
            "stable": stable_entities,
            "timestamp": datetime.now().isoformat(),
        }

    def save_momentum_data(self, data: Dict, filename: str):
        """Save momentum analysis results to JSON"""
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"✓ Saved momentum data to {filename}")


if __name__ == "__main__":
    analyzer = EntityMomentumAnalyzer()
    print("Entity Momentum Analyzer initialized with arrival rate (λ) methodology")
