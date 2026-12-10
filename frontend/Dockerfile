# Start from a small Linux image that already has Node.js installed
FROM node:22-alpine
WORKDIR /app

# Copy only the dependency list first, so Docker can cache the install step
# and skip re-downloading libraries when only the source code changes
COPY package*.json ./
RUN npm install
COPY . .

# Document that the dev server listens on port 5173
# (the actual port mapping is in docker-compose.yml)
EXPOSE 5173

# Start the Vite dev server
# --host 0.0.0.0 makes it reachable from outside the container (e.g. browser)
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]