"""The engine: run.py runs the steps (layers, filters, compare, experiments) in order for a settings set, files.py knows where everything lives and saves and loads results, define.py lists what experiments are built from and checks and saves their definitions, serve.py is the local server the app reaches all of it through. The parts it runs (analog.layers, analog.filters, analog.compare, analog.experiments) do no file I/O; the engine hands them their inputs and settings.

Run from AnalogEngine/: python -m analog.engine (see run.py).
"""
