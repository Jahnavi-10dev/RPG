from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from models import SessionLocal, Character, Quest, DailyReward, Achievement, DailyLog, InventoryItem
from datetime import date

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def update_streak(character, db):
    today = date.today()
    if character.last_completed_date is None:
        character.streak = 1
    else:
        diff = (today - character.last_completed_date).days
        if diff == 1:
            character.streak += 1
        elif diff > 1:
            character.streak = 1
    character.last_completed_date = today

def check_achievements(character, db):
    new_achievements = []
    existing = [a.title for a in db.query(Achievement).all()]
    checks = [
        (character.level >= 5, "Level 5 Reached", "You hit level 5!", "⭐"),
        (character.level >= 10, "Level 10 Legend", "You hit level 10!", "🌟"),
        (character.streak >= 3, "3 Day Streak", "3 days in a row!", "🔥"),
        (character.streak >= 7, "Week Warrior", "7 day streak!", "💎"),
        (character.total_quests_completed >= 10, "Quest Hunter", "Completed 10 quests!", "⚔️"),
        (character.total_quests_completed >= 50, "Quest Master", "Completed 50 quests!", "👑"),
    ]
    for condition, title, desc, icon in checks:
        if condition and title not in existing:
            achievement = Achievement(title=title, description=desc, icon=icon)
            db.add(achievement)
            new_achievements.append({"title": title, "description": desc, "icon": icon})
    db.commit()
    return new_achievements

def seed_data(db):
    if db.query(Character).first() is None:
        db.add(Character(name="Hero", char_class="Warrior"))
        db.commit()
    if db.query(Quest).first() is None:
        quests = [
            Quest(title="Go for a 30 min walk", xp_reward=50, quest_type="daily"),
            Quest(title="Read for 20 minutes", xp_reward=40, quest_type="daily"),
            Quest(title="Drink 8 glasses of water", xp_reward=30, quest_type="daily"),
            Quest(title="Complete a coding session", xp_reward=80, quest_type="side"),
            Quest(title="Meditate for 10 minutes", xp_reward=35, quest_type="side"),
            Quest(title="Build the RPG project", xp_reward=200, quest_type="main"),
        ]
        db.add_all(quests)
        db.commit()

@app.on_event("startup")
def startup():
    db = SessionLocal()
    seed_data(db)
    db.close()

# --- Pydantic Models ---
class CharacterUpdate(BaseModel):
    name: str
    char_class: str

class QuestCreate(BaseModel):
    title: str
    xp_reward: int
    quest_type: str

# --- Character Routes ---
@app.get("/character")
def get_character(db: Session = Depends(get_db)):
    character = db.query(Character).first()
    return {
        "id": character.id,
        "name": character.name,
        "char_class": character.char_class,
        "level": character.level,
        "xp": character.xp,
        "xp_to_next": character.xp_to_next,
        "strength": character.strength,
        "intelligence": character.intelligence,
        "endurance": character.endurance,
        "streak": character.streak if character.streak else 0,
        "total_quests_completed": character.total_quests_completed if character.total_quests_completed else 0
    }

@app.put("/character")
def update_character(data: CharacterUpdate, db: Session = Depends(get_db)):
    character = db.query(Character).first()
    character.name = data.name
    character.char_class = data.char_class
    db.commit()
    db.refresh(character)
    return character

# --- Quest Routes ---
@app.get("/quests")
def get_quests(db: Session = Depends(get_db)):
    return db.query(Quest).all()

@app.post("/quests")
def add_quest(data: QuestCreate, db: Session = Depends(get_db)):
    quest = Quest(title=data.title, xp_reward=data.xp_reward, quest_type=data.quest_type)
    db.add(quest)
    db.commit()
    db.refresh(quest)
    return quest

@app.delete("/quests/{quest_id}")
def delete_quest(quest_id: int, db: Session = Depends(get_db)):
    quest = db.query(Quest).filter(Quest.id == quest_id).first()
    if not quest:
        return {"message": "Quest not found"}
    db.delete(quest)
    db.commit()
    return {"message": "Quest deleted"}

@app.post("/complete-quest/{quest_id}")
def complete_quest(quest_id: int, db: Session = Depends(get_db)):
    quest = db.query(Quest).filter(Quest.id == quest_id).first()
    character = db.query(Character).first()

    if not quest or quest.completed:
        return {"message": "Already done"}

    quest.completed = True
    quest.completed_date = date.today()
    character.xp += quest.xp_reward
    character.total_quests_completed += 1

    leveled_up = False
    if character.xp >= character.xp_to_next:
        character.xp -= character.xp_to_next
        character.level += 1
        character.xp_to_next = character.level * 100
        character.strength += 2
        character.intelligence += 2
        character.endurance += 2
        leveled_up = True

    update_streak(character, db)

    # Update daily log
    today = date.today()
    log = db.query(DailyLog).filter(DailyLog.date == today).first()
    if not log:
        log = DailyLog(date=today, xp_earned=0, quests_completed=0)
        db.add(log)
    log.xp_earned += quest.xp_reward
    log.quests_completed += 1

    db.commit()

    # Check if all dailies done
    daily_quests = db.query(Quest).filter(Quest.quest_type == "daily").all()
    all_done = len(daily_quests) > 0 and all(q.completed for q in daily_quests)
    if all_done:
        log.all_dailies_done = True

    db.commit()
    new_achievements = check_achievements(character, db)

    # Award inventory item on level up
    new_item = None
    if leveled_up:
        level_items = {
            2:  ("Iron Sword",      "A sturdy blade for a rising warrior",  "🗡️",  "common"),
            3:  ("Leather Armor",   "Basic protection for your journey",     "🛡️",  "common"),
            4:  ("Mana Potion",     "Restores your focus and energy",        "🧪",  "uncommon"),
            5:  ("Ancient Tome",    "Contains forgotten knowledge",          "📖",  "uncommon"),
            6:  ("Shadow Cloak",    "Move unseen through the night",         "🧥",  "rare"),
            7:  ("Thunder Staff",   "Crackling with raw energy",             "⚡",  "rare"),
            8:  ("Dragon Scale",    "Forged from a fallen dragon",           "🐉",  "epic"),
            9:  ("Soul Crystal",    "Pulsing with mysterious power",         "💎",  "epic"),
            10: ("Crown of Legends","Only the worthy may wear this",         "👑",  "legendary"),
        }
        if character.level in level_items:
            name, desc, icon, rarity = level_items[character.level]
            item = InventoryItem(name=name, description=desc, icon=icon, rarity=rarity)
            db.add(item)
            new_item = {"name": name, "description": desc, "icon": icon, "rarity": rarity}
            db.commit()

    db.refresh(character)

    return {
        "leveled_up": leveled_up,
        "character": {
            "id": character.id,
            "name": character.name,
            "char_class": character.char_class,
            "level": character.level,
            "xp": character.xp,
            "xp_to_next": character.xp_to_next,
            "strength": character.strength,
            "intelligence": character.intelligence,
            "endurance": character.endurance,
            "streak": character.streak if character.streak else 0,
            "total_quests_completed": character.total_quests_completed if character.total_quests_completed else 0
        },
        "all_dailies_done": all_done,
        "new_achievements": new_achievements,
        "new_item": new_item
    }

@app.post("/reset-quests")
def reset_quests(db: Session = Depends(get_db)):
    db.query(Quest).filter(Quest.quest_type != "main").update({"completed": False, "completed_date": None})
    db.commit()
    return {"message": "Quests reset"}

# --- Rewards Routes ---
@app.get("/daily-log")
def get_daily_log(db: Session = Depends(get_db)):
    return db.query(DailyLog).order_by(DailyLog.date.desc()).limit(30).all()

@app.post("/claim-chest")
def claim_chest(db: Session = Depends(get_db)):
    today = date.today()
    log = db.query(DailyLog).filter(DailyLog.date == today).first()
    character = db.query(Character).first()

    if not log or not log.all_dailies_done:
        return {"success": False, "message": "Complete all daily quests first!"}
    if log.chest_claimed:
        return {"success": False, "message": "Already claimed today!"}

    bonus_xp = 50 + (character.streak * 10)
    log.chest_claimed = True
    log.xp_earned += bonus_xp
    character.xp += bonus_xp

    if character.xp >= character.xp_to_next:
        character.xp -= character.xp_to_next
        character.level += 1
        character.xp_to_next = character.level * 100
        character.strength += 2
        character.intelligence += 2
        character.endurance += 2

    # Award chest item based on streak
    chest_items = [
        ("Health Potion",    "Restores your vitality",          "❤️",  "common"),
        ("Speed Boots",      "Swift as the wind",               "👟",  "uncommon"),
        ("Magic Ring",       "Enhances your abilities",         "💍",  "rare"),
        ("Phoenix Feather",  "Rise from any setback",           "🪶",  "epic"),
        ("Legendary Chest",  "Contains untold riches",          "📦",  "legendary"),
    ]
    idx = min(character.streak // 3, len(chest_items) - 1)
    name, desc, icon, rarity = chest_items[idx]
    item = InventoryItem(name=name, description=desc, icon=icon, rarity=rarity)
    db.add(item)

    db.commit()
    db.refresh(character)
    return {
        "success": True,
        "bonus_xp": bonus_xp,
        "item": {"name": name, "description": desc, "icon": icon, "rarity": rarity}
    }

@app.get("/achievements")
def get_achievements(db: Session = Depends(get_db)):
    return db.query(Achievement).all()

@app.get("/inventory")
def get_inventory(db: Session = Depends(get_db)):
    return db.query(InventoryItem).order_by(InventoryItem.earned_date.desc()).all()