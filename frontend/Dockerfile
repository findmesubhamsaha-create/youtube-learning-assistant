FROM node:20-alpine

WORKDIR /app

# Install dependencies as a separate layer so they are cached between rebuilds
COPY package.json ./
RUN npm install

# Source is bind-mounted in docker-compose for hot reload, but copied here so
# the image can also run standalone (e.g. docker run without a bind mount).
COPY . .

EXPOSE 3000

ENV NEXT_TELEMETRY_DISABLED=1

CMD ["npm", "run", "dev"]
