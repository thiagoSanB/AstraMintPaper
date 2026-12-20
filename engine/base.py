from abc import ABC, abstractmethod
from enum import Enum

class AstraMintPaperEvents(str, Enum):
    SET_PAUSED = "SET_PAUSED"
    SET_MUTED = "SET_MUTED"
    SET_VOLUME = "SET_VOLUME"
    SET_FILTER = "SET_FILTER"
    SET_BRIGHTNESS = "SET_BRIGHTNESS"
    SET_FPS = "SET_FPS"
    MOUSE_MOVE = "MOUSE_MOVE"
    MOUSE_CLICK = "MOUSE_CLICK"
    SYS_STATS = "SYS_STATS"

class AstraMintPaperPlugin(ABC):
    def __init__(self, engine, settings: dict):
        self.engine = engine
        self.settings = settings

    @abstractmethod
    def setup(self) -> bool:
        pass

    @abstractmethod
    def teardown(self) -> None:
        pass

    @abstractmethod
    def handle_event(self, event_type: str, data: dict) -> None:
        pass
