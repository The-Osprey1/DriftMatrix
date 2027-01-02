import pytest
from fake_display import FakeDisplay


@pytest.fixture
def fake():
    display = FakeDisplay()
    yield display
    display.stop()
