# Docker Run Instructions for ALPR Application

## Build Docker Image
```bash
docker build -t alpr-app .
```

## Run Docker Container
```bash
docker run -d \
  --name alpr-container \
  -p 5000:5000 \
  -e PORT=5000 \
  -v $(pwd)/uploads:/app/uploads \
  -v $(pwd)/logs:/app/logs \
  alpr-app
```

## Access the Application
Open your browser and navigate to:
```
http://localhost:5000
```

## Additional Docker Commands

### View Container Logs
```bash
docker logs alpr-container
```

### Stop Container
```bash
docker stop alpr-container
```

### Remove Container
```bash
docker rm alpr-container
```

### Run in Interactive Mode (for debugging)
```bash
docker run -it --rm \
  -p 5000:5000 \
  -e PORT=5000 \
  -v $(pwd)/uploads:/app/uploads \
  alpr-app
```

### Run with Custom Port
```bash
docker run -d \
  --name alpr-container \
  -p 8080:5000 \
  -e PORT=5000 \
  -v $(pwd)/uploads:/app/uploads \
  alpr-app
```

## Docker Compose (Optional)

Create `docker-compose.yml`:
```yaml
version: '3.8'
services:
  alpr:
    build: .
    ports:
      - "5000:5000"
    environment:
      - PORT=5000
    volumes:
      - ./uploads:/app/uploads
      - ./logs:/app/logs
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

Run with Docker Compose:
```bash
docker-compose up -d
```

## Cloud Deployment

### Render
1. Push code to GitHub
2. Connect Render to your repository
3. Use Dockerfile as build method
4. Set PORT environment variable to 5000

### AWS ECS
1. Build and push to ECR:
```bash
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin 123456789012.dkr.ecr.us-east-1.amazonaws.com
docker build -t alpr-app .
docker tag alpr-app:latest 123456789012.dkr.ecr.us-east-1.amazonaws.com/alpr-app:latest
docker push 123456789012.dkr.ecr.us-east-1.amazonaws.com/alpr-app:latest
```

### Heroku
```bash
heroku container:login
heroku create your-app-name
heroku container:push web --app your-app-name
heroku open --app your-app-name
```

## Health Check
Verify the application is running:
```bash
curl http://localhost:5000/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "ALPR API"
}
```
