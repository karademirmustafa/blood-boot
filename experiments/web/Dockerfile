# One image per service. Run from the repository root:
#   docker build -f experiments/web/Dockerfile --target api -t address-api .
#   docker build -f experiments/web/Dockerfile --target page -t address-page .
FROM ubuntu:24.04 AS toolchain
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates clang git lld python3
WORKDIR /src
COPY tools/toolchain.py tools/toolchain.json tools/
RUN python3 tools/toolchain.py install /opt/blood
ENV PATH=/opt/blood:$PATH
# The image may run on another CPU than the one that built it.
ENV BLOOD_CPU=generic
COPY experiments/web .

FROM toolchain AS build-api
RUN mkdir -p /out/data && blood build address_api.main -o /out/server

FROM toolchain AS build-page
RUN blood build address_page.main -o /out/server
RUN blood build address_page.bw_call -o /out/target/page.wasm \
      --emit cdylib --target wasm32-unknown-unknown --opt z --lto full

FROM gcr.io/distroless/cc-debian13:nonroot AS service
WORKDIR /app
ENV PORT=8080
EXPOSE 8080
CMD ["./server", "--public"]

FROM service AS api
COPY --from=build-api --chown=nonroot /out /app
ENV DATABASE_PATH=/app/data/addresses.db
VOLUME /app/data

FROM service AS page
COPY --from=build-page /out /app
