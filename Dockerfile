FROM golang:1.23.4 AS go
WORKDIR /server
COPY server .
RUN CGO_ENABLED=0 go build -o /nir
FROM alpine:3.21 AS api
COPY --from=go /nir /nir
COPY video.webm experiment.json /
ENV CONTAINER=1
CMD ["/nir"]
FROM node:22.14.0 AS ui
WORKDIR /app
COPY experiment.json .
COPY web web
WORKDIR /app/web
RUN npm ci --ignore-scripts && node_modules/.bin/next build
CMD ["node_modules/.bin/next","start","-H","0.0.0.0"]
