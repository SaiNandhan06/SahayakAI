# Works on Hugging Face Spaces (port 7860, user id 1000) and any Docker host.
FROM node:24-slim AS web
WORKDIR /web
COPY Frontend/package.json Frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY Frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN useradd -m -u 1000 user
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY --chown=user backend/ backend/
COPY --from=web --chown=user /web/dist Frontend/dist
RUN chown user:user /app/backend
USER user
WORKDIR /app/backend
# Put the embedding model in the image, so the first visitor does not wait for a download.
RUN python -c "from app import embeddings; assert embeddings.available()"
# Behind Spaces' proxy. Set LLM_API_KEY as a secret, never here.
ENV TRUST_PROXY=true FRAME_ANCESTORS="'self' https://huggingface.co"
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
