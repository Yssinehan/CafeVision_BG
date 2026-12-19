# Raccourcis Linux / macOS / WSL (Windows : scripts PowerShell)
.PHONY: setup demo full batch train stream gap quality test test-integration lint health stop
setup demo full batch train stream gap quality health stop:
	./scripts/cafevision.sh $@
test:
	./scripts/cafevision.sh test unit
test-integration:
	./scripts/cafevision.sh test integration
lint:
	docker run --rm -v "$(CURDIR):/app" cafevision-bigdata/pipeline:1.0.0 ruff check .
