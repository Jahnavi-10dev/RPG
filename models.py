from sqlalchemy import create_engine, Column, Integer, String, Boolean, Date
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import date

DATABASE_URL = "sqlite:///./rpg.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class Character(Base):
    __tablename__ = "characters"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, default="Hero")
    char_class = Column(String, default="Warrior")
    level = Column(Integer, default=1)
    xp = Column(Integer, default=0)
    xp_to_next = Column(Integer, default=100)
    strength = Column(Integer, default=10)
    intelligence = Column(Integer, default=10)
    endurance = Column(Integer, default=10)
    streak = Column(Integer, default=0)
    last_completed_date = Column(Date, nullable=True)
    total_quests_completed = Column(Integer, default=0)

class Quest(Base):
    __tablename__ = "quests"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String)
    xp_reward = Column(Integer)
    quest_type = Column(String, default="daily")
    completed = Column(Boolean, default=False)
    completed_date = Column(Date, nullable=True)

class DailyLog(Base):
    __tablename__ = "daily_logs"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, default=date.today)
    xp_earned = Column(Integer, default=0)
    quests_completed = Column(Integer, default=0)
    all_dailies_done = Column(Boolean, default=False)
    chest_claimed = Column(Boolean, default=False)

class Achievement(Base):
    __tablename__ = "achievements"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String)
    description = Column(String)
    earned_date = Column(Date, default=date.today)
    icon = Column(String, default="🏆")

class DailyReward(Base):
    __tablename__ = "daily_rewards"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, default=date.today)
    reward_title = Column(String)
    xp_bonus = Column(Integer)
    claimed = Column(Boolean, default=False)

class InventoryItem(Base):
    __tablename__ = "inventory_items"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    description = Column(String)
    icon = Column(String)
    rarity = Column(String, default="common")
    earned_date = Column(Date, default=date.today)

Base.metadata.create_all(bind=engine)