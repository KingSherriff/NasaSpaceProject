"""The engine: run.py runs the steps (layers, filters, compare, scoring) in order for a settings set, files.py knows where everything lives and saves and loads results. The parts it runs (analog.layers, analog.filters, analog.compare, analog.scoring) do no file I/O; the engine hands them their inputs and settings.

Run from AnalogEngine/: python -m analog.engine (see run.py).
"""
