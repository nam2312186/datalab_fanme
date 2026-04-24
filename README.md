bash
```
cd ~/Desktop/Report
source .venv/bin/activate
export GOOGLE_APPLICATION_CREDENTIALS=/home/fanme/Desktop/Report/airflow-docker/keys/dwh-key.json
APP_ENV=local EMBED_ALLOW_UNSIGNED_LOCAL=true PYTHONPATH=$PWD streamlit run streamlit_deploy/Home.py --server.port 8502
```