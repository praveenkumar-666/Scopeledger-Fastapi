import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import pytest
from app import models, oauth2  
from app.database import Base, get_db
from app.main import app

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql://postgres:praveen@localhost:5432/todo_test",
)

engine = create_engine(TEST_DATABASE_URL)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session", autouse=True)
def create_test_tables():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

def _make_user(db_session, username: str, password: str = "secret123"):
    hashed = oauth2.hash_password(password) if hasattr(oauth2, "hash_password") else password
    user = models.User(username=username, password=hashed)
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _auth_headers(user_id: int) -> dict[str, str]:
    token = oauth2.create_access_token(data={"user_id": user_id})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def owner_user(db_session):
    return _make_user(db_session, "ownerUser")


@pytest.fixture()
def editor_user(db_session):
    return _make_user(db_session, "editorUser")


@pytest.fixture()
def viewer_user(db_session):
    return _make_user(db_session, "viewerUser")


@pytest.fixture()
def member_user(db_session):
    return _make_user(db_session, "memberUser")


@pytest.fixture()
def member_user_id(member_user):
    return member_user.id


@pytest.fixture()
def owner_headers(owner_user):
    return _auth_headers(owner_user.id)


@pytest.fixture()
def editor_headers(editor_user):
    return _auth_headers(editor_user.id)


@pytest.fixture()
def viewer_headers(viewer_user):
    return _auth_headers(viewer_user.id)


@pytest.fixture()
def ws_id(db_session, owner_user, editor_user, viewer_user):
    ws = models.Workspace(name="Main Workspace", owner_id=owner_user.id)
    db_session.add(ws)
    db_session.commit()
    db_session.refresh(ws)

    db_session.add_all([
        models.WorkspaceMember(workspace_id=ws.id, user_id=owner_user.id, role="owner"),
        models.WorkspaceMember(workspace_id=ws.id, user_id=editor_user.id, role="editor"),
        models.WorkspaceMember(workspace_id=ws.id, user_id=viewer_user.id, role="viewer"),
    ])
    db_session.commit()
    return ws.id


@pytest.fixture()
def ws_a_id(db_session, owner_user):
    ws = models.Workspace(name="Workspace A", owner_id=owner_user.id)
    db_session.add(ws)
    db_session.commit()
    db_session.refresh(ws)
    db_session.add(models.WorkspaceMember(workspace_id=ws.id, user_id=owner_user.id, role="owner"))
    db_session.commit()
    return ws.id


@pytest.fixture()
def ws_b_id(db_session, owner_user):
    ws = models.Workspace(name="Workspace B", owner_id=owner_user.id)
    db_session.add(ws)
    db_session.commit()
    db_session.refresh(ws)
    db_session.add(models.WorkspaceMember(workspace_id=ws.id, user_id=owner_user.id, role="owner"))
    db_session.commit()
    return ws.id