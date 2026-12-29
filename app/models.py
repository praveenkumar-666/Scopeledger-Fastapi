from .database import Base
from sqlalchemy import Column,Integer,String,ForeignKey,CheckConstraint,Index,UniqueConstraint
from sqlalchemy.sql.sqltypes import TIMESTAMP,DateTime
from sqlalchemy.sql.expression import text
from sqlalchemy.dialects.postgresql import JSONB


class Task(Base):
    __tablename__ = 'tasks'

    id = Column(Integer,primary_key=True,nullable=False)
    task = Column(String,nullable=False)
    due_time = Column(DateTime(timezone=True),nullable=True)
    created_at = Column(TIMESTAMP(timezone=True),nullable=False,server_default=text('now()'))
    user_id = Column(Integer,ForeignKey("users.id" , ondelete="CASCADE"),nullable=False)
    workspace_id = Column(Integer,ForeignKey("workspaces.id",ondelete="CASCADE"),index=True)
    created_by = Column(Integer,ForeignKey("users.id",ondelete="SET NULL"),nullable=True)
    assignee_id = Column(Integer,ForeignKey("users.id", ondelete="SET NULL"),nullable=True)

class User(Base):
    __tablename__ = 'users'

    id = Column(Integer,primary_key=True,nullable=False)
    username = Column(String,unique=True,nullable=False)
    password = Column(String,nullable=False)
    created_at = Column(TIMESTAMP(timezone=True),nullable=False,server_default=text('now()'))

class Workspace(Base):
    __tablename__ = 'workspaces'
    id = Column(Integer,primary_key=True,nullable=False,index=True)
    name = Column(String,nullable=False)
    owner_id = Column(Integer,ForeignKey("users.id",ondelete="RESTRICT"))
    created_at = Column(TIMESTAMP(timezone=True),nullable=False,server_default=text('now()'))

class WorkspaceMember(Base):
    __tablename__ = 'workspace_members'
    __table_args__ = (
        CheckConstraint(
            "role IN ('owner', 'editor', 'viewer')",
            name="ck_workspace_members_role_valid",
        ),
        UniqueConstraint
        ("workspace_id", "user_id", 
         name="uq_workspace_members_workspace_user"
         )
    )

    id = Column(Integer,primary_key=True,nullable=False)
    workspace_id = Column(Integer,ForeignKey("workspaces.id",ondelete= "CASCADE"),nullable=False)
    user_id = Column(Integer,ForeignKey("users.id",ondelete= "CASCADE"),nullable=False)
    role = Column(String,nullable=False,default="viewer")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_workspace_created", "workspace_id", text("created_at DESC")),
        Index("ix_audit_logs_entity_lookup", "workspace_id", "entity_type", "entity_id"),
    )

    id = Column(Integer, primary_key=True, nullable=False)
    workspace_id = Column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    actor_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    action = Column(String, nullable=False)
    changes = Column(JSONB, nullable=True)
    created_at = Column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )