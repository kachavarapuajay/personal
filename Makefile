.PHONY: help install test test-backend test-connector test-app backend connector seed demo docker clean

help:
	@echo "make install        install python packages (core, backend, connector)"
	@echo "make test           run every python test suite"
	@echo "make backend        run the API on :8000"
	@echo "make connector      sync once from Tally"
	@echo "make tray           run the Windows tray app"
	@echo "make seed           load demo data into a running backend"
	@echo "make docker         build and start the backend with docker compose"

install:
	pip install -e packages/opentally_core
	pip install -r backend/requirements.txt
	pip install -r connector/requirements.txt

test: test-backend test-connector
	@echo "all python suites passed"

test-backend:
	cd backend && python -m pytest -q

test-connector:
	cd connector && python -m pytest -q

test-app:
	cd app && flutter test

backend:
	cd backend && uvicorn app.main:app --reload --port 8000

connector:
	cd connector && python -m opentally_connector sync

tray:
	cd connector && python -m opentally_connector tray

seed:
	python scripts/seed_demo.py

docker:
	cd deploy && docker compose up -d --build

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf backend/.pytest_cache connector/.pytest_cache app/build
