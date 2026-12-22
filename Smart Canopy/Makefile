# macOS 13 arm64. The venv is created from the conda `cv` interpreter (Python 3.10).
# /usr/bin/python3 is 3.9.6 and cannot install this requirements file.
PYTHON ?= .venv/bin/python
VENV_BASE ?= /opt/anaconda3/envs/cv/bin/python
export PYTHONPATH := src
export MPLCONFIGDIR := $(CURDIR)/.mplconfig

.PHONY: install env test

install:
	$(VENV_BASE) -m venv .venv
	.venv/bin/python -m pip install -U pip
	.venv/bin/python -m pip install -r requirements.txt
	.venv/bin/python -m pip freeze > requirements.lock.txt

env:
	$(PYTHON) scripts/check_env.py

test:
	$(PYTHON) -m unittest discover -s tests -v

.PHONY: train dashboard serve feedback-demo reference
train:
	MPLBACKEND=Agg $(PYTHON) -m shady.learning.forest

legacy-dashboard:
	cd dashboard && npm run build

legacy-serve:
	$(PYTHON) -m uvicorn shady.api.main:app --host 127.0.0.1 --port 8765 --no-access-log

feedback-demo:
	$(PYTHON) scripts/feedback_demo.py

reference:
	MPLBACKEND=Agg $(PYTHON) experiments/slam/reference.py

.PHONY: bench-test bench-server firmware-build
bench-test:
	$(CXX) -std=c++11 -Ifirmware/include tests/bench_interlocks.cpp -o logs/bench-test
	./logs/bench-test
	$(PYTHON) -m unittest discover -s tests -p test_bench.py -v

bench-server:
	@test -n "$(BENCH_IP)" || (echo "Set BENCH_IP to this computer's private Wi-Fi address"; exit 1)
	$(PYTHON) -m uvicorn shady.hardware.bridge:factory --factory --host "$(BENCH_IP)" --port 8766 --no-access-log

PIO ?= $(HOME)/.platformio/penv/bin/pio
firmware-build:
	cd firmware && $(PIO) run -j 2

.PHONY: legacy-serve legacy-dashboard crosswalk-results crosswalk-test
dashboard:
	cd dashboard && npm run crosswalk

serve:
	$(PYTHON) -m uvicorn shady.api.crosswalk:app --host 127.0.0.1 --port 8767 --no-access-log

crosswalk-results: export MPLBACKEND=Agg
crosswalk-results:
	mkdir -p reports/crosswalk/metrics reports/crosswalk/figures reports/crosswalk/diagrams data/synthetic/crosswalk data/simulated/crosswalk models/crosswalk
	$(PYTHON) scripts/evaluate_behavior.py
	$(PYTHON) -m shady.learning.crosswalk
	$(PYTHON) -m shady.learning.corrections
	$(PYTHON) scripts/crosswalk_report.py
	$(PYTHON) experiments/slam/world.py
	$(PYTHON) experiments/slam/reference.py

crosswalk-test: test bench-test dashboard

.PHONY: energy-results energy-ui-test
energy-results: export MPLBACKEND=Agg
energy-results:
	$(PYTHON) scripts/energy_experiment.py
	$(PYTHON) scripts/energy_diagrams.py

energy-ui-test: dashboard
	PYTHON="$(PYTHON)" bash scripts/check_energy_ui.sh

.PHONY: render-package
render-package:
	$(PYTHON) scripts/package_render.py
