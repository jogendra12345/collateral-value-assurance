# PLT-018: the frontend image. Built with Node.js 26.15.0 (FE-002) from the lock
# file only (FE-003); run on distroless with the same Node.js binary, as non-root.
FROM node:26.15.0-trixie-slim@sha256:d1bc497dd8ceb2b022365a924f667bca16d1cfe64079911ede70f426a8346818 AS build
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci
COPY . .
RUN npm run build

FROM gcr.io/distroless/cc-debian13:nonroot@sha256:147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd
WORKDIR /app
COPY --from=build /usr/local/bin/node /usr/local/bin/node
# Node.js needs libatomic, which distroless cc lacks: Debian's libatomic1 from the
# build stage (same trixie release).
COPY --from=build /usr/lib/x86_64-linux-gnu/libatomic.so.1.2.0 /usr/lib/x86_64-linux-gnu/libatomic.so.1
COPY --from=build /app/.next/standalone /app
COPY --from=build /app/.next/static /app/.next/static
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
USER 65532
EXPOSE 3000
ENTRYPOINT ["/usr/local/bin/node", "server.js"]
