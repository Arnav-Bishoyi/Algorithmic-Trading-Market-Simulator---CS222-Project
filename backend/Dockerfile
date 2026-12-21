FROM python:3.13-slim
WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY api_prototype.py simulation_control_prototype.py stock_quotes.py ./
COPY simulation/ simulation/
COPY backtesting/ backtesting/

CMD ["python", "-m", "uvicorn", "api_prototype:app", "--host", "0.0.0.0"]
