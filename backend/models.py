from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Float
from sqlalchemy.sql import func
from database import Base


class Match(Base):
    __tablename__ = "matches"

    id = Column(String, primary_key=True)
    home_team = Column(String, nullable=False)
    away_team = Column(String, nullable=False)
    home_team_code = Column(String)
    away_team_code = Column(String)
    home_team_id = Column(Integer)   # Numeric ID from football-data.org
    away_team_id = Column(Integer)   # Numeric ID from football-data.org
    match_date = Column(DateTime)
    group_name = Column(String)
    stage = Column(String)
    status = Column(String)
    home_score = Column(Integer)
    away_score = Column(Integer)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class ApiCache(Base):
    __tablename__ = "api_cache"

    key = Column(String, primary_key=True)
    data = Column(Text, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=func.now())


class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("matches.id"), nullable=False)
    analysis_data = Column(Text, nullable=False)
    created_at = Column(DateTime, default=func.now())


class Prediction(Base):
    """Stores model predictions for posterior validation via Brier Score."""
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("matches.id"), nullable=False)
    predicted_home_win_prob = Column(Float)
    predicted_draw_prob = Column(Float)
    predicted_away_win_prob = Column(Float)
    predicted_over25_prob = Column(Float)
    predicted_bts_prob = Column(Float)
    confidence_score = Column(Float)
    model_version = Column(String)
    actual_result = Column(String)      # "1", "X", "2" — filled after match
    brier_score = Column(Float)         # Computed after result is known
    created_at = Column(DateTime, default=func.now())


class TeamModelParams(Base):
    """Cached model parameters per team, recalculated on each analysis."""
    __tablename__ = "team_model_params"

    id = Column(Integer, primary_key=True, autoincrement=True)
    team_name = Column(String, nullable=False)
    attack_strength = Column(Float)
    defense_strength = Column(Float)
    form_index = Column(Float)
    calculated_at = Column(DateTime, default=func.now())
