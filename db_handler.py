import asyncio
import json
from dataclasses import dataclass

from sqlalchemy import Integer, LargeBinary, PrimaryKeyConstraint, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.schema import SchemaItem

from helpers import QuestInfo

db_file = "db.sqlite"

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

engine = create_async_engine(
    f"sqlite+aiosqlite:///{db_file}",
    echo=False,
    pool_size=5,
    max_overflow=10,
)

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


@dataclass
class Quest(Base):
    __tablename__: str = "quests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quest_title: Mapped[str] = mapped_column(Text, nullable=False)
    contractor: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reward: Mapped[str | None] = mapped_column(Text)
    embed_colour: Mapped[str] = mapped_column(Text, nullable=False)
    thread_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quest_role_id: Mapped[int] = mapped_column(Integer, nullable=False)
    pin_message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    players_string: Mapped[str | None] = mapped_column(LargeBinary)

    def get(self) -> QuestInfo:
        return QuestInfo(
            self.guild_id,
            self.quest_title,
            self.contractor or "",
            self.description,
            self.reward or "",
            self.embed_colour,
            self.thread_id,
            self.quest_role_id,
            self.pin_message_id,
            self.players_string or "",
        )

    def get_player_list(self) -> list[int]:
        return json.loads(self.players_string) if self.players_string else []

    def set_player_list(self, player_list: list[int]) -> None:
        self.players_string = json.dumps(player_list)


@dataclass
class Sticky(Base):
    __tablename__: str = "stickies"

    channel_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    message_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)


@dataclass
class Player(Base):
    __tablename__: str = "players"
    __table_args__: tuple[SchemaItem] = (PrimaryKeyConstraint("guild_id", "player_id"),)

    guild_id: Mapped[int] = mapped_column(Integer, nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quests_completed: Mapped[int | None] = mapped_column(Integer)


@dataclass
class Receipt(Base):
    __tablename__: str = "receipts"

    public_message_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    board_message_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)


async def _init_database() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


if __name__ == "__main__":
    print("Creating tables if they don't exist")
    asyncio.run(_init_database())
