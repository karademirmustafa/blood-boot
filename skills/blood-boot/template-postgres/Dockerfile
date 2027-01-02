# docker build -t my-api .
# docker run -v /etc/my-api:/run/secrets:ro -e DATABASE_URL_FILE=/run/secrets/database_url my-api migrate
# docker run -v /etc/my-api:/run/secrets:ro -e DATABASE_URL_FILE=/run/secrets/database_url -e API_TOKENS_FILE=/run/secrets/tokens -p 127.0.0.1:8080:8080 --restart unless-stopped --stop-timeout 30 my-api
# /etc/my-api holds both files, and user 65532 must be able to read them. `docker inspect` shows a variable, but not what is in a file.
# A stop waits for STOP_DELAY and then up to 15 seconds for the requests that run.
FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS build
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates clang curl git lld
RUN case $(uname -m) in \
      x86_64) cpu=x86_64 sum=634709a5df3dcea0b6922ad6d48c426cfe92987f1457c4a13e678ab4915cf1ab ;; \
      aarch64) cpu=arm64 sum=db755c912a1de54152ba1cb7bebcc0cf7266356416df4f29e650df3bae96a387 ;; \
    esac \
    && curl -fsSLo /tmp/blood.tar.gz https://github.com/anomalyco/blood/releases/download/v0.0.30/blood-0.0.30-linux-$cpu.tar.gz \
    && echo "$sum /tmp/blood.tar.gz" | sha256sum -c \
    && mkdir /opt/blood && tar -xzf /tmp/blood.tar.gz -C /opt/blood && rm /tmp/blood.tar.gz
ENV PATH=/opt/blood:$PATH
WORKDIR /src
COPY . .
# Blood stops if two builds share its cache at once. The image may run on another CPU than the one that built it.
# The license texts have to go with the code.
RUN --mount=type=cache,target=/root/.cache/blood,sharing=locked \
    BLOOD_CPU=generic blood build app.main -o /out/server \
    && mkdir -p /out/licenses/blood && cp licenses/* /out/licenses/ \
    && cp /opt/blood/LICENSE /opt/blood/THIRD-PARTY-NOTICES.md /opt/blood/UNICODE-LICENSE.txt /out/licenses/blood/ \
    && for d in /root/.cache/blood/v1/pkgs/native/*; do cp -r "$d/licenses" "/out/licenses/native-$(basename "$d")" || exit 1; done

FROM gcr.io/distroless/cc-debian13:nonroot@sha256:147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd
COPY --from=build /out /app
ENV HOST=0.0.0.0 PORT=8080
EXPOSE 8080
ENTRYPOINT ["/app/server"]
