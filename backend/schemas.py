from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class MatchSchema(BaseModel):
    id: str
    home_team: str
    away_team: str
    home_team_code: Optional[str] = None
    away_team_code: Optional[str] = None
    match_date: Optional[datetime] = None
    group_name: Optional[str] = None
    stage: Optional[str] = None
    status: Optional[str] = None
    home_score: Optional[int] = None
    away_score: Optional[int] = None

    class Config:
        from_attributes = True


class TeamStats(BaseModel):
    team_name: str
    last_5_results: List[str]
    last_5_goals_scored: List[int]
    last_5_goals_conceded: List[int]
    avg_goals_scored: float
    avg_goals_conceded: float
    win_rate: float
    clean_sheets: int
    form_points: int


class H2HStats(BaseModel):
    total_matches: int
    home_wins: int
    away_wins: int
    draws: int
    avg_goals_per_match: float
    last_3_results: List[str]


class BetRecommendation(BaseModel):
    recommendation: Any
    confidence: float
    reasoning: str


class BestBet(BaseModel):
    market: str
    pick: str
    confidence: float
    summary: str


class BettingRecommendation(BaseModel):
    result_1x2: BetRecommendation
    both_teams_score: BetRecommendation
    over_under_2_5: BetRecommendation
    best_bet: BestBet


class AnalysisResponse(BaseModel):
    match: dict
    home_stats: TeamStats
    away_stats: TeamStats
    h2h: H2HStats
    betting_recommendation: BettingRecommendation
    data_source: str
    analyzed_at: str


class ErrorResponse(BaseModel):
    error: bool = True
    code: str
    message: str
    detail: Optional[str] = None
