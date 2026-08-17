.PHONY: install test check run doctor build docker-build

install:
	python -m pip install -e .

test:
	python -m pytest -q

check:
	python -m compileall -q cli journal.py
	python -m pytest -q

run:
	python journal.py --help

doctor:
	python journal.py doctor

build:
	poetry build

docker-build:
	docker build -t chroniclecli:local .
