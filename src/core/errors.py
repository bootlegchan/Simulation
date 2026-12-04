
class SimulationError(Exception):

    pass

class LifecycleError(SimulationError):

    pass

class ConfigurationError(SimulationError):

    pass

class SpatialError(SimulationError):

    pass
