# Makefile per la gestione della webapp Flask dei rimborsi spese.
# Il dev server di Flask gira in foreground, quindi start/stop/restart
# lo avviano in background tracciando il PID su file per poterlo fermare.

# Interprete e flask presi dal virtualenv già presente in .venv
VENV    := .venv
PYTHON  := $(VENV)/bin/python
PIP     := $(VENV)/bin/pip
FLASK   := $(VENV)/bin/flask

APP     := src.app
HOST    := 127.0.0.1
PORT    := 5000

PID_FILE := .flask.pid
LOG_FILE := flask.log

.DEFAULT_GOAL := help

.PHONY: help install run start stop restart status logs test clean

help: ## Mostra i target disponibili
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Installa le dipendenze nel virtualenv
	$(PIP) install -r requirements.txt

run: ## Avvia l'app in foreground (Ctrl-C per fermare)
	$(FLASK) --app $(APP) run --host $(HOST) --port $(PORT)

start: ## Avvia l'app in background (PID su .flask.pid, log su flask.log)
	@if [ -f $(PID_FILE) ] && kill -0 $$(cat $(PID_FILE)) 2>/dev/null; then \
		echo "App già in esecuzione (PID $$(cat $(PID_FILE)))"; \
	else \
		$(FLASK) --app $(APP) run --host $(HOST) --port $(PORT) > $(LOG_FILE) 2>&1 & \
		echo $$! > $(PID_FILE); \
		echo "App avviata (PID $$(cat $(PID_FILE))) su http://$(HOST):$(PORT)"; \
	fi

stop: ## Ferma l'app avviata in background
	@if [ -f $(PID_FILE) ] && kill -0 $$(cat $(PID_FILE)) 2>/dev/null; then \
		kill $$(cat $(PID_FILE)) && echo "App fermata (PID $$(cat $(PID_FILE)))"; \
		rm -f $(PID_FILE); \
	else \
		echo "Nessuna app in esecuzione"; \
		rm -f $(PID_FILE); \
	fi

restart: stop ## Riavvia l'app in background
	@$(MAKE) --no-print-directory start

status: ## Mostra lo stato dell'app
	@if [ -f $(PID_FILE) ] && kill -0 $$(cat $(PID_FILE)) 2>/dev/null; then \
		echo "In esecuzione (PID $$(cat $(PID_FILE))) su http://$(HOST):$(PORT)"; \
	else \
		echo "Ferma"; \
	fi

logs: ## Segue il log dell'app avviata in background
	@touch $(LOG_FILE) && tail -f $(LOG_FILE)

test: ## Esegue la suite di test
	$(VENV)/bin/pytest -v

clean: ## Rimuove file temporanei (PID, log, cache)
	rm -f $(PID_FILE) $(LOG_FILE)
	rm -rf .pytest_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
