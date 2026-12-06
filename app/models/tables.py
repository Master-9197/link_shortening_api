from sqlalchemy import ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Links(Base):
    __tablename__ = "links"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    url: Mapped[str]
    hash: Mapped[str] = mapped_column(unique=True)

    # Relationships:
    user: Mapped["Users"] = relationship(back_populates="links")


class Users(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str]
    login: Mapped[str] = mapped_column(unique=True)
    hashed_password: Mapped[str]

    # Relationships:
    links: Mapped["Links"] = relationship(back_populates="user", cascade="all, delete-orphan")
