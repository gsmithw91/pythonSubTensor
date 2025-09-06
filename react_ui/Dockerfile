FROM node:18-alpine

WORKDIR /app/react_ui

COPY package.json package-lock.json* ./
RUN npm ci || npm install

COPY . /app/react_ui/

EXPOSE 3000
CMD ["npm", "start"]

