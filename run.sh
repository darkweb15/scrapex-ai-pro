#!/bin/bash
cd /tmp/scrapex_app
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt
./venv/bin/streamlit run app.py
