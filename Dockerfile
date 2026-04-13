FROM python:3.11-slim

RUN pip install --no-cache-dir flask flask-cors beautifulsoup4 lxml sentence-transformers faiss-cpu numpy

WORKDIR /app

COPY server.py index.py index_builder.py requirements.txt ./
COPY data/docs ./docs/
COPY indices ./indices/

ENV DOCS_PATH=/app/docs
ENV INDEX_PATH=/app/indices
ENV PORT=5001

EXPOSE 5001

CMD ["python", "server.py"]