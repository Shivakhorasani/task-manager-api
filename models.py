from sqlalchemy import String, Boolean, ForeignKey, LargeBinary
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TaskRecord(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)

    title: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    done: Mapped[bool] = mapped_column(
        Boolean, default=False
    )

    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", name="fk_tasks_owner_id_users"),
        nullable=True,
        index=True
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    username: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )

    hashed_password: Mapped[str] = mapped_column(
        String(255), nullable=False
    )


class TaskAttachment(Base):
    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(primary_key=True)

    task_id: Mapped[int] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        index=True
    )

    filename: Mapped[str] = mapped_column(String(200))

    size: Mapped[int]

    data: Mapped[bytes] = mapped_column(
        LargeBinary, deferred=True
    )