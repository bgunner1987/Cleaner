import enum
class Platform(str, enum.Enum):
    SENSOR = "sensor"
class EntityCategory(str, enum.Enum):
    DIAGNOSTIC = "diagnostic"
class UnitOfTime(str, enum.Enum):
    SECONDS = "s"
