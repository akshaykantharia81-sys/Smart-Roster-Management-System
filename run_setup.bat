@echo off
python -m pip install -r requirements.txt
python seed_data.py
streamlit run dashboard.py
