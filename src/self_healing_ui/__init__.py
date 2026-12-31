"""Self-healing UI locator layer with deterministic DOM verification and auto-patching."""

from .models import BenchmarkReport, ElementSignature, HealingEvent, HealingStatus
from .wrapper import PlaywrightAdapter, SeleniumAdapter, SelfHealingPage, SimulatedDomDriver

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BenchmarkReport",
    "ElementSignature",
    "HealingEvent",
    "HealingStatus",
    "PlaywrightAdapter",
    "SeleniumAdapter",
    "SelfHealingPage",
    "SimulatedDomDriver",
]
