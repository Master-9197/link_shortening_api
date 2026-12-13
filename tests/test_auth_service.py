import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.tables import Base, Users
from app.services import auth as auth_service


@pytest.fixture
def auth_session(monkeypatch):
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add(
                Users(id=7, username="Demo", login="demo", hashed_password="stored-hash")
            )
            db.commit()

            session = AsyncMock()
            session.__aenter__.return_value = session
            session.execute.side_effect = db.execute
            monkeypatch.setattr(auth_service, "new_session", lambda: session)
            yield
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("username", "password", "expected_user_id"),
    [
        pytest.param("demo", "correct-password", 7, id="valid-credentials"),
        pytest.param("demo", "wrong-password", None, id="wrong-password"),
        pytest.param("unknown", "correct-password", None, id="unknown-user"),
    ],
)
def test_verify_credentials(
    auth_session, monkeypatch, username, password, expected_user_id
):
    verify_password = Mock(return_value=password == "correct-password")
    monkeypatch.setattr(auth_service.pass_mngr, "verify", verify_password)

    user = asyncio.run(auth_service.AuthService.verify_credentials(username, password))

    if expected_user_id is None:
        assert user is None
    else:
        assert isinstance(user, Users)
        assert user.id == expected_user_id

    if username == "unknown":
        verify_password.assert_not_called()
    else:
        verify_password.assert_called_once_with(password, "stored-hash")
