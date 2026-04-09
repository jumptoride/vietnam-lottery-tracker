FROM python:3.11-slim

WORKDIR /app

COPY main.py /app/

ENV PYTHONUNBUFFERED=1
ENV HOST=0.0.0.0
ENV PORT=8000
ENV LOTTERY_STATE_PATH=/tmp/lottery_state.json

EXPOSE 8000

CMD ["python", "main.py", "--no-browser"]
