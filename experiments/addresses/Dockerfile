# The starting version of the Blood Boot app. Run from the repository root:
#   docker build -f experiments/addresses/Dockerfile -t customers .
FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS build
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates clang git lld python3
WORKDIR /src
COPY tools/toolchain.py tools/toolchain.json tools/
RUN python3 tools/toolchain.py install /opt/blood
COPY experiments/addresses/boot .
COPY packages packages
# The image may run on another CPU than the one that built it.
RUN mkdir -p /out/data && BLOOD_CPU=generic /opt/blood/blood build app.main -o /out/server

FROM gcr.io/distroless/cc-debian13:nonroot@sha256:147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd
COPY --from=build /out/server /app/server
COPY --from=build --chown=nonroot /out/data /app/data
# The license texts of the code inside the server.
COPY LICENSE /app/licenses/
COPY --from=build /opt/blood/LICENSE /opt/blood/THIRD-PARTY-NOTICES.md /opt/blood/UNICODE-LICENSE.txt /app/licenses/blood/
ENV HOST=0.0.0.0 PORT=8080 DATABASE_PATH=/app/data/customers.db
EXPOSE 8080
VOLUME /app/data
ENTRYPOINT ["/app/server"]
